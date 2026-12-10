"""Keep archive indexing and search coordination stable as their code moves.

Plain language:
    Use invented passages and fake clients to check how searchable records are
    prepared, how an archive is selected, and what happens when a step fails.

Technical role:
    Characterize service entry points, batching, collection replacement, tracked
    embedding requests, trace hashes, retrieval delegation, and error ordering.
    No provider request or persistent vector database is used by these tests.
"""

from __future__ import annotations

import copy
import hashlib
from types import SimpleNamespace

import httpx
import pytest
from openai import (
    APIConnectionError,
    APITimeoutError,
    AuthenticationError,
    OpenAIError,
    RateLimitError,
)

from archivist.services import web_project


def test_embedding_request_keeps_model_operation_inputs_and_result_order(monkeypatch):
    client = object()
    texts = ["  Synthetic passage.  ", "Another invented passage — café."]
    calls = []

    def create_embeddings(supplied_client, **fields):
        calls.append((supplied_client, fields))
        return SimpleNamespace(
            data=[SimpleNamespace(embedding=[0.8, 0.1]), SimpleNamespace(embedding=[0.3, 0.7])]
        )

    monkeypatch.setattr(web_project, "EMBED_MODEL", "synthetic-model")
    monkeypatch.setattr(web_project, "tracked_embeddings_create", create_embeddings)
    assert web_project.embed_texts(client, texts) == [[0.8, 0.1], [0.3, 0.7]]
    assert calls == [
        (
            client,
            {
                "operation": "corpus_embedding",
                "model": "synthetic-model",
                "input": texts,
            },
        )
    ]


def provider_error(kind):
    request = httpx.Request("POST", "https://synthetic.invalid/embeddings")
    if kind == "connection":
        return APIConnectionError(request=request)
    if kind == "timeout":
        return APITimeoutError(request=request)
    if kind == "authentication":
        return AuthenticationError(
            "Synthetic authentication failure",
            response=httpx.Response(401, request=request),
            body={},
        )
    if kind in {"rate", "quota"}:
        return RateLimitError(
            "Synthetic rate failure",
            response=httpx.Response(429, request=request),
            body={"code": "insufficient_quota" if kind == "quota" else "rate_limit"},
        )
    return OpenAIError("Synthetic provider failure")


@pytest.mark.parametrize(
    "kind", ["connection", "timeout", "authentication", "rate", "quota", "other"]
)
def test_embedding_provider_failure_keeps_message_cause_and_single_attempt(monkeypatch, kind):
    error = provider_error(kind)
    calls = []

    def fail(*_args, **_kwargs):
        calls.append("attempt")
        raise error

    monkeypatch.setattr(web_project, "tracked_embeddings_create", fail)
    with pytest.raises(RuntimeError) as caught:
        web_project.embed_texts(object(), ["Synthetic passage"])
    assert str(caught.value) == web_project.friendly_openai_error(error)
    assert caught.value.__cause__ is error
    assert calls == ["attempt"]
    if kind == "quota":
        assert str(caught.value) == web_project.PROVIDER_CREDITS_EXHAUSTED_MESSAGE
    elif kind in {"connection", "timeout"}:
        assert "Could not reach OpenAI while building embeddings." in str(caught.value)
    elif kind == "authentication":
        assert "OpenAI authentication failed." in str(caught.value)
    elif kind == "rate":
        assert "OpenAI rate limit or quota was reached." in str(caught.value)
    else:
        assert str(caught.value) == "OpenAI request failed: Synthetic provider failure"


@pytest.mark.parametrize(
    "error", [ValueError("Synthetic value error"), RuntimeError("Synthetic budget stop")]
)
def test_non_provider_embedding_errors_propagate_unchanged(monkeypatch, error):
    def fail(*_args, **_kwargs):
        raise error

    monkeypatch.setattr(web_project, "tracked_embeddings_create", fail)
    with pytest.raises(type(error)) as caught:
        web_project.embed_texts(object(), ["Synthetic passage"])
    assert caught.value is error


