"""Send answer progress to the browser while the answering work continues.

Plain language:
    Send progress notices, checked answer passages, and a final result as they
    become available. Keep the answer worker alive if the reader disconnects,
    and release its public request slot only after both work and delivery finish.

Technical role:
    Adapt worker callbacks into ordered newline-delimited JSON (NDJSON) frames.
    Own heartbeats, safe stream errors, text-free timing, task retention, and
    gate-lease cleanup. Routes provide workers and run preflight/disclosure checks.
"""

from __future__ import annotations

import asyncio
import json
import logging
from collections.abc import Callable, Mapping
from datetime import datetime, timezone
from threading import Lock
from time import perf_counter_ns
from uuid import uuid4

from fastapi import HTTPException
from fastapi.encoders import jsonable_encoder
from fastapi.responses import StreamingResponse

from archivist.answering.answer_progress import (
    ANSWER_STREAM_MEDIA_TYPE,
    ANSWER_STREAM_SCHEMA,
    PROGRESS_MESSAGES,
    AnswerProgressStage,
    CheckedClaimCallback,
    CheckedClaimCandidate,
    ProgressCallback,
    ProviderStreamMilestone,
    ProviderStreamMilestoneCallback,
)
from archivist.answering.provider_errors import (
    PROVIDER_CREDITS_EXHAUSTED_MESSAGE,
    PROVIDER_CREDITS_EXHAUSTED_STATUS,
)

# Preserve the existing logger name used by timing consumers.
logger = logging.getLogger("web_api")


_STREAM_HEARTBEAT_SECONDS = 3.0
_ANSWER_WORKER_TASKS: set[asyncio.Task[None]] = set()
_PROGRESSIVE_TIMING_SCHEMA = "archivist.progressive_delivery_timing/1"


class _ProgressiveDeliveryTiming:
    """Record text-free progressive milestones and log once both sides finish."""

    def __init__(
        self,
        *,
        public: bool,
        clock_ns: Callable[[], int] = perf_counter_ns,
        wall_clock: Callable[[], datetime] | None = None,
        trace_id: str | None = None,
    ) -> None:
        self._public = public
        self._clock_ns = clock_ns
        self._started_ns = clock_ns()
        now = (wall_clock or (lambda: datetime.now(timezone.utc)))()
        if now.tzinfo is None:
            now = now.replace(tzinfo=timezone.utc)
        self._accepted_at_utc = now.astimezone(timezone.utc).isoformat(timespec="milliseconds")
        self._trace_id = trace_id or uuid4().hex
        self._milestones_ms: dict[str, float] = {"accepted": 0.0}
        self._worker_finished = False
        self._stream_finished = False
        self._outcome = "interrupted"
        self._logged = False
        self._lock = Lock()

    def mark_stage(self, stage: AnswerProgressStage) -> None:
        self._mark(f"stage_{AnswerProgressStage(stage).value}")

    def mark_provider(self, milestone: ProviderStreamMilestone) -> None:
        self._mark(ProviderStreamMilestone(milestone).value)

    def mark_first_checked_claim(self) -> None:
        self._mark("first_checked_claim")

    def mark_terminal(self, outcome: str) -> None:
        selected = "complete" if outcome == "complete" else "error"
        self._mark(f"terminal_{selected}")

    def worker_finished(self) -> None:
        self._mark("worker_finished")
        self._finish(worker=True)

    def stream_finished(self, outcome: str) -> None:
        self._mark("stream_finished")
        self._finish(worker=False, outcome=outcome)

    def snapshot(self) -> dict[str, object]:
        """Return the safe, text-free timing payload used by tests and logs."""

        with self._lock:
            return self._snapshot_locked()

    def _elapsed_ms(self) -> float:
        return round(max(0, self._clock_ns() - self._started_ns) / 1_000_000, 3)

    def _mark(self, name: str) -> None:
        with self._lock:
            self._milestones_ms.setdefault(name, self._elapsed_ms())

    def _snapshot_locked(self) -> dict[str, object]:
        return {
            "schema": _PROGRESSIVE_TIMING_SCHEMA,
            "trace_id": self._trace_id,
            "public": self._public,
            "accepted_at_utc": self._accepted_at_utc,
            "outcome": self._outcome,
            "milestones_ms": dict(self._milestones_ms),
            "total_ms": self._elapsed_ms(),
        }

    def _finish(self, *, worker: bool, outcome: str | None = None) -> None:
        payload: dict[str, object] | None = None
        with self._lock:
            if worker:
                self._worker_finished = True
            else:
                self._stream_finished = True
                if outcome in {"complete", "error", "interrupted"}:
                    self._outcome = outcome
            if self._worker_finished and self._stream_finished and not self._logged:
                self._logged = True
                payload = self._snapshot_locked()
        if payload is not None:
            logger.info(
                "progressive_delivery_timing %s",
                json.dumps(payload, ensure_ascii=True, separators=(",", ":"), sort_keys=True),
            )


