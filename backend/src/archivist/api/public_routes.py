"""Expose the restricted public reader interface and its request protections.

Plain language:
    Let visitors ask about the configured manuscript while keeping local tools
    and full source files private. Apply the existing size, usage, and source
    disclosure checks before returning an answer or releasing a checked passage.

Technical role:
    Build each public FastAPI app with its own request gate, middleware, fixed
    routes, and fallback order. Own public request IDs, readiness, budgets,
    telemetry, and answer release; delegate stream lifecycle to progressive_delivery.
"""

from __future__ import annotations

import json
import logging
from collections.abc import Mapping
from contextvars import ContextVar
from decimal import Decimal
from time import perf_counter_ns
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

from archivist.answering.answer_progress import (
    AnswerProgressStage,
    CheckedClaimCallback,
    CheckedClaimCandidate,
    ProgressCallback,
    ProviderStreamMilestoneCallback,
    emit_progress,
)
from archivist.answering.full_context_pipeline import eligible_full_context_chunks
from archivist.answering.provider_errors import (
    PROVIDER_CREDITS_EXHAUSTED_MESSAGE,
    PROVIDER_CREDITS_EXHAUSTED_STATUS,
)
from archivist.answering.rag_pipeline import AnswerStrategy, answer_run_diagnostics
from archivist.api.answer_options import (
    _answer_mode_metadata,
    _feature_flags,
    _is_provider_free_request,
    _uses_application_compiled_answer,
)
from archivist.api.progressive_delivery import (
    _GateLease,
    _progressive_answer_response,
    _StreamGateLifecycle,
)
from archivist.api.public_request_gate import (
    DEFAULT_CATEGORY,
    FULL_CONTEXT_CATEGORY,
    PublicRequestGate,
)
from archivist.api.public_sources import (
    PUBLIC_SOURCE_SCHEMA,
    PublicSourceError,
    answer_has_extended_verbatim_overlap,
    load_locator_index,
    public_source_payload,
)
from archivist.api.public_telemetry import (
    PROCESS_EPOCH,
    PublicTelemetryIdentityError,
    new_public_request_observation,
    observation_log_payload,
    public_runtime_identity,
    validated_deployment_commit,
)
from archivist.api.request_models import PublicQuestionRequest
from archivist.config.exposure_profile import ExposureProfile, ExposureSettings
from archivist.data_access.corpus import runtime_manifest_path
from archivist.answering.prepared_answers import PreparedAnswerUnavailable
from archivist.api.structure_sources import attach_structure_sources
from archivist.data_access.costs import (
    PUBLIC_RAG_REQUEST_COST_CEILING_NANO_USD,
    CostLimitExceeded,
    UsageLedger,
    enforce_projected_usage_budget,
    usage_scope,
)
from archivist.modes.archivist_modes import ArchivistMode
from archivist.services.web_project import (
    BASE_DIR,
    answer_project_question_result,
    current_answer_corpus_integrity,
    load_manifest,
    load_project_chunks,
)

FRONTEND_DIST = BASE_DIR / "frontend" / "dist"
logger = logging.getLogger("web_api")
_PUBLIC_RUNTIME_VERIFIED = False
_PUBLIC_REQUEST_ID: ContextVar[str | None] = ContextVar(
    "archivist_public_request_id",
    default=None,
)


class ProviderCreditsExhausted(RuntimeError):
    """OpenAI reported that the account's prepaid usage credits are gone."""


def _public_turn_cost_usd(ledger: UsageLedger, request_id: str) -> float | None:
    """Estimate one public answer's cost from the events recorded for its request.

    The figure is display-only, so a ledger read failure hides it rather than
    withholding an answer that has already passed the release gate.
    """

    try:
        cost = ledger.request_usage_totals(request_id)["estimated_cost_usd"]
    except Exception:
        logger.exception("Could not read public answer cost request_id=%s", request_id)
        return None
    return float(cost) if isinstance(cost, (int, float)) else None