def install_indexing(monkeypatch, count, *, delete_fails=False, fail_stage=None):
    events, batches, writes = [], [], []
    chunks = [
        {"chunk_id": f"synthetic-{i}", "document": "Notes.md", "text": f"Invented passage {i}"}
        for i in range(count)
    ]
    chunks.append(
        {"chunk_id": "skip", "document": "32_Bibliography.md", "text": "Excluded synthetic text"}
    )
    manifest = {"id": "synthetic", "settings": {"unchanged": True}}
    saved_result, client = object(), object()
    saved = []
    failure = RuntimeError("Synthetic indexing failure")

    class Collection:
        def get(self, *, include):
            assert include == []
            ids = [chunk_id for batch in writes for chunk_id in batch["ids"]]
            return {"ids": ids[:-1] if fail_stage == "incomplete" else ids}

        def upsert(self, **fields):
            events.append("upsert")
            if fail_stage == "upsert":
                raise failure
            writes.append(fields)

    class Store:
        def delete_collection(self, *, name):
            events.append(("delete", name))
            if delete_fails:
                raise RuntimeError("Synthetic missing collection")

        def get_or_create_collection(self, *, name):
            events.append(("collection", name))
            return Collection()

        def create_collection(self, *, name):
            events.append(("collection", name))
            return Collection()

    def load_manifest(_project_id):
        events.append("manifest")
        return manifest

    def load_chunks(_project_id):
        events.append("chunks")
        return chunks

    def create_client():
        events.append("provider")
        return client

    def create_store():
        events.append("store")
        return Store()

    def embed(supplied_client, texts):
        assert supplied_client is client
        events.append("embed")
        batches.append(list(texts))
        if fail_stage == "second_batch" and len(batches) == 2:
            raise failure
        return [[float(text.rsplit(" ", 1)[1])] for text in texts]

    def save(value):
        events.append("save")
        assert value is not manifest
        if fail_stage == "save":
            raise failure
        saved.append(value)
        return saved_result

    for name, callback in {
        "load_manifest": load_manifest,
        "load_project_chunks": load_chunks,
        "openai_client": create_client,
        "chroma_client": create_store,
        "embed_texts": embed,
        "save_manifest": save,
    }.items():
        monkeypatch.setattr(web_project, name, callback)
    return SimpleNamespace(
        events=events,
        batches=batches,
        writes=writes,
        chunks=chunks,
        manifest=manifest,
        result=saved_result,
        saved=saved,
        failure=failure,
    )


@pytest.mark.parametrize("count", [1, 50, 51])
@pytest.mark.parametrize(
    ("project_id", "delete_fails"),
    [
        ("current", False),
        ("County Records", False),
        ("County Records", True),
    ],
)
def test_indexing_preserves_filtering_batches_collection_rules_and_manifest(
    monkeypatch, count, project_id, delete_fails
):
    state = install_indexing(monkeypatch, count, delete_fails=delete_fails)
    before = copy.deepcopy(state.chunks)
    assert web_project.embed_project(project_id) is state.result
    assert state.events[:4] == ["manifest", "chunks", "provider", "store"]
    collection_name = web_project.collection_name(project_id)
    assert not any(isinstance(event, tuple) and event[0] == "delete" for event in state.events)
    published = state.saved[0]
    if project_id != "current":
        assert published["search_collection"].startswith(collection_name + "_build_")
        collection_name = published["search_collection"]
    assert ("collection", collection_name) in state.events
    assert [len(batch) for batch in state.batches] == ([count] if count <= 50 else [50, 1])
    assert [chunk_id for batch in state.writes for chunk_id in batch["ids"]] == [
        f"synthetic-{i}" for i in range(count)
    ]
    assert [vector for batch in state.writes for vector in batch["embeddings"]] == [
        [float(i)] for i in range(count)
    ]
    assert [chunk for batch in state.writes for chunk in batch["metadatas"]] == state.chunks[:-1]
    assert state.chunks == before
    assert state.manifest == {"id": "synthetic", "settings": {"unchanged": True}}
    assert {key: value for key, value in published.items() if key != "search_collection"} == {
        "id": "synthetic",
        "settings": {"unchanged": True},
        "embedded": True,
        "embedded_chunks": count,
    }
    assert state.events[-1] == "save"


@pytest.mark.parametrize("only_excluded", [False, True])
def test_empty_archive_fails_before_constructing_clients(monkeypatch, only_excluded):
    state = install_indexing(monkeypatch, 0)
    if not only_excluded:
        state.chunks.clear()
    with pytest.raises(RuntimeError, match="This project has no searchable chunks."):
        web_project.embed_project("current")
    assert state.events == ["manifest", "chunks"]
    assert "embedded" not in state.manifest


@pytest.mark.parametrize(
    ("fail_stage", "written_batches", "marked_embedded"),
    [
        ("second_batch", 1, False),
        ("upsert", 0, False),
        ("save", 2, False),
        ("incomplete", 2, False),
    ],
)
def test_indexing_failure_never_publishes_partial_writes(
    monkeypatch, fail_stage, written_batches, marked_embedded
):
    state = install_indexing(monkeypatch, 51, fail_stage=fail_stage)
    with pytest.raises(RuntimeError) as caught:
        web_project.embed_project("County Records")
    if fail_stage == "incomplete":
        assert "incomplete" in str(caught.value)
    else:
        assert caught.value is state.failure
    assert len(state.writes) == written_batches
    assert (state.manifest.get("embedded") is True) == marked_embedded
    assert ("save" in state.events) == (fail_stage == "save")
    assert state.saved == []
    deleted = [event[1] for event in state.events if isinstance(event, tuple) and event[0] == "delete"]
    assert len(deleted) == 1
    assert deleted[0].startswith("archivist_county_records_build_")
    assert state.manifest == {"id": "synthetic", "settings": {"unchanged": True}}