class _GateLease:
    """Release one public gate slot exactly once."""

    def __init__(self, release: Callable[[], None]):
        self._release = release
        self._released = False
        self._lock = Lock()

    @property
    def released(self) -> bool:
        with self._lock:
            return self._released

    def release(self) -> None:
        with self._lock:
            if self._released:
                return
            self._released = True
        self._release()


class _StreamGateLifecycle:
    """Hold a public gate lease until both worker and response stream finish."""

    def __init__(self, lease: _GateLease | None):
        self._lease = lease
        self._worker_finished = False
        self._stream_finished = False
        self._lock = Lock()

    def worker_finished(self) -> None:
        self._finish(worker=True)

    def stream_finished(self) -> None:
        self._finish(worker=False)

    def _finish(self, *, worker: bool) -> None:
        release = False
        with self._lock:
            if worker:
                self._worker_finished = True
            else:
                self._stream_finished = True
            release = self._worker_finished and self._stream_finished
        if release and self._lease is not None:
            self._lease.release()


_STREAM_ERROR_MESSAGES = {
    "cost_limit_exceeded": "The local monthly OpenAI cost limit has been reached.",
    "full_context_disabled": "Full-book answers are not available on this server.",
    "public_usage_limit": (
        "The public demo has reached its current usage limit. Please try later."
    ),
    "public_answer_unavailable": (
        "Archivist could not safely present this answer. Please try again."
    ),
    "public_request_failed": "Archivist could not complete this request.",
    "question_unavailable": "Archivist could not complete this request.",
    "provider_credits_exhausted": PROVIDER_CREDITS_EXHAUSTED_MESSAGE,
}


def _safe_stream_error(exc: Exception, *, public: bool) -> dict[str, object]:
    fallback_code = "public_request_failed" if public else "question_unavailable"
    code = fallback_code
    request_id: str | None = None
    if isinstance(exc, HTTPException) and isinstance(exc.detail, Mapping):
        candidate = exc.detail.get("code")
        if isinstance(candidate, str) and candidate in _STREAM_ERROR_MESSAGES:
            code = candidate
        candidate_request_id = exc.detail.get("request_id")
        if (
            isinstance(candidate_request_id, str)
            and 1 <= len(candidate_request_id) <= 128
            and all(
                character.isalnum() or character in "._:-" for character in candidate_request_id
            )
        ):
            request_id = candidate_request_id
    error: dict[str, object] = {
        "code": code,
        "message": _STREAM_ERROR_MESSAGES[code],
    }
    if request_id is not None:
        error["request_id"] = request_id
    return error


def _ndjson_line(frame: Mapping[str, object]) -> str:
    return (
        json.dumps(
            jsonable_encoder(frame),
            ensure_ascii=False,
            separators=(",", ":"),
        )
        + "\n"
    )