def _public_project_config(settings: ExposureSettings) -> dict[str, object]:
    global _PUBLIC_RUNTIME_VERIFIED
    if not _PUBLIC_RUNTIME_VERIFIED:
        integrity = current_answer_corpus_integrity()
        if not integrity.passed:
            raise PublicSourceError("private corpus identity verification failed")
        _PUBLIC_RUNTIME_VERIFIED = True
    manifest = load_manifest("current")
    stats = manifest.get("stats")
    searchable_chunks = (
        int(stats.get("searchable_chunks") or 0) if isinstance(stats, Mapping) else 0
    )
    embedded_chunks = int(manifest.get("embedded_chunks") or 0)
    load_locator_index(
        settings.locator_artifact,
        runtime_manifest_path(settings.data_root),
    )
    return {
        "exposure_profile": ExposureProfile.PUBLIC_DEMO.value,
        "project": {
            "id": "current",
            "name": "Cradle of the Empire",
            "created_at": "",
            "updated_at": "",
            "settings": {
                "ignore_existing_index": True,
                "consult_existing_index": False,
            },
            "stats": {
                "source_files": 0,
                "chunks": searchable_chunks,
                "searchable_chunks": searchable_chunks,
                "existing_index_chunks": 0,
            },
            "source_files": [],
            "ignored_documents": [],
            "existing_index_documents": [],
            "embedded": bool(manifest.get("embedded")),
            "embedded_chunks": embedded_chunks,
            "is_builtin": True,
        },
        "features": _feature_flags(ExposureProfile.PUBLIC_DEMO, settings),
    }


def _public_safe_error(
    *,
    status_code: int,
    code: str,
    message: str,
    request_id: str,
    retry_after: int | None = None,
) -> JSONResponse:
    headers = {"Retry-After": str(retry_after)} if retry_after is not None else None
    return JSONResponse(
        status_code=status_code,
        headers=headers,
        content={
            "detail": {
                "code": code,
                "message": message,
                "request_id": request_id,
            }
        },
    )


def _with_public_security_headers(response: Response) -> Response:
    response.headers["X-Archivist-Commit"] = validated_deployment_commit() or "unknown"
    response.headers["X-Archivist-Process-Epoch"] = PROCESS_EPOCH
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=(), payment=()"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; "
        "base-uri 'none'; "
        "connect-src 'self'; "
        "font-src 'self'; "
        "form-action 'self'; "
        "frame-ancestors 'none'; "
        "img-src 'self' data:; "
        "object-src 'none'; "
        "script-src 'self'; "
        "style-src 'self' 'unsafe-inline'"
    )
    return response


def _configure_public_budget(
    ledger: UsageLedger,
    settings: ExposureSettings,
) -> None:
    budget = settings.public_monthly_budget_usd
    if budget is None:
        raise RuntimeError("public budget is not configured")
    stored = ledger.get_settings()
    stored_budget = stored.get("monthly_budget_usd")
    if (
        stored_budget is None
        or Decimal(str(stored_budget)) != budget
        or stored.get("warning_threshold_percent") != 80
        or stored.get("hard_limit_enabled") is not True
    ):
        ledger.update_settings(
            monthly_budget_usd=budget,
            warning_threshold_percent=80,
            hard_limit_enabled=True,
        )


def _public_verbatim_audit_chunks(
    *,
    answer_strategy: AnswerStrategy,
    final_chunks: list[dict[str, object]],
) -> list[Mapping[str, object]]:
    """Return the private evidence scope used by the public quotation guard.

    Retrieval answers can reproduce manuscript prose only from their selected
    context, so their established audit scope remains ``final_chunks``. A
    full-context answer saw every eligible chunk even though its result exposes
    only cited chunks; audit that complete private scope so omitting a citation
    cannot bypass the public verbatim boundary.
    """

    if answer_strategy is not AnswerStrategy.FULL_CONTEXT:
        return final_chunks

    eligible_chunks = eligible_full_context_chunks(load_project_chunks("current"))
    if not eligible_chunks:
        raise PublicSourceError("private full-context corpus is not available")
    return eligible_chunks


def _preflight_public_progressive_question(
    request: PublicQuestionRequest,
    settings: ExposureSettings,
    *,
    request_id: str | None = None,
) -> None:
    """Keep cheap policy/spend failures as ordinary HTTP responses."""

    request_id = request_id or _PUBLIC_REQUEST_ID.get() or uuid4().hex
    if (
        request.answer_strategy is AnswerStrategy.FULL_CONTEXT
        and not settings.full_context_available
    ):
        raise HTTPException(
            status_code=503,
            detail={
                "code": "full_context_disabled",
                "message": "Full-book answers are not available on this deployment.",
                "request_id": request_id,
            },
        )
    if _is_provider_free_request(request):
        return
    try:
        ledger = UsageLedger()
        _configure_public_budget(ledger, settings)
        budget = ledger.budget_state()
        if budget["exceeded"]:
            raise CostLimitExceeded(budget)
    except CostLimitExceeded:
        raise HTTPException(
            status_code=503,
            detail={
                "code": "public_usage_limit",
                "message": (
                    "The public demo has reached its current usage limit. Please try later."
                ),
                "request_id": request_id,
            },
        ) from None
    except Exception:
        logger.exception("Public progressive preflight failed request_id=%s", request_id)
        raise HTTPException(
            status_code=500,
            detail={
                "code": "public_request_failed",
                "message": "Archivist could not complete this request.",
                "request_id": request_id,
            },
        ) from None


