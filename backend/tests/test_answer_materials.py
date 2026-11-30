"""Keep answer-material loading and checking stable as they move into one module.

Plain language:
    Use invented files and a fake archive to check what reaches an answer workflow,
    including missing records and failures before any model can be contacted.

Technical role:
    Exercise both service callers, trace hashes, identity-check arguments, dispatch,
    callback order, and the distinct missing-manifest rules with offline test doubles.
"""

import hashlib
import json
from types import SimpleNamespace

import pytest

from archivist.answering.answer_progress import AnswerProgressStage
from archivist.answering.rag_pipeline import AnswerStrategy
from archivist.retrieval.query_planning import ResolvedTurn
from archivist.services import web_project


def _install(monkeypatch, tmp_path, *, passed=True, fail_at=None):
    output = tmp_path / "output"
    output.mkdir()
    chunks_file = output / "chunks.json"
    chunks_file.write_bytes(b"synthetic chunk identity bytes")
    manifest_file = output / "corpus_manifest.json"
    manifest_bytes = b'{ "synthetic": true, "edition": "test" }\n'
    manifest_file.write_bytes(manifest_bytes)
    # A bundle marker prevents a missing manifest from falling back to private fixtures.
    (output / "edition_locators.json").write_text("{}", encoding="utf-8")
    chunks = [{"chunk_id": "synthetic_001", "text": "An invented bridge connected two villages."}]
    integrity = SimpleNamespace(passed=passed)
    events, checks, runs, stages = [], [], [], []
    error = RuntimeError("synthetic material failure")
    collection = SimpleNamespace(configuration={"hnsw": {"space": "l2"}})
    turn = ResolvedTurn(
        standalone_question="Why was the bridge built?",
        trusted_user_texts=("Why was the bridge built?",),
    )

    def record(stage):
        events.append(stage)
        if stage == fail_at:
            raise error

    def get_collection(*, name):
        record("collection")
        assert name == "manuscript"
        return collection

    def store():
        record("store")
        return SimpleNamespace(get_collection=get_collection)

    def load(project_id):
        record("chunks")
        assert project_id == "current"
        return chunks

    def check(**kwargs):
        record("check")
        checks.append(kwargs)
        return integrity

    def resolve(*_args):
        record("resolve")
        return turn

    def provider():
        record("provider")
        return client

    def run(**kwargs):
        record("run")
        runs.append(kwargs)
        return SimpleNamespace(diagnostics={})

    client = object()
    monkeypatch.setattr(web_project, "DATA_ROOT", tmp_path)
    monkeypatch.setattr(web_project, "LEGACY_CHUNKS_FILE", chunks_file)
    monkeypatch.setattr(web_project, "chroma_client", store)
    monkeypatch.setattr(web_project, "load_project_chunks", load)
    monkeypatch.setattr(web_project, "preflight_answer_corpus", check)
    monkeypatch.setattr(web_project, "resolve_application_compiled_turn", resolve)
    monkeypatch.setattr(web_project, "resolve_conversation_turn", resolve)
    monkeypatch.setattr(web_project, "openai_client", provider)
    for name in (
        "run_retrieved_answer",
        "run_evidence_planned_answer",
        "run_full_context_answer",
    ):
        monkeypatch.setattr(web_project, name, run)
    return SimpleNamespace(
        chunks=chunks,
        collection=collection,
        integrity=integrity,
        events=events,
        checks=checks,
        runs=runs,
        stages=stages,
        error=error,
        client=client,
        provider=provider,
        turn=turn,
        chunks_file=chunks_file,
        manifest_file=manifest_file,
        manifest_bytes=manifest_bytes,
    )


def _ask(harness, path="current_rag"):
    return web_project.answer_project_question_result(
        "current",
        "Why was the bridge built?",
        application_compiled=path == "current_rag",
        answer_strategy=AnswerStrategy.FULL_CONTEXT
        if path == "full_context"
        else AnswerStrategy.RAG,
        progress_callback=harness.stages.append,
    )


def _call(harness, caller):
    return web_project.current_answer_corpus_integrity() if caller == "readiness" else _ask(harness)


