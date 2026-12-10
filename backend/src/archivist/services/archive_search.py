"""Connect an archive's search entry points to the shared retrieval code.

Plain language:
    Find the right archive collection, identify its prepared passages, and ask
    the existing search engine for results. Keep the ordinary combined search
    and the meaning-only search used by book-index entry generation distinct.

Technical role:
    Own retrieve_project and retrieve_project_semantic coordination, including
    corpus trace hashes. Receive configured paths, client factories, loaders,
    and retrieval functions explicitly. Ranking stays in retrieval.retrieval;
    the built-in answer pipeline retains its separate preflight and coordination.
"""

from __future__ import annotations

import hashlib
from collections.abc import Callable
from pathlib import Path
from typing import Any

from openai import OpenAI

from archivist.data_access.corpus import runtime_manifest_path


def retrieve_project(
    project_id: str,
    query: str,
    n_results: int = 5,
    *,
    data_root: Path,
    current_chunks_file: Path,
    chunks_path: Callable[[str], Path],
    chroma_client: Callable[[], Any],
    load_project_chunks: Callable[[str], list[dict[str, Any]]],
    openai_client: Callable[[], OpenAI],
    retrieve_from_collection: Callable[..., dict[str, Any]],
    active_collection_name: Callable[[str], str],
) -> dict[str, Any]:
    name = active_collection_name(project_id)
    collection = chroma_client().get_collection(name=name)
    chunks_file = current_chunks_file if project_id == "current" else chunks_path(project_id)
    corpus_trace: dict[str, object] = {
        "project_id": project_id,
        "collection_name": name,
    }
    if chunks_file.is_file():
        corpus_trace["chunks_sha256"] = hashlib.sha256(chunks_file.read_bytes()).hexdigest()
    corpus_manifest = runtime_manifest_path(data_root)
    if project_id == "current" and corpus_manifest.is_file():
        corpus_trace["corpus_manifest_sha256"] = hashlib.sha256(
            corpus_manifest.read_bytes()
        ).hexdigest()
    return retrieve_from_collection(
        query,
        collection,
        load_project_chunks(project_id),
        n_results=n_results,
        embedding_client=openai_client(),
        corpus=corpus_trace,
    )


def retrieve_project_semantic(
    project_id: str,
    query: str,
    n_results: int = 5,
    *,
    chroma_client: Callable[[], Any],
    openai_client: Callable[[], OpenAI],
    retrieve_semantic_from_collection: Callable[..., dict[str, Any]],
    active_collection_name: Callable[[str], str],
) -> dict[str, Any]:
    collection = chroma_client().get_collection(name=active_collection_name(project_id))
    return retrieve_semantic_from_collection(
        query,
        collection,
        n_results=n_results,
        embedding_client=openai_client(),
    )