# Question trail, step 8 of 34 (public): Coordinate answering with the validated request
# and the server's settings. Check answer availability and, when provider work is
# needed, the spending limits. Call answer_project_question_result below, then check
# what answer and source details may be returned to the public browser.
def _run_public_question(
    request: PublicQuestionRequest,
    settings: ExposureSettings,
    *,
    progress_callback: ProgressCallback | None = None,
    checked_claim_callback: CheckedClaimCallback | None = None,
    stream_milestone_callback: ProviderStreamMilestoneCallback | None = None,
    request_id: str | None = None,
) -> dict[str, object]:
    request_id = request_id or _PUBLIC_REQUEST_ID.get() or uuid4().hex
    ledger: UsageLedger | None = None
    application_compiled = _uses_application_compiled_answer(
        archivist_mode=request.archivist_mode,
        answer_strategy=request.answer_strategy,
    )
    provider_free = _is_provider_free_request(request)
    answer_result: object | None = None
    released_claims: list[CheckedClaimCandidate] = []
    claim_release_failed = False

    def release_checked_claim(candidate: CheckedClaimCandidate) -> None:
        """Apply public policy synchronously before the best-effort observer."""

        nonlocal claim_release_failed
        if claim_release_failed:
            return
        try:
            cumulative = " ".join(
                [existing.text for existing in released_claims] + [candidate.text]
            )
            if answer_has_extended_verbatim_overlap(cumulative, candidate.audit_chunks):
                raise PublicSourceError("provisional claims exceeded quotation boundary")
            public_source_payload(
                candidate.text,
                list(candidate.source_chunks),
                locator_path=settings.locator_artifact,
                manifest_path=runtime_manifest_path(settings.data_root),
            )
        except Exception:
            # A broken locator loader or release checker is a deny condition,
            # not permission to continue without provisional disclosure checks.
            claim_release_failed = True
            logger.exception(
                "Public provisional-claim gate failed request_id=%s",
                request_id,
            )
            return
        released_claims.append(candidate)
        if checked_claim_callback is not None:
            try:
                checked_claim_callback(candidate)
            except Exception:
                # Delivery is presentation. The paid run and final release gate
                # must still finish after a client disconnects.
                logger.debug("Public checked-claim observer failed", exc_info=True)

    if (
        request.answer_strategy is AnswerStrategy.FULL_CONTEXT
        and not settings.full_context_available
    ):
        # 503 matches the existing public-safe family for "not currently
        # available" and, unlike 422/403, does not disclose whether the cause is
        # configuration, budget, or policy.
        raise HTTPException(
            status_code=503,
            detail={
                "code": "full_context_disabled",
                "message": "Full-book answers are not available on this deployment.",
                "request_id": request_id,
            },
        )
    try:
        if provider_free:
            answer_kwargs: dict[str, object] = {
                "n_results": settings.public_n_results,
                "historiographical_lens": request.historiographical_lens,
                "voice": request.voice,
                "worldview": request.worldview,
                "history": [turn.model_dump(exclude_none=True) for turn in request.history],
                "answer_strategy": request.answer_strategy,
                "application_compiled": True,
                "allow_prepared_answers": True,
            }
            if "archivist_mode" in request.model_fields_set:
                answer_kwargs["archivist_mode"] = request.archivist_mode
            if progress_callback is not None:
                answer_kwargs["progress_callback"] = progress_callback
            # Question trail, step 9 of 34 call: answer_project_question_result is defined in
            # backend/src/archivist/services/web_project.py. Return here for public release checks.
            answer_result = answer_project_question_result(
                "current",
                request.question,
                **answer_kwargs,
            )
            emit_progress(progress_callback, AnswerProgressStage.CHECKING_RELEASE)
            if answer_result.status == "corpus_integrity_failed":
                # Free answers still depend on trustworthy archive identity.
                raise PublicSourceError("archive failed the public release gate")
            if answer_result.final_chunks:
                # A prepared answer still cites manuscript passages, so it passes the
                # same quotation boundary and locator checks as a generated answer.
                if answer_has_extended_verbatim_overlap(
                    answer_result.answer,
                    answer_result.final_chunks,
                ):
                    raise PublicSourceError("prepared answer exceeded the public quotation boundary")
                # Question trail, step 29 of 34 call: public_source_payload is defined in
                # backend/src/archivist/api/public_sources.py. Build restricted references.
                sources = public_source_payload(
                    answer_result.answer,
                    answer_result.final_chunks,
                    locator_path=settings.locator_artifact,
                    manifest_path=runtime_manifest_path(settings.data_root),
                )
            else:
                sources = {"source_schema": PUBLIC_SOURCE_SCHEMA, "sources": []}
        else:
            ledger = UsageLedger()
            _configure_public_budget(ledger, settings)
            budget = ledger.budget_state()
            if budget["exceeded"]:
                raise CostLimitExceeded(budget)

            with usage_scope(
                project_id="current",
                conversation_id=request.conversation_id,
                turn_id=request.turn_id,
                request_id=request_id,
                enforce_budget=True,
                allow_over_budget=False,
                request_cost_ceiling_nano_usd=(
                    PUBLIC_RAG_REQUEST_COST_CEILING_NANO_USD
                    if request.answer_strategy is AnswerStrategy.RAG
                    else None
                ),
            ):
                if request.answer_strategy is AnswerStrategy.RAG:
                    # Reserve a whole conservative request before Answer Mode can
                    # construct a provider client or issue its first operation.
                    enforce_projected_usage_budget(
                        PUBLIC_RAG_REQUEST_COST_CEILING_NANO_USD,
                        ledger,
                    )
                answer_kwargs = {
                    "n_results": settings.public_n_results,
                    "historiographical_lens": request.historiographical_lens,
                    "voice": request.voice,
                    "worldview": request.worldview,
                    "history": [
                        turn.model_dump(exclude_none=True) for turn in request.history
                    ],
                    "answer_strategy": request.answer_strategy,
                }
                if "archivist_mode" in request.model_fields_set:
                    answer_kwargs["archivist_mode"] = request.archivist_mode
                if progress_callback is not None:
                    answer_kwargs["progress_callback"] = progress_callback
                if checked_claim_callback is not None:
                    answer_kwargs["checked_claim_callback"] = release_checked_claim
                if stream_milestone_callback is not None:
                    answer_kwargs["stream_milestone_callback"] = stream_milestone_callback
                if application_compiled:
                    answer_kwargs["application_compiled"] = True
                # Question trail, step 9 of 34 call: answer_project_question_result is defined in
                # backend/src/archivist/services/web_project.py. Return here for public release checks.
                answer_result = answer_project_question_result(
                    "current",
                    request.question,
                    **answer_kwargs,
                )
                # Question trail, step 29 of 34 resume: reject failed outcomes and excessive quotations
                # before releasing the answer. This is separate from model-output checks in step 26.
                # After the service returns, report the stage; the checks themselves follow below.
                emit_progress(progress_callback, AnswerProgressStage.CHECKING_RELEASE)
                if claim_release_failed:
                    raise PublicSourceError("provisional claim did not pass release gate")
                if answer_result.status == PROVIDER_CREDITS_EXHAUSTED_STATUS:
                    raise ProviderCreditsExhausted()
                if answer_result.status in {
                    "generation_contract_failed",
                    "corpus_integrity_failed",
                    "retrieval_unavailable",
                }:
                    raise PublicSourceError("answer did not pass the public release gate")
                audit_chunks = _public_verbatim_audit_chunks(
                    answer_strategy=request.answer_strategy,
                    final_chunks=answer_result.final_chunks,
                )
                if answer_has_extended_verbatim_overlap(
                    answer_result.answer,
                    audit_chunks,
                ):
                    raise PublicSourceError("answer exceeded the public quotation boundary")
                # Question trail, step 29 of 34 call: public_source_payload is defined in
                # backend/src/archivist/api/public_sources.py. Build restricted references.
                sources = (
                    {"source_schema": PUBLIC_SOURCE_SCHEMA, "sources": []}
                    if not answer_result.final_chunks and getattr(answer_result, "structure_sources", ())
                    else public_source_payload(
                        answer_result.answer,
                        answer_result.final_chunks,
                        locator_path=settings.locator_artifact,
                        manifest_path=runtime_manifest_path(settings.data_root),
                    )
                )

        sources = attach_structure_sources(
            sources, answer_result, manifest_path=runtime_manifest_path(settings.data_root),
        )
        mode_metadata = _answer_mode_metadata(
            archivist_mode=request.archivist_mode,
            historiographical_lens=request.historiographical_lens,
            voice=request.voice,
            worldview=request.worldview,
            application_compiled=application_compiled,
            answer_status=answer_result.status,
            answer_strategy_version=getattr(answer_result, "answer_strategy_version", None),
        )
        # Question trail, step 30 of 34 return: assemble the public response dictionary.
        # Complete delivery returns through public_question to FastAPI's JSON serializer;
        # Progressive wraps it as a final frame in api/progressive_delivery.py. Browser: step 31.
        return {
            "answer": answer_result.answer,
            "answer_status": answer_result.status,
            "content_outcome": getattr(answer_result, "content_outcome", None),
            "answer_strategy": getattr(
                answer_result,
                "answer_strategy",
                AnswerStrategy.RAG.value,
            ),
            "answer_strategy_version": getattr(
                answer_result,
                "answer_strategy_version",
                None,
            ),
            "archivist_mode": request.archivist_mode.value,
            "archivist_mode_version": mode_metadata["archivist_mode_version"],
            "influence_profile_id": mode_metadata["influence_profile_id"],
            "influence_profile_version": mode_metadata["influence_profile_version"],
            "influence_prompt_sha256": mode_metadata["influence_prompt_sha256"],
            "influence_provenance": mode_metadata["influence_provenance"],
            "prose_renderer_version": mode_metadata["prose_renderer_version"],
            "prose_renderer_prompt_sha256": mode_metadata["prose_renderer_prompt_sha256"],
            "prose_renderer_mode_instruction_sha256": mode_metadata[
                "prose_renderer_mode_instruction_sha256"
            ],
            "prose_renderer_influence_prompt_sha256": mode_metadata[
                "prose_renderer_influence_prompt_sha256"
            ],
            "historiographical_lens": request.historiographical_lens.value,
            "voice": request.voice.value,
            "worldview": request.worldview.value,
            "turn_cost_usd": (
                _public_turn_cost_usd(ledger, request_id) if ledger is not None else 0.0
            ),
            **sources,
        }
    except CostLimitExceeded:
        logger.warning("Public spend ceiling reached request_id=%s", request_id)
        raise HTTPException(
            status_code=503,
            detail={
                "code": "public_usage_limit",
                "message": "The public demo has reached its current usage limit. Please try later.",
                "request_id": request_id,
            },
        ) from None
    except ProviderCreditsExhausted:
        logger.error("OpenAI usage credits are exhausted request_id=%s", request_id)
        raise HTTPException(
            status_code=503,
            detail={
                "code": "provider_credits_exhausted",
                "message": PROVIDER_CREDITS_EXHAUSTED_MESSAGE,
                "request_id": request_id,
            },
        ) from None
    except (FileNotFoundError, PublicSourceError, PreparedAnswerUnavailable):
        logger.exception("Public answer release gate failed request_id=%s", request_id)
        raise HTTPException(
            status_code=503,
            detail={
                "code": "public_answer_unavailable",
                "message": "Archivist could not safely present this answer. Please try again.",
                "request_id": request_id,
            },
        ) from None
    except Exception:
        logger.exception("Public question failed request_id=%s", request_id)
        raise HTTPException(
            status_code=500,
            detail={
                "code": "public_request_failed",
                "message": "Archivist could not complete this request.",
                "request_id": request_id,
            },
        ) from None
    finally:
        if answer_result is not None and ledger is not None:
            try:
                ledger.record_answer_run_diagnostics(
                    project_id="current",
                    conversation_id=request.conversation_id,
                    turn_id=request.turn_id,
                    request_id=request_id,
                    diagnostics=answer_run_diagnostics(answer_result),
                )
            except Exception:
                logger.exception(
                    "Could not persist public answer diagnostics request_id=%s",
                    request_id,
                )