@pytest.mark.parametrize("path", ["current_rag", "historical_rag", "full_context"])
@pytest.mark.parametrize("passed", [True, False])
def test_loaded_materials_keep_identity_hashes_and_dispatch_order(
    monkeypatch, tmp_path, path, passed
):
    harness = _install(monkeypatch, tmp_path, passed=passed)
    result = _ask(harness, path)
    assert harness.checks == [
        {
            "collection_handle": harness.collection,
            "chunks": harness.chunks,
            "corpus_manifest": {"synthetic": True, "edition": "test"},
            "corpus_manifest_sha256": hashlib.sha256(harness.manifest_bytes).hexdigest(),
            "require_store_identity": True,
        }
    ]
    assert len(harness.runs) == 1
    run = harness.runs[0]
    assert run["collection_handle"] is harness.collection
    assert run["chunks"] is harness.chunks
    assert run["corpus_trace"] == {
        "project_id": "current",
        "collection_name": "manuscript",
        "hnsw_space": "l2",
        "chunks_sha256": hashlib.sha256(harness.chunks_file.read_bytes()).hexdigest(),
        "corpus_manifest_sha256": hashlib.sha256(harness.manifest_bytes).hexdigest(),
    }
    expected = ["store", "collection", "chunks", "check"]
    if passed:
        expected.append("resolve")
        assert run["resolved_turn"] is harness.turn
    else:
        assert run["resolved_turn"].standalone_question == "Why was the bridge built?"
        assert run["resolved_turn"].trusted_user_texts == ("Why was the bridge built?",)
    if path == "current_rag":
        assert run["integrity"] is harness.integrity
        assert run["client_factory"] is harness.provider
    else:
        assert run["corpus_integrity"] is harness.integrity
        assert run["corpus_manifest"] is harness.checks[0]["corpus_manifest"]
        assert run["corpus_manifest_sha256"] == harness.checks[0]["corpus_manifest_sha256"]
        assert (run["client"] is harness.client) is passed
        if passed:
            expected.append("provider")
    assert harness.events == [*expected, "run"]
    assert harness.stages == [
        AnswerProgressStage.CHECKING_CORPUS,
        AnswerProgressStage.RESOLVING_QUESTION,
    ]
    assert result.diagnostics["stage_timings_ms"]["preflight"] >= 0


def test_readiness_returns_the_exact_check_result(monkeypatch, tmp_path):
    harness = _install(monkeypatch, tmp_path, passed=False)
    assert web_project.current_answer_corpus_integrity() is harness.integrity
    assert harness.events == ["store", "collection", "chunks", "check"]
    assert harness.checks[0]["require_store_identity"] is True
    assert (
        harness.checks[0]["corpus_manifest_sha256"]
        == hashlib.sha256(harness.manifest_bytes).hexdigest()
    )


@pytest.mark.parametrize("caller", ["readiness", "question"])
def test_missing_manifest_preserves_the_callers_different_rules(monkeypatch, tmp_path, caller):
    harness = _install(monkeypatch, tmp_path, passed=False)
    harness.manifest_file.unlink()
    if caller == "readiness":
        with pytest.raises(FileNotFoundError, match="^The corpus manifest is unavailable\\.$"):
            _call(harness, caller)
        assert harness.events == ["store", "collection", "chunks"]
    else:
        _call(harness, caller)
        assert harness.events == ["store", "collection", "chunks", "check", "run"]
        assert harness.checks[0]["corpus_manifest"] is None
        assert harness.checks[0]["corpus_manifest_sha256"] is None
        assert "corpus_manifest_sha256" not in harness.runs[0]["corpus_trace"]
        assert harness.runs[0]["integrity"] is harness.integrity


@pytest.mark.parametrize("caller", ["readiness", "question"])
def test_malformed_manifest_stops_before_integrity_check(monkeypatch, tmp_path, caller):
    harness = _install(monkeypatch, tmp_path)
    harness.manifest_file.write_bytes(b"{ invalid synthetic json")
    with pytest.raises(json.JSONDecodeError):
        _call(harness, caller)
    assert harness.events == ["store", "collection", "chunks"]


@pytest.mark.parametrize("caller", ["readiness", "question"])
@pytest.mark.parametrize("stage", ["store", "collection", "chunks", "check"])
def test_loading_failure_preserves_exception_and_stops_later_work(
    monkeypatch, tmp_path, caller, stage
):
    harness = _install(monkeypatch, tmp_path, fail_at=stage)
    with pytest.raises(RuntimeError) as raised:
        _call(harness, caller)
    assert raised.value is harness.error
    order = ["store", "collection", "chunks", "check"]
    assert harness.events == order[: order.index(stage) + 1]


@pytest.mark.parametrize(
    "configuration,space",
    [
        (None, None),
        ({}, None),
        ({"hnsw": None}, None),
        ({"hnsw": {}}, ""),
        ({"hnsw": {"space": "cosine"}}, "cosine"),
    ],
)
def test_trace_keeps_existing_store_configuration_handling(
    monkeypatch, tmp_path, configuration, space
):
    harness = _install(monkeypatch, tmp_path)
    harness.collection.configuration = configuration
    _ask(harness)
    trace = harness.runs[0]["corpus_trace"]
    if space is None:
        assert "hnsw_space" not in trace
    else:
        assert trace["hnsw_space"] == space


@pytest.mark.parametrize("caller", ["readiness", "question"])
def test_only_question_path_reads_the_passage_file_for_a_trace_hash(monkeypatch, tmp_path, caller):
    harness = _install(monkeypatch, tmp_path)
    path_type = type(harness.chunks_file)
    read_bytes = path_type.read_bytes
    error = PermissionError("synthetic unreadable passage identity")

    def guarded_read(path):
        if path == harness.chunks_file:
            raise error
        return read_bytes(path)

    monkeypatch.setattr(path_type, "read_bytes", guarded_read)
    if caller == "question":
        with pytest.raises(PermissionError) as raised:
            _call(harness, caller)
        assert raised.value is error
        assert harness.events == ["store", "collection", "chunks"]
    else:
        assert _call(harness, caller) is harness.integrity
        assert harness.events == ["store", "collection", "chunks", "check"]
