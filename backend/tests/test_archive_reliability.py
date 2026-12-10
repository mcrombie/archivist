"""Plain language:
    A failed index rebuild must leave an archive searchable, and paid development
    tools must stop when the local budget is exhausted.

Technical role:
    Exercise atomic manifest publication and real temporary Chroma collections with
    invented vectors. Mock provider/ledger boundaries; no paid requests are made.
"""

import json

import chromadb
import pytest
from fastapi import HTTPException

from archivist.api import development_routes
from archivist.api.request_models import IndexEntryRequest
from archivist.data_access import archive_files, costs
from archivist.services import web_project


@pytest.mark.parametrize("tool", ["embed", "index_entry"])
@pytest.mark.parametrize("exhausted", [True, False])
def test_development_archive_tools_enforce_budget(monkeypatch, tool, exhausted):
    budget = {"hard_limit_enabled": True, "exceeded": exhausted}
    checked = []

    class Ledger:
        def budget_state(self):
            checked.append(True)
            return budget

    monkeypatch.setattr(costs, "UsageLedger", Ledger)
    calls = []

    def work(*_args, **_kwargs):
        assert costs.current_usage_context().enforce_budget
        # The tracked provider boundary must recheck even after the route's preflight.
        costs.enforce_usage_budget()
        calls.append(True)
        return {} if tool == "embed" else ("Synthetic entry", [], [])

    monkeypatch.setattr(development_routes, "embed_project", work)
    monkeypatch.setattr(development_routes, "generate_index_entry", work)

    def invoke():
        if tool == "embed":
            return development_routes.embed("synthetic")
        return development_routes.index_entry("synthetic", IndexEntryRequest(term="Invented"))

    if exhausted:
        with pytest.raises(HTTPException) as caught:
            invoke()
        assert caught.value.status_code == 402
        assert caught.value.detail["code"] == "cost_limit_exceeded"
        assert calls == []
        assert len(checked) == 1
    else:
        invoke()
        assert calls == [True]
        assert len(checked) == 2


def test_failed_atomic_manifest_replace_preserves_previous_bytes(tmp_path, monkeypatch):
    path = tmp_path / "manifest.json"
    original = b'{"search_collection": "working"}\n'
    path.write_bytes(original)

    def fail(*_args):
        raise OSError("Synthetic publication failure")

    monkeypatch.setattr(archive_files.os, "replace", fail)
    with pytest.raises(OSError, match="publication failure"):
        archive_files.write_json_atomic(path, {"search_collection": "replacement"})
    assert path.read_bytes() == original
    assert list(tmp_path.iterdir()) == [path]


@pytest.mark.parametrize("failure", [None, "second_batch", "publish"])
def test_custom_rebuild_keeps_working_index_until_atomic_publication(tmp_path, monkeypatch, failure):
    monkeypatch.setattr(web_project, "PROJECTS_DIR", tmp_path / "projects")
    monkeypatch.setattr(web_project, "DATA_ROOT", tmp_path)
    store = chromadb.PersistentClient(path=str(tmp_path / "chroma"))
    monkeypatch.setattr(web_project, "chroma_client", lambda: store)
    monkeypatch.setattr(web_project, "openai_client", lambda: object())
    project_id = "synthetic"
    old_name = web_project.collection_name(project_id)
    old = store.create_collection(old_name)
    old.upsert(ids=["old"], embeddings=[[1.0, 0.0]], metadatas=[{"text": "Old invented source"}])
    web_project.save_manifest({"id": project_id, "embedded": True, "embedded_chunks": 1})
    path = web_project.manifest_path(project_id)
    original = path.read_bytes()
    chunks = [{"chunk_id": f"new-{i}", "text": f"Invented source {i}", "document": "Notes.md"}
              for i in range(51)]
    monkeypatch.setattr(web_project, "load_project_chunks", lambda _id: chunks)
    calls = []

    def embed(_client, texts):
        # The old collection stays selected during every batch, even once writes begin.
        assert web_project.active_collection_name(project_id) == old_name
        assert old.get(include=[])["ids"] == ["old"]
        calls.append(len(texts))
        if failure == "second_batch" and len(calls) == 2:
            raise RuntimeError("Synthetic embedding failure")
        return [[0.0, 1.0] for _ in texts]

    monkeypatch.setattr(web_project, "embed_texts", embed)
    if failure == "publish":
        def fail(*_args):
            raise OSError("Synthetic publication failure")
        monkeypatch.setattr(archive_files.os, "replace", fail)

    if failure:
        with pytest.raises((RuntimeError, OSError), match="Synthetic"):
            web_project.embed_project(project_id)
        assert path.read_bytes() == original
        assert web_project.active_collection_name(project_id) == old_name
        assert [collection.name for collection in store.list_collections()] == [old_name]
    else:
        result = web_project.embed_project(project_id)
        name = result["search_collection"]
        assert name != old_name
        assert web_project.active_collection_name(project_id) == name
        assert web_project.chroma_collection_count(project_id) == 51
        assert json.loads(path.read_bytes())["embedded_chunks"] == 51
        selected = []

        def retrieve(_query, collection, *_args, **_kwargs):
            selected.append(collection.name)
            return collection.get(include=[])

        monkeypatch.setattr(web_project, "retrieve_from_collection", retrieve)
        monkeypatch.setattr(web_project, "retrieve_semantic_from_collection", retrieve)
        assert len(web_project.retrieve_project(project_id, "Synthetic query")["ids"]) == 51
        assert len(web_project.retrieve_project_semantic(project_id, "Synthetic term")["ids"]) == 51
        assert selected == [name, name]
    assert old.query(query_embeddings=[[1.0, 0.0]], n_results=1)["ids"] == [["old"]]
