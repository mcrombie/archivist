"""Check the answer workflow without opening an archive or contacting a provider.

Plain language:
    Verify that missing evidence, failed archive checks, and spending limits stop
    the right work, and that time spent searching reduces the time left to write.

Technical role:
    Exercise the workflow with synthetic passages, fake clients, and a controlled
    clock. Keep cost-stop propagation distinct from ordinary answer fallbacks.
"""

from types import SimpleNamespace

import pytest

from archivist.answering import retrieved_answer_workflow as workflow
from archivist.answering.answer_progress import AnswerProgressStage
from archivist.data_access.costs import CostLimitExceeded
from archivist.modes.archivist_modes import ArchivistMode
from archivist.modes.perspectives import AnswerVoice, HistoriographicalLens, Worldview
from archivist.retrieval.query_planning import ResolvedTurn


CHUNKS = [
    {
        "document": "Synthetic council.md",
        "chunk_id": "synthetic_council_001",
        "paragraph_start": 1,
        "paragraph_end": 1,
        "text": "The fictional council built a bridge to connect the two villages across the river.",
    }
]


class RecordingClient:
    def __init__(self):
        self.options = []

    def with_options(self, **options):
        self.options.append(options)
        return self


def _run(
    *,
    client_factory,
    question="Why did the council build a bridge?",
    mode=ArchivistMode.PROFESSIONAL,
    passed=True,
    stages=None,
    book_outline=None,
):
    return workflow.run_retrieved_answer(
        original_question=question,
        resolved_turn=ResolvedTurn(standalone_question=question, trusted_user_texts=(question,)),
        collection_handle=object(),
        chunks=CHUNKS,
        corpus_trace={"project_id": "synthetic"},
        client_factory=client_factory,
        n_results=5,
        archivist_mode=mode,
        historiographical_lens=HistoriographicalLens.EVIDENCE_FIRST,
        voice=AnswerVoice.SCHOLARLY,
        worldview=Worldview.NONE,
        integrity=SimpleNamespace(passed=passed),
        progress_callback=stages.append if stages is not None else None,
        checked_claim_callback=None,
        book_outline=book_outline,
    )


def _install_retrieval(monkeypatch, chunks):
    monkeypatch.setattr(workflow, "retrieve_from_collection", lambda *_args, **_kwargs: object())
    monkeypatch.setattr(
        workflow,
        "plan_context_chunks",
        lambda *_args, **_kwargs: SimpleNamespace(final_chunks=chunks),
    )


@pytest.mark.parametrize(
    "question,mode",
    [
        ("Why did the council build a bridge?", ArchivistMode.ESSENTIAL),
        ("Why did the council build a bridge?", ArchivistMode.PROFESSIONAL),
        ("How are you?", ArchivistMode.PROFESSIONAL),
    ],
)
def test_failed_integrity_stops_before_client_creation(question, mode):
    stages = []
    result = _run(
        question=question,
        mode=mode,
        passed=False,
        stages=stages,
        client_factory=lambda: pytest.fail("failed integrity must prevent provider access"),
    )
    assert result.status == "corpus_integrity_failed"
    assert result.final_chunks == []
    assert stages == []
    assert result.diagnostics["generation"]["structured_generation_called"] is False


@pytest.mark.parametrize("mode", [ArchivistMode.ESSENTIAL, ArchivistMode.PROFESSIONAL])
def test_empty_evidence_does_not_start_authoring(monkeypatch, mode):
    _install_retrieval(monkeypatch, [])
    monkeypatch.setattr(
        workflow,
        "generate_authored_response",
        lambda *_args, **_kwargs: pytest.fail("empty evidence must not start authoring"),
    )
    stages = []
    result = _run(mode=mode, client_factory=RecordingClient, stages=stages)
    assert result.status == "retrieval_authored_direct"
    assert result.final_chunks == []
    assert result.evidence_decision == "indeterminate"
    assert AnswerProgressStage.GENERATING_ANSWER not in stages
    assert stages[-1] == AnswerProgressStage.VALIDATING_ANSWER
    assert result.diagnostics["generation"]["structured_generation_called"] is False


@pytest.mark.parametrize(
    "operation",
    [
        "retrieve_from_collection",
        "generate_authored_response",
        "generate_character_conversation",
    ],
)
def test_spending_stop_propagates_instead_of_becoming_an_answer(monkeypatch, operation):
    _install_retrieval(monkeypatch, CHUNKS)
    stop = CostLimitExceeded({"reason": "synthetic spending stop"})
    attempts = []

    def stop_operation(*_args, **_kwargs):
        attempts.append(operation)
        raise stop

    monkeypatch.setattr(workflow, operation, stop_operation)
    question = (
        "How are you?"
        if operation == "generate_character_conversation"
        else "Why did the council build a bridge?"
    )
    with pytest.raises(CostLimitExceeded) as raised:
        _run(question=question, client_factory=RecordingClient)
    assert raised.value is stop
    assert attempts == [operation]


def test_search_time_reduces_authoring_allowance_without_an_extra_client(monkeypatch):
    _install_retrieval(monkeypatch, CHUNKS)
    now = [0]
    monkeypatch.setattr(workflow, "perf_counter_ns", lambda: now[0])

    def retrieve(*_args, **_kwargs):
        now[0] = 7_000_000_000
        return object()

    attempts = []

    def author(client, **_kwargs):
        attempts.append(client)
        raise RuntimeError("synthetic provider failure")

    monkeypatch.setattr(workflow, "retrieve_from_collection", retrieve)
    monkeypatch.setattr(workflow, "generate_authored_response", author)
    clients = []

    def factory():
        client = RecordingClient()
        clients.append(client)
        return client

    result = _run(client_factory=factory)
    assert len(clients) == 1
    assert attempts == clients
    assert [options["timeout"] for options in clients[0].options if "timeout" in options] == [
        8.0,
        28.0,
    ]
    assert all(options["max_retries"] == 0 for options in clients[0].options)
    assert result.status == "retrieval_authored_fallback"
    assert result.final_chunks
    assert result.diagnostics["stage_timings_ms"]["retrieval"] == 7000.0
