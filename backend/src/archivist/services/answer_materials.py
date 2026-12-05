"""Load the source material and coordinate its identity check before answering.

Plain language:
    Open the archive's search collection, load its prepared passages, and read the
    record describing which material belongs together. Gather file fingerprints
    and ask the shared checker whether the material matches that record.

Technical role:
    Return AnswerMaterials with the collection, passages, trace, manifest,
    integrity result, and check duration. Keep the standalone readiness check's
    missing-manifest exception distinct from the question path's checker result.
    Receive paths and callbacks from the service; identity rules stay in the shared
    preflight checker. This module performs no embedding or answer-generation calls.
"""

from __future__ import annotations

import hashlib
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from time import perf_counter_ns
from typing import Any

from archivist.answering.evidence_policy import CorpusIntegrity
from archivist.data_access.archive_files import read_json
from archivist.data_access.archive_names import collection_name
from archivist.data_access.corpus import runtime_manifest_path


@dataclass(frozen=True)
class AnswerMaterials:
    """Carry loaded material and its check result; the result may report failure."""

    collection: object
    chunks: list[dict[str, Any]]
    corpus_trace: dict[str, object]
    corpus_manifest: Mapping[str, object] | None
    corpus_manifest_sha256: str | None
    integrity: CorpusIntegrity
    preflight_ms: float


def _elapsed_ms(start_ns: int) -> float:
    return round(max(0, perf_counter_ns() - start_ns) / 1_000_000, 3)


# Question trail, step 10 of 34: Open the search collection, load the prepared text pieces,
# and check that the corpus and index match their recorded identity. Return the
# materials and the check's outcome; the question's passage search happens later.
def load_answer_materials(
    project_id: str,
    *,
    data_root: Path,
    current_chunks_file: Path,
    chunks_path: Callable[[str], Path],
    chroma_client: Callable[[], Any],
    load_project_chunks: Callable[[str], list[dict[str, Any]]],
    preflight_answer_corpus: Callable[..., CorpusIntegrity],
) -> AnswerMaterials:
    """Load the question path's material and time only its shared identity check."""

    collection = chroma_client().get_collection(name=collection_name(project_id))
    chunks = load_project_chunks(project_id)
    chunks_file = current_chunks_file if project_id == "current" else chunks_path(project_id)
    corpus_trace: dict[str, object] = {
        "project_id": project_id,
        "collection_name": collection_name(project_id),
    }
    if chunks_file.is_file():
        corpus_trace["chunks_sha256"] = hashlib.sha256(chunks_file.read_bytes()).hexdigest()
    configuration = getattr(collection, "configuration", {})
    if isinstance(configuration, Mapping):
        hnsw = configuration.get("hnsw")
        if isinstance(hnsw, Mapping):
            corpus_trace["hnsw_space"] = str(hnsw.get("space") or "")

    corpus_manifest: Mapping[str, object] | None = None
    corpus_manifest_sha256: str | None = None
    fixture_manifest = runtime_manifest_path(data_root)
    if project_id == "current" and fixture_manifest.is_file():
        corpus_manifest = read_json(fixture_manifest, None)
        corpus_manifest_sha256 = hashlib.sha256(fixture_manifest.read_bytes()).hexdigest()
        corpus_trace["corpus_manifest_sha256"] = corpus_manifest_sha256

    preflight_started_ns = perf_counter_ns()
    integrity = preflight_answer_corpus(
        collection_handle=collection,
        chunks=chunks,
        corpus_manifest=corpus_manifest,
        corpus_manifest_sha256=corpus_manifest_sha256,
        require_store_identity=True,
    )
    preflight_ms = _elapsed_ms(preflight_started_ns)
    # Question trail, step 10 of 34 return: AnswerMaterials is the dataclass defined above in
    # backend/src/archivist/services/answer_materials.py. Package the values for the caller.
    return AnswerMaterials(
        collection=collection,
        chunks=chunks,
        corpus_trace=corpus_trace,
        corpus_manifest=corpus_manifest,
        corpus_manifest_sha256=corpus_manifest_sha256,
        integrity=integrity,
        preflight_ms=preflight_ms,
    )


def current_answer_corpus_integrity(
    *,
    data_root: Path,
    chroma_client: Callable[[], Any],
    load_project_chunks: Callable[[str], list[dict[str, Any]]],
    preflight_answer_corpus: Callable[..., CorpusIntegrity],
) -> CorpusIntegrity:
    """Run the full local, text-free identity preflight used by Answer Mode."""

    collection = chroma_client().get_collection(name=collection_name("current"))
    chunks = load_project_chunks("current")
    fixture_manifest = runtime_manifest_path(data_root)
    if not fixture_manifest.is_file():
        raise FileNotFoundError("The corpus manifest is unavailable.")
    corpus_manifest = read_json(fixture_manifest, None)
    corpus_manifest_sha256 = hashlib.sha256(fixture_manifest.read_bytes()).hexdigest()
    return preflight_answer_corpus(
        collection_handle=collection,
        chunks=chunks,
        corpus_manifest=corpus_manifest,
        corpus_manifest_sha256=corpus_manifest_sha256,
        require_store_identity=True,
    )
