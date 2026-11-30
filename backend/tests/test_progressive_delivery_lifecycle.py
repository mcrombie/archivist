"""Check what happens when an answer worker and its browser stream finish apart.

Plain language:
    A reader can close the page while an answer is still being prepared. These
    tests keep a fake worker busy and check that its request slot stays reserved
    until both the work and the browser response have ended.

Technical role:
    Exercise the streaming response iterator with thread events and no provider
    calls, covering heartbeats, worker retention, one-time release, and timing logs.
"""

from __future__ import annotations

import asyncio
import json
import logging
from threading import Event

import pytest

from archivist.api import progressive_delivery as delivery


@pytest.mark.parametrize("first_to_finish", ["stream", "worker"])
def test_request_slot_waits_for_worker_and_stream(first_to_finish, monkeypatch, caplog):
    monkeypatch.setattr(delivery, "_STREAM_HEARTBEAT_SECONDS", 0.001)
    caplog.set_level(logging.INFO, logger="web_api")
    started = Event()
    finish_worker = Event()
    releases = []
    calls = []
    trace_id = f"synthetic-lifecycle-{first_to_finish}"
    result = {"answer": "Synthetic answer.", "answer_status": "answered", "sources": []}
    lease = delivery._GateLease(lambda: releases.append("released"))
    lifecycle = delivery._StreamGateLifecycle(lease)

    def timing_records():
        return [
            json.loads(record.getMessage().split(" ", 1)[1])
            for record in caplog.records
            if record.getMessage().startswith("progressive_delivery_timing ")
            and trace_id in record.getMessage()
        ]

    def worker(*_callbacks):
        calls.append("called")
        started.set()
        if not finish_worker.wait(timeout=5):
            raise RuntimeError("Synthetic worker was not released by its test.")
        return result

    async def scenario():
        original_tasks = set(delivery._ANSWER_WORKER_TASKS)
        response = delivery._progressive_answer_response(
            worker, public=True, lifecycle=lifecycle, trace_id=trace_id
        )
        stream = response.body_iterator
        tasks = set()
        try:
            accepted = json.loads(await anext(stream))
            assert accepted["type"] == "stage"
            assert accepted["stage"] == "accepted"
            assert await asyncio.to_thread(started.wait, 2)
            tasks = delivery._ANSWER_WORKER_TASKS - original_tasks
            assert len(tasks) == 1

            heartbeat = json.loads(await asyncio.wait_for(anext(stream), timeout=2))
            assert heartbeat["type"] == "heartbeat"
            assert heartbeat["sequence"] == accepted["sequence"] + 1

            if first_to_finish == "stream":
                await stream.aclose()
                assert not lease.released
                assert not releases
                assert not timing_records()
                assert tasks <= delivery._ANSWER_WORKER_TASKS
                assert all(not task.done() for task in tasks)
                finish_worker.set()
                await asyncio.wait_for(asyncio.gather(*tasks), timeout=2)
            else:
                finish_worker.set()
                await asyncio.wait_for(asyncio.gather(*tasks), timeout=2)
                assert not lease.released
                assert not releases
                assert not timing_records()
                remaining = [json.loads(frame) async for frame in stream]
                assert [frame["type"] for frame in remaining] == ["complete"]
                assert remaining[0]["result"] == result
                assert remaining[0]["sequence"] == heartbeat["sequence"] + 1

            await asyncio.sleep(0)
            assert lease.released
            assert releases == ["released"]
            assert calls == ["called"]
            assert not tasks.intersection(delivery._ANSWER_WORKER_TASKS)
            records = timing_records()
            assert len(records) == 1
            assert records[0]["outcome"] == (
                "interrupted" if first_to_finish == "stream" else "complete"
            )
            assert "Synthetic answer." not in json.dumps(records)
            lifecycle.stream_finished()
            lifecycle.worker_finished()
            assert releases == ["released"]
        finally:
            finish_worker.set()
            await stream.aclose()
            pending = delivery._ANSWER_WORKER_TASKS - original_tasks
            if pending:
                await asyncio.wait_for(asyncio.gather(*pending), timeout=3)

    asyncio.run(scenario())