def _create_public_app(settings: ExposureSettings) -> FastAPI:
    public_app = FastAPI(
        title="Archivist",
        version="0.1.0",
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )
    gate = PublicRequestGate(
        requests_per_minute=settings.public_requests_per_minute,
        global_requests_per_minute=settings.public_global_requests_per_minute,
        max_concurrent_requests=settings.public_max_concurrent_requests,
        max_concurrent_per_client=settings.public_max_concurrent_per_client,
        category_requests_per_minute={
            FULL_CONTEXT_CATEGORY: settings.public_full_context_requests_per_minute,
        },
        category_max_concurrent_requests={
            FULL_CONTEXT_CATEGORY: settings.public_full_context_max_concurrent_requests,
        },
    )

    def _request_category(body: bytes) -> str:
        """Classify a question by evidence scope before it reaches the route.

        A body that cannot be parsed is treated as an ordinary request: the
        route's own validation will reject it, and guessing the expensive
        category from malformed input would let a bad body exhaust the stricter
        ceiling for everyone.
        """

        if not body:
            return DEFAULT_CATEGORY
        try:
            payload = json.loads(body)
        except (ValueError, UnicodeDecodeError):
            return DEFAULT_CATEGORY
        if not isinstance(payload, Mapping):
            return DEFAULT_CATEGORY
        if payload.get("answer_strategy") == AnswerStrategy.FULL_CONTEXT.value:
            return FULL_CONTEXT_CATEGORY
        return DEFAULT_CATEGORY

    def _request_observation_metadata(body: bytes) -> dict[str, str | None]:
        """Read only allowlisted, text-free fields from a public request body."""

        try:
            payload = json.loads(body)
        except (ValueError, UnicodeDecodeError):
            payload = None
        if not isinstance(payload, Mapping):
            return {
                "conversation_id": None,
                "turn_id": None,
                "archivist_mode": None,
                "answer_strategy": None,
            }

        def safe_scope(name: str) -> str | None:
            value = payload.get(name)
            if not isinstance(value, str) or not value or len(value) > 128 or not value.isascii():
                return None
            if not all(character.isalnum() or character in "._:-" for character in value):
                return None
            return value

        try:
            mode = ArchivistMode(payload.get("archivist_mode", ArchivistMode.ESSENTIAL.value))
        except (TypeError, ValueError):
            mode = None
        try:
            strategy = AnswerStrategy(payload.get("answer_strategy", AnswerStrategy.RAG.value))
        except (TypeError, ValueError):
            strategy = None
        return {
            "conversation_id": safe_scope("conversation_id"),
            "turn_id": safe_scope("turn_id"),
            "archivist_mode": mode.value if mode is not None else None,
            "answer_strategy": strategy.value if strategy is not None else None,
        }

    # Question trail, step 7 of 34 boundary: this middleware wraps the route handler.
    # It can reject a request before the validated question reaches public_question below.
    @public_app.middleware("http")
    async def public_security_boundary(request: Request, call_next):
        is_question = request.method == "POST" and request.url.path in {
            "/api/projects/current/question",
            "/api/projects/current/question/progressive",
        }
        started_ns = perf_counter_ns()
        request_id = uuid4().hex if is_question else None
        if request_id is not None:
            request.state.public_request_id = request_id
        delivery = "progressive_header" if request.url.path.endswith("/progressive") else "complete"
        route = "question_progressive" if delivery == "progressive_header" else "question"
        observation_metadata: dict[str, str | None] = {
            "conversation_id": None,
            "turn_id": None,
            "archivist_mode": None,
            "answer_strategy": None,
        }

        def finalize(response: Response) -> Response:
            if request_id is None:
                return _with_public_security_headers(response)
            duration_ms = round(
                max(0, perf_counter_ns() - started_ns) / 1_000_000,
                3,
            )
            commit = validated_deployment_commit()
            response.headers["X-Request-ID"] = request_id
            response.headers["X-Archivist-Commit"] = commit or "unknown"
            response.headers["X-Archivist-Process-Epoch"] = PROCESS_EPOCH
            if delivery == "complete":
                response.headers["Server-Timing"] = f"app;dur={duration_ms:.3f}"
            else:
                response.headers["Server-Timing"] = f"app_header;dur={duration_ms:.3f}"
            observation = new_public_request_observation(
                request_id=request_id,
                route=route,
                delivery=delivery,
                conversation_id=observation_metadata["conversation_id"],
                turn_id=observation_metadata["turn_id"],
                archivist_mode=observation_metadata["archivist_mode"],
                answer_strategy=observation_metadata["answer_strategy"],
                http_status=response.status_code,
                duration_ms=duration_ms,
            )
            try:
                persisted = observation.as_dict()
                persisted.pop("schema", None)
                UsageLedger().record_public_request_observation(**persisted)
            except Exception:
                logger.exception(
                    "Could not persist public request observation request_id=%s",
                    request_id,
                )
            logger.info(
                "public_request_observation %s",
                json.dumps(
                    observation_log_payload(observation),
                    ensure_ascii=True,
                    separators=(",", ":"),
                    sort_keys=True,
                ),
            )
            return _with_public_security_headers(response)

        client_id = request.client.host if request.client is not None else "unknown"
        entered_gate = False
        gate_lease: _GateLease | None = None
        category = DEFAULT_CATEGORY
        if is_question:
            content_length = request.headers.get("content-length")
            if content_length:
                try:
                    too_large = int(content_length) > settings.public_max_request_bytes
                except ValueError:
                    too_large = True
                if too_large:
                    return finalize(
                        _public_safe_error(
                            status_code=413,
                            code="request_too_large",
                            message="This question is too large for the public demo.",
                            request_id=request_id,
                        )
                    )
            body_buffer = bytearray()
            async for chunk in request.stream():
                if len(body_buffer) + len(chunk) > settings.public_max_request_bytes:
                    return finalize(
                        _public_safe_error(
                            status_code=413,
                            code="request_too_large",
                            message="This question is too large for the public demo.",
                            request_id=request_id,
                        )
                    )
                body_buffer.extend(chunk)
            body = bytes(body_buffer)
            # Starlette's BaseHTTPMiddleware replays the cached body to the
            # route. Populate that cache only after the bounded stream read;
            # Request.body() would buffer an arbitrarily large upload first.
            request._body = body
            observation_metadata = _request_observation_metadata(body)
            category = _request_category(body)
            decision = gate.try_enter(client_id, category=category)
            if not decision.allowed:
                full_context_limited = category == FULL_CONTEXT_CATEGORY and decision.reason in {
                    "category_rate_limit",
                    "category_concurrency_limit",
                }
                return finalize(
                    _public_safe_error(
                        status_code=429,
                        code=(
                            "full_context_rate_limit" if full_context_limited else "request_limit"
                        ),
                        message=(
                            "Full-book answers are temporarily limited. Try a "
                            "retrieved-passage answer, or try again in a moment."
                            if full_context_limited
                            else "Archivist is busy. Please wait before trying again."
                        ),
                        request_id=request_id,
                        retry_after=decision.retry_after_seconds,
                    )
                )
            entered_gate = True
            gate_lease = _GateLease(lambda: gate.leave(client_id, category=category))
            request.state.public_gate_lease = gate_lease
        try:
            response = await call_next(request)
        except Exception:
            if request_id is None:
                raise
            logger.exception("Unhandled public question failure request_id=%s", request_id)
            response = _public_safe_error(
                status_code=500,
                code="public_request_failed",
                message="Archivist could not complete this request.",
                request_id=request_id,
            )
        finally:
            if (
                entered_gate
                and gate_lease is not None
                and not getattr(request.state, "public_gate_release_deferred", False)
            ):
                gate_lease.release()
        return finalize(response)

    if FRONTEND_DIST.exists():
        public_app.mount(
            "/assets",
            StaticFiles(directory=FRONTEND_DIST / "assets"),
            name="assets",
        )

    @public_app.get("/api/live")
    def public_liveness() -> dict[str, str]:
        """Process-only probe used while a new private disk is being seeded."""

        return {"status": "live"}

    @public_app.get("/api/health")
    def public_health() -> dict[str, str]:
        try:
            config = _public_project_config(settings)
            project = config["project"]
            if (
                not isinstance(project, Mapping)
                or project.get("embedded") is not True
                or not project.get("embedded_chunks")
                or project.get("embedded_chunks") != project.get("stats", {}).get("searchable_chunks")
            ):
                raise PublicSourceError("private corpus is not ready")
            return {"status": "ready"}
        except Exception:
            logger.exception("Public readiness check failed")
            raise HTTPException(
                status_code=503,
                detail={
                    "code": "service_not_ready",
                    "message": "Archivist is not ready.",
                },
            ) from None

    @public_app.get("/api/version")
    def public_version() -> dict[str, object]:
        """Expose only the closed, text-free identity of the running candidate."""

        try:
            return public_runtime_identity(
                corpus_manifest_path=runtime_manifest_path(settings.data_root))
        except PublicTelemetryIdentityError:
            logger.exception("Public runtime identity check failed")
            raise HTTPException(
                status_code=503,
                detail={
                    "code": "service_not_ready",
                    "message": "Archivist is not ready.",
                },
            ) from None

    @public_app.get("/api/config")
    def public_config() -> dict[str, object]:
        try:
            return _public_project_config(settings)
        except Exception:
            logger.exception("Public configuration check failed")
            raise HTTPException(
                status_code=503,
                detail={
                    "code": "service_not_ready",
                    "message": "Archivist is not ready.",
                },
            ) from None

    # Question trail, step 7 of 34 (Complete/public): Receive the browser's POST at this URL.
    # FastAPI parses and validates its JSON as PublicQuestionRequest before calling us.
    @public_app.post("/api/projects/current/question")
    def public_question(
        request: PublicQuestionRequest,
        http_request: Request,
    ) -> dict[str, object]:
        token = _PUBLIC_REQUEST_ID.set(getattr(http_request.state, "public_request_id", None))
        try:
            # Question trail, step 8 of 34 call: _run_public_question is defined above in this file,
            # backend/src/archivist/api/public_routes.py. Pass the request and server settings.
            return _run_public_question(request, settings)
        finally:
            _PUBLIC_REQUEST_ID.reset(token)

    # Question trail, step 7 of 34 (Progressive/public): Receive the streamed-answer request.
    # Preflight it, then arrange for the worker below to call the shared step 8 function.
    @public_app.post("/api/projects/current/question/progressive")
    async def public_progressive_question(
        request: PublicQuestionRequest,
        http_request: Request,
    ) -> StreamingResponse:
        request_id = getattr(http_request.state, "public_request_id", None)
        token = _PUBLIC_REQUEST_ID.set(request_id)
        try:
            _preflight_public_progressive_question(request, settings)
        finally:
            _PUBLIC_REQUEST_ID.reset(token)
        lease = getattr(http_request.state, "public_gate_lease", None)
        lifecycle = _StreamGateLifecycle(lease if isinstance(lease, _GateLease) else None)

        def run_progressive(
            progress: ProgressCallback,
            checked_claim: CheckedClaimCallback,
            stream_milestone: ProviderStreamMilestoneCallback,
        ) -> dict[str, object]:
            worker_token = _PUBLIC_REQUEST_ID.set(request_id)
            try:
                # Question trail, step 8 of 34 call (Progressive): _run_public_question is defined in
                # this file, backend/src/archivist/api/public_routes.py. Add progress callbacks.
                return _run_public_question(
                    request,
                    settings,
                    progress_callback=progress,
                    checked_claim_callback=checked_claim,
                    stream_milestone_callback=stream_milestone,
                )
            finally:
                _PUBLIC_REQUEST_ID.reset(worker_token)

        # Question trail, step 30 of 34 transport setup: _progressive_answer_response is
        # defined in backend/src/archivist/api/progressive_delivery.py. Set up delivery now;
        # its worker executes steps 8 onward before it can send the final response.
        response = _progressive_answer_response(
            run_progressive,
            public=True,
            lifecycle=lifecycle,
            trace_id=request_id,
        )
        if isinstance(lease, _GateLease):
            # The worker and stream now jointly own this lease. Middleware must
            # not release it when the StreamingResponse headers are returned.
            http_request.state.public_gate_release_deferred = True
        return response

    @public_app.api_route(
        "/api",
        methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS", "HEAD"],
    )
    @public_app.api_route(
        "/api/{full_path:path}",
        methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS", "HEAD"],
    )
    def public_api_not_found(full_path: str = "") -> JSONResponse:
        return JSONResponse(
            status_code=404,
            content={"detail": {"code": "not_found", "message": "Not found."}},
        )

    @public_app.get("/docs")
    @public_app.get("/redoc")
    @public_app.get("/openapi.json")
    def public_docs_not_found() -> JSONResponse:
        return JSONResponse(
            status_code=404,
            content={"detail": {"code": "not_found", "message": "Not found."}},
        )

    @public_app.get("/{full_path:path}")
    def public_app_shell(full_path: str) -> FileResponse:
        index_file = FRONTEND_DIST / "index.html"
        if index_file.exists():
            return FileResponse(
                index_file,
                headers={
                    "Cache-Control": "no-store, max-age=0",
                    "Pragma": "no-cache",
                },
            )
        raise HTTPException(status_code=404, detail="Frontend has not been built yet.")

    return public_app
