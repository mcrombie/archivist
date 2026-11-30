"""Preserve book-index behavior while giving its tools their own module.

Plain language:
    Use invented passages to check suggested names/topics, searches of an existing
    index, and the sequence used to draft an entry. No real model is contacted.

Technical role:
    Exercise service entry points with fake loaders and provider calls, retaining
    ordering, limits, filtering, prompt inputs, usage settings, and failure timing.
"""

from types import SimpleNamespace

import pytest

from archivist.config.model_config import GENERATOR_SETTINGS
from archivist.data_access.costs import CostLimitExceeded
from archivist.modes.prompts import build_index_prompt_web
from archivist.services import web_project


@pytest.mark.parametrize(
    "term,limit,expected",
    [
        (" OAK ", 8, ["first", "second", "third"]),
        ("oak", 1, ["first"]),
        ("oak", 0, []),
        ("oak", -1, ["first", "second"]),
        ("  ", 8, []),
        ("missing", 8, []),
    ],
)
def test_existing_index_search_keeps_substring_order_filters_and_limits(
    monkeypatch,
    term,
    limit,
    expected,
):
    chunks = [
        {"chunk_id": "first", "document": "Index.md", "text": "Oak Hollow"},
        {"chunk_id": "excluded", "document": "32_Bibliography.md", "text": "Oak"},
        {"chunk_id": "second", "document": "Index.md", "text": "OAKWOOD"},
        {"chunk_id": "third", "document": "Index.md", "text": "an oak grove"},
    ]
    loaded = []

    def load(project_id):
        loaded.append(project_id)
        return chunks

    monkeypatch.setattr(web_project, "load_existing_index_chunks", load)
    result = web_project.search_existing_index("synthetic", term, limit=limit)
    assert [chunk["chunk_id"] for chunk in result] == expected
    assert loaded == ["synthetic"]
    assert all(any(chunk is original for original in chunks) for chunk in result)


def test_existing_index_search_defaults_to_eight_matches(monkeypatch):
    chunks = [{"chunk_id": str(i), "text": "Oak"} for i in range(10)]
    monkeypatch.setattr(web_project, "load_existing_index_chunks", lambda _project: chunks)
    assert web_project.search_existing_index("synthetic", "Oak") == chunks[:8]


@pytest.mark.parametrize(
    "limit,expected",
    [
        (50, [("Clara Mercer", 2), ("Oak Hollow", 1), ("Rowan Vale", 1)]),
        (2, [("Clara Mercer", 2), ("Oak Hollow", 1)]),
        (0, []),
        (-1, []),
    ],
)
def test_candidate_terms_keep_counts_tie_order_filters_and_limits(monkeypatch, limit, expected):
    chunks = [
        {
            "document": "Synthetic.md",
            "text": "Clara Mercer visited Oak Hollow. Clara   Mercer met Rowan Vale.",
        },
        {"document": "Synthetic.md", "text": "The Bridge stood. Chapter Seven ended. Ada left."},
        {"document": "32_Bibliography.md", "text": "Excluded Person. Excluded Person."},
        {"document": "Empty.md"},
    ]
    monkeypatch.setattr(web_project, "load_project_chunks", lambda _project: chunks)
    monkeypatch.setattr(
        web_project, "openai_client", lambda: pytest.fail("term suggestions are local")
    )
    result = web_project.candidate_terms("synthetic", limit=limit)
    assert result == [{"term": term, "count": count} for term, count in expected]


def test_empty_archive_has_no_candidate_terms(monkeypatch):
    monkeypatch.setattr(web_project, "load_project_chunks", lambda _project: [])
    assert web_project.candidate_terms("synthetic") == []


def _install_generation(monkeypatch, *, fail_at=None, error=None):
    chunks = [
        {
            "chunk_id": "synthetic_001",
            "document": "Synthetic.md",
            "paragraph_start": 1,
            "paragraph_end": 1,
            "text": "Clara Mercer built a bridge in the fictional village.",
        }
    ]
    existing = [{"document": "Index.md", "text": "Clara Mercer, bridge builder."}]
    events = []
    requests = []
    client = object()

    def record(stage):
        events.append(stage)
        if stage == fail_at:
            raise error

    def retrieve(project_id, term, n_results=5):
        record("retrieve")
        assert (project_id, term, n_results) == ("synthetic", " Clara Mercer ", 5)
        return {"metadatas": [[]], "distances": [[]]}

    def load(project_id):
        record("load")
        assert project_id == "synthetic"
        return chunks

    def load_index(project_id):
        record("index")
        assert project_id == "synthetic"
        return existing

    def factory():
        record("client")
        return client

    def create(supplied_client, **fields):
        record("create")
        assert supplied_client is client
        requests.append(fields)
        return SimpleNamespace(output_text="Synthetic entry.")

    monkeypatch.setattr(web_project, "retrieve_project_semantic", retrieve)
    monkeypatch.setattr(web_project, "load_project_chunks", load)
    monkeypatch.setattr(web_project, "load_existing_index_chunks", load_index)
    monkeypatch.setattr(web_project, "openai_client", factory)
    monkeypatch.setattr(web_project, "tracked_responses_create", create)
    monkeypatch.setattr(
        web_project,
        "retrieve_project",
        lambda *_args, **_kwargs: pytest.fail("book indexing uses semantic retrieval"),
    )
    return SimpleNamespace(chunks=chunks, existing=existing, events=events, requests=requests)


@pytest.mark.parametrize("consult", [False, True])
def test_entry_generation_preserves_inputs_settings_results_and_call_order(monkeypatch, consult):
    harness = _install_generation(monkeypatch)
    result = web_project.generate_index_entry("synthetic", " Clara Mercer ", consult)
    expected_existing = harness.existing if consult else []
    assert result == ("Synthetic entry.", harness.chunks, expected_existing)
    assert harness.events == [
        "retrieve",
        "load",
        *(["index"] if consult else []),
        "client",
        "create",
    ]
    assert harness.requests == [
        {
            "operation": "index_generation",
            "input": build_index_prompt_web(" Clara Mercer ", harness.chunks, expected_existing),
            **GENERATOR_SETTINGS.responses_create_kwargs(),
        }
    ]


@pytest.mark.parametrize("stage", ["retrieve", "load", "index", "client", "create"])
def test_entry_failure_stops_later_work_and_preserves_exception(monkeypatch, stage):
    error = RuntimeError("synthetic failure")
    harness = _install_generation(monkeypatch, fail_at=stage, error=error)
    with pytest.raises(RuntimeError) as raised:
        web_project.generate_index_entry("synthetic", " Clara Mercer ", True)
    assert raised.value is error
    order = ["retrieve", "load", "index", "client", "create"]
    assert harness.events == order[: order.index(stage) + 1]


def test_entry_spending_limit_propagates_without_an_extra_attempt(monkeypatch):
    error = CostLimitExceeded({"reason": "synthetic spending stop"})
    harness = _install_generation(monkeypatch, fail_at="create", error=error)
    with pytest.raises(CostLimitExceeded) as raised:
        web_project.generate_index_entry("synthetic", " Clara Mercer ", False)
    assert raised.value is error
    assert harness.events == ["retrieve", "load", "client", "create"]