@pytest.mark.parametrize("project_id", ["current", "County Records"])
@pytest.mark.parametrize(
    ("has_chunks", "has_manifest"), [(False, False), (True, False), (False, True), (True, True)]
)
def test_archive_search_preserves_trace_hashes_inputs_and_call_order(
    tmp_path, monkeypatch, project_id, has_chunks, has_manifest
):
    monkeypatch.setattr(web_project, "DATA_ROOT", tmp_path)
    monkeypatch.setattr(web_project, "PROJECTS_DIR", tmp_path / "projects")
    current_chunks = tmp_path / "output/chunks.json"
    monkeypatch.setattr(web_project, "LEGACY_CHUNKS_FILE", current_chunks)
    current_chunks.parent.mkdir()
    (tmp_path / "output/edition_locators.json").write_text("{}", encoding="utf-8")
    chunks_file = current_chunks if project_id == "current" else web_project.chunks_path(project_id)
    if has_chunks:
        chunks_file.parent.mkdir(parents=True, exist_ok=True)
        chunks_file.write_bytes(b"synthetic chunks")
    if has_manifest:
        (tmp_path / "output/corpus_manifest.json").write_bytes(b"synthetic manifest")
    events, captured = [], {}
    client, collection, result = object(), object(), {"synthetic": "result"}
    chunks = [{"chunk_id": "synthetic", "text": "Invented text"}]

    class Store:
        def get_collection(self, *, name):
            events.append(("collection", name))
            return collection

    def core(query, supplied_collection, supplied_chunks, **fields):
        events.append("retrieve")
        captured.update(
            query=query, collection=supplied_collection, chunks=supplied_chunks, **fields
        )
        return result

    monkeypatch.setattr(web_project, "chroma_client", lambda: Store())
    monkeypatch.setattr(
        web_project, "load_project_chunks", lambda _id: events.append("chunks") or chunks
    )
    monkeypatch.setattr(web_project, "openai_client", lambda: events.append("provider") or client)
    monkeypatch.setattr(web_project, "retrieve_from_collection", core)
    assert (
        web_project.retrieve_project(project_id, "  Synthetic question?  ", n_results=3) is result
    )
    name = web_project.collection_name(project_id)
    assert events == [("collection", name), "chunks", "provider", "retrieve"]
    trace = {"project_id": project_id, "collection_name": name}
    if has_chunks:
        trace["chunks_sha256"] = hashlib.sha256(b"synthetic chunks").hexdigest()
    if project_id == "current" and has_manifest:
        trace["corpus_manifest_sha256"] = hashlib.sha256(b"synthetic manifest").hexdigest()
    assert captured == {
        "query": "  Synthetic question?  ",
        "collection": collection,
        "chunks": chunks,
        "n_results": 3,
        "embedding_client": client,
        "corpus": trace,
    }


@pytest.mark.parametrize("stage", ["collection", "chunks"])
def test_search_failure_does_not_construct_provider_client(monkeypatch, tmp_path, stage):
    error = RuntimeError("Synthetic unavailable data")
    monkeypatch.setattr(web_project, "LEGACY_CHUNKS_FILE", tmp_path / "absent.json")

    class Store:
        def get_collection(self, **_kwargs):
            if stage == "collection":
                raise error
            return object()

    def load_chunks(_project_id):
        raise error

    monkeypatch.setattr(web_project, "chroma_client", lambda: Store())
    monkeypatch.setattr(web_project, "load_project_chunks", load_chunks)
    monkeypatch.setattr(
        web_project, "openai_client", lambda: pytest.fail("Provider constructed too early")
    )
    with pytest.raises(RuntimeError) as caught:
        web_project.retrieve_project("current", "Synthetic question")
    assert caught.value is error


def test_semantic_search_stays_separate_and_uses_default_result_count(monkeypatch):
    collection, client, result = object(), object(), {"synthetic": "semantic"}
    captured = {}

    class Store:
        def get_collection(self, *, name):
            captured["name"] = name
            return collection

    def semantic(query, supplied_collection, **fields):
        captured.update(query=query, collection=supplied_collection, **fields)
        return result

    monkeypatch.setattr(web_project, "chroma_client", lambda: Store())
    monkeypatch.setattr(web_project, "openai_client", lambda: client)
    monkeypatch.setattr(web_project, "retrieve_semantic_from_collection", semantic)
    monkeypatch.setattr(
        web_project,
        "retrieve_from_collection",
        lambda *_args, **_kwargs: pytest.fail("Hybrid retrieval invoked"),
    )
    monkeypatch.setattr(
        web_project, "load_project_chunks", lambda _id: pytest.fail("Local corpus loaded")
    )
    assert web_project.retrieve_project_semantic("County Records", "Synthetic term") is result
    assert captured == {
        "name": "archivist_county_records",
        "query": "Synthetic term",
        "collection": collection,
        "n_results": 5,
        "embedding_client": client,
    }
