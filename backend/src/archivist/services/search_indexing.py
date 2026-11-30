"""Prepare an archive's passages for similarity search.

Plain language:
    Turn prepared passages into numerical representations called embeddings,
    store them in the archive's search collection, and record that indexing
    finished. This search index is separate from a book's index of names/topics.

Technical role:
    Own tracked embedding requests, their error messages, filtering, 50-passage
    batches, collection replacement, and completion metadata. The service supplies
    the model, client factories, and file/embedding callbacks. Preserve existing
    partial-write behavior; importing this module does not open clients or indexes.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from openai import OpenAI, OpenAIError

from archivist.answering.provider_errors import (
    PROVIDER_CREDITS_EXHAUSTED_MESSAGE,
    is_insufficient_quota_error,
)
from archivist.data_access.archive_names import collection_name
from archivist.retrieval.filters import should_skip_document


def friendly_openai_error(exc: OpenAIError) -> str:
    error_name = exc.__class__.__name__
    if error_name in {"APIConnectionError", "APITimeoutError"}:
        return (
            "Could not reach OpenAI while building embeddings. "
            "Check your internet connection, VPN/firewall, and API access, then retry the search index build."
        )
    if error_name == "AuthenticationError":
        return "OpenAI authentication failed. Check OPENAI_API_KEY in the Archivist .env file."
    if error_name == "RateLimitError":
        if is_insufficient_quota_error(exc):
            return PROVIDER_CREDITS_EXHAUSTED_MESSAGE
        return "OpenAI rate limit or quota was reached. Wait a bit or check project billing, then retry."
    return f"OpenAI request failed: {exc}"


def embed_texts(
    client: OpenAI,
    texts: list[str],
    *,
    embedding_model: str,
    create_embeddings: Callable[..., Any],
    describe_error: Callable[[OpenAIError], str],
) -> list[list[float]]:
    try:
        response = create_embeddings(
            client,
            operation="corpus_embedding",
            model=embedding_model,
            input=texts,
        )
        return [item.embedding for item in response.data]
    except OpenAIError as exc:
        raise RuntimeError(describe_error(exc)) from exc


def embed_project(
    project_id: str,
    *,
    load_manifest: Callable[[str], dict[str, Any]],
    load_project_chunks: Callable[[str], list[dict[str, Any]]],
    openai_client: Callable[[], OpenAI],
    chroma_client: Callable[[], Any],
    embed_texts: Callable[[OpenAI, list[str]], list[list[float]]],
    save_manifest: Callable[[dict[str, Any]], dict[str, Any]],
) -> dict[str, Any]:
    manifest = load_manifest(project_id)
    chunks = [
        chunk
        for chunk in load_project_chunks(project_id)
        if not should_skip_document(chunk.get("document", ""))
    ]
    if not chunks:
        raise RuntimeError("This project has no searchable chunks.")

    client = openai_client()
    store = chroma_client()
    name = collection_name(project_id)
    if project_id != "current":
        try:
            store.delete_collection(name=name)
        except Exception:
            pass
    collection = store.get_or_create_collection(name=name)

    batch_size = 50
    for start in range(0, len(chunks), batch_size):
        batch = chunks[start : start + batch_size]
        texts = [chunk["text"] for chunk in batch]
        ids = [chunk["chunk_id"] for chunk in batch]
        embeddings = embed_texts(client, texts)
        collection.upsert(ids=ids, embeddings=embeddings, metadatas=batch)

    manifest["embedded"] = True
    manifest["embedded_chunks"] = len(chunks)
    return save_manifest(manifest)