# Question trail, step 30 of 34 transport (Progressive): this wrapper is set up at step 7,
# runs the answer worker, forwards progress/eligible checked claims, and finally
# sends its result or safe error as NDJSON. It does not run a second answer pipeline.
def _progressive_answer_response(
    worker: Callable[
        [ProgressCallback, CheckedClaimCallback, ProviderStreamMilestoneCallback],
        dict[str, object],
    ],
    *,
    public: bool,
    lifecycle: _StreamGateLifecycle | None = None,
    trace_id: str | None = None,
) -> StreamingResponse:
    """Deliver checked claims while retaining an authoritative terminal result."""

    timing = _ProgressiveDeliveryTiming(public=public, trace_id=trace_id)

    async def body():
        loop = asyncio.get_running_loop()
        events: asyncio.Queue[tuple[str, object]] = asyncio.Queue()
        seen_stages = {AnswerProgressStage.ACCEPTED}
        stage_lock = Lock()
        sequence = 0
        claim_index = 0
        stream_outcome = "interrupted"

        def enqueue_from_worker(event: tuple[str, object]) -> None:
            """Synchronize worker callbacks with the terminal result enqueue.

            ``call_soon_threadsafe`` alone permits a very fast worker to return
            before its scheduled claim callback runs, letting the terminal
            result overtake that claim. Waiting only for the queue put (never
            for network delivery) preserves order without coupling provider
            work to a connected browser.
            """

            put = events.put(event)
            try:
                future = asyncio.run_coroutine_threadsafe(put, loop)
            except RuntimeError:
                put.close()
                return
            try:
                future.result(timeout=2.0)
            except Exception:
                future.cancel()
                return

        def progress_callback(stage: AnswerProgressStage) -> None:
            try:
                selected = AnswerProgressStage(stage)
            except (TypeError, ValueError):
                return
            with stage_lock:
                if selected in seen_stages:
                    return
                seen_stages.add(selected)
            timing.mark_stage(selected)
            enqueue_from_worker(("stage", selected))

        def checked_claim_callback(candidate: CheckedClaimCandidate) -> None:
            if not isinstance(candidate, CheckedClaimCandidate):
                return
            timing.mark_first_checked_claim()
            enqueue_from_worker(("checked_claim", candidate))

        def stream_milestone_callback(milestone: ProviderStreamMilestone) -> None:
            try:
                selected = ProviderStreamMilestone(milestone)
            except (TypeError, ValueError):
                return
            timing.mark_provider(selected)

        async def execute_worker() -> None:
            try:
                # Progressive setup: worker is the callback supplied by the selected route
                # in api/public_routes.py or api/development_routes.py. It enters step 8.
                result = await asyncio.to_thread(
                    worker,
                    progress_callback,
                    checked_claim_callback,
                    stream_milestone_callback,
                )
            except Exception as exc:
                await events.put(("error", _safe_stream_error(exc, public=public)))
            else:
                await events.put(("result", result))
            finally:
                timing.worker_finished()
                if lifecycle is not None:
                    lifecycle.worker_finished()

        worker_task = asyncio.create_task(execute_worker())
        # asyncio keeps only weak references to tasks. Retain paid workers after
        # a client disconnects so provider usage and the local ledger finalize.
        _ANSWER_WORKER_TASKS.add(worker_task)

        def worker_task_finished(task: asyncio.Task[None]) -> None:
            _ANSWER_WORKER_TASKS.discard(task)
            try:
                task.result()
            except BaseException:
                # Exception paths handled by execute_worker become safe frames;
                # cancellation or process shutdown must not become an orphaned
                # task warning.
                pass

        worker_task.add_done_callback(worker_task_finished)

        def frame(frame_type: str, **fields: object) -> str:
            nonlocal sequence
            sequence += 1
            return _ndjson_line(
                {
                    "schema": ANSWER_STREAM_SCHEMA,
                    "type": frame_type,
                    "sequence": sequence,
                    **fields,
                }
            )

        try:
            yield frame(
                "stage",
                stage=AnswerProgressStage.ACCEPTED.value,
                message=PROGRESS_MESSAGES[AnswerProgressStage.ACCEPTED],
            )
            while True:
                try:
                    event_type, value = await asyncio.wait_for(
                        events.get(),
                        timeout=_STREAM_HEARTBEAT_SECONDS,
                    )
                except TimeoutError:
                    yield frame("heartbeat")
                    continue

                if event_type == "stage":
                    stage = AnswerProgressStage(value)
                    yield frame(
                        "stage",
                        stage=stage.value,
                        message=PROGRESS_MESSAGES[stage],
                    )
                    continue
                if event_type == "checked_claim":
                    if not isinstance(value, CheckedClaimCandidate):
                        continue
                    claim_index += 1
                    yield frame(
                        "checked_claim",
                        claim_index=claim_index,
                        paragraph=value.paragraph,
                        text=value.text,
                    )
                    continue
                if event_type == "error":
                    timing.mark_terminal("error")
                    stream_outcome = "error"
                    yield frame("error", error=value)
                    break

                result = value
                if not isinstance(result, Mapping):
                    timing.mark_terminal("error")
                    stream_outcome = "error"
                    yield frame(
                        "error",
                        error={
                            "code": ("public_request_failed" if public else "question_unavailable"),
                            "message": "Archivist could not complete this request.",
                        },
                    )
                    break
                if result.get("answer_status") == PROVIDER_CREDITS_EXHAUSTED_STATUS:
                    timing.mark_terminal("error")
                    stream_outcome = "error"
                    yield frame(
                        "error",
                        error={
                            "code": PROVIDER_CREDITS_EXHAUSTED_STATUS,
                            "message": PROVIDER_CREDITS_EXHAUSTED_MESSAGE,
                        },
                    )
                    break
                if result.get("answer_status") in {
                    "generation_contract_failed",
                    "corpus_integrity_failed",
                    "retrieval_unavailable",
                }:
                    timing.mark_terminal("error")
                    stream_outcome = "error"
                    yield frame(
                        "error",
                        error={
                            "code": ("public_request_failed" if public else "question_unavailable"),
                            "message": "Archivist could not complete this request.",
                        },
                    )
                    break
                timing.mark_terminal("complete")
                stream_outcome = "complete"
                # Question trail, step 30 of 34 final delivery: frame is defined above in this
                # function. Serialize the released result for streamAnswer in frontend/src/api/client.ts.
                yield frame("complete", result=dict(result))
                break
        finally:
            # Do not cancel worker_task on disconnect: the OpenAI request and its
            # usage ledger must finish. The lifecycle releases only after this
            # stream *and* that worker have both ended.
            timing.stream_finished(stream_outcome)
            if lifecycle is not None:
                lifecycle.stream_finished()

    return StreamingResponse(
        body(),
        media_type=ANSWER_STREAM_MEDIA_TYPE,
        headers={
            "Cache-Control": "no-store, no-transform",
            "CDN-Cache-Control": "no-store",
            "Surrogate-Control": "no-store",
            "Vary": "Accept",
            "X-Accel-Buffering": "no",
        },
    )
