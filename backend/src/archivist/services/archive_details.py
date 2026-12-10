"""Read, update, and list the records describing archives.

Plain language:
    A manifest describes an archive's name, settings, sources, and passage counts.
    Load saved records for local archives, or assemble the built-in manuscript's
    description from its existing files and search-index count.

Technical role:
    Keep manifest selection, atomic publication, active custom-index lookup, summary
    fields, and listing rules together. Receive paths and service callbacks explicitly; use the
    shared JSON and filtering helpers. No startup settings or clients are created
    here, and supplied database callbacks run only when an operation needs them.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

from archivist.data_access.archive_files import read_json, write_json_atomic
from archivist.data_access.archive_names import collection_name
from archivist.retrieval.filters import should_skip_document


def load_manifest(
    project_id: str,
    *,
    manifest_path: Callable[[str], Path],
    current_project_manifest: Callable[[], dict[str, Any]],
) -> dict[str, Any]:
    if project_id == "current":
        return current_project_manifest()
    manifest = read_json(manifest_path(project_id), None)
    if not manifest:
        raise FileNotFoundError(f"Project not found: {project_id}")
    return manifest


def save_manifest(
    manifest: dict[str, Any],
    *,
    manifest_path: Callable[[str], Path],
    utc_now: Callable[[], str],
) -> dict[str, Any]:
    manifest["updated_at"] = utc_now()
    write_json_atomic(manifest_path(manifest["id"]), manifest)
    return manifest


def active_collection_name(project_id: str, *, manifest_path: Callable[[str], Path]) -> str:
    """Use a successfully published custom index, or the original name for older archives."""
    if project_id == "current":
        return collection_name(project_id)
    manifest = read_json(manifest_path(project_id), {})
    return manifest.get("search_collection") or collection_name(project_id)


def current_project_manifest(
    *,
    chunks_file: Path,
    manuscript_dir: Path,
    is_index_document_name: Callable[[str], bool],
    chroma_collection_count: Callable[[str], int],
) -> dict[str, Any]:
    chunks = read_json(chunks_file, [])
    filtered_chunks = [
        chunk for chunk in chunks if not should_skip_document(chunk.get("document", ""))
    ]
    index_chunks = [chunk for chunk in chunks if is_index_document_name(chunk.get("document", ""))]
    return {
        "id": "current",
        "name": "Cradle of the Empire",
        "created_at": "",
        "updated_at": "",
        "settings": {
            "ignore_existing_index": True,
            "consult_existing_index": False,
        },
        "source_files": [path.name for path in sorted(manuscript_dir.glob("*.md"))],
        "ignored_documents": sorted(
            {
                chunk.get("document", "")
                for chunk in chunks
                if should_skip_document(chunk.get("document", ""))
            }
        ),
        "existing_index_documents": sorted({chunk.get("document", "") for chunk in index_chunks}),
        "stats": {
            "source_files": len(list(manuscript_dir.glob("*.md"))),
            "chunks": len(chunks),
            "searchable_chunks": len(filtered_chunks),
            "existing_index_chunks": len(index_chunks),
        },
        "embedded": chroma_collection_count("current") > 0,
        "embedded_chunks": chroma_collection_count("current"),
        "is_builtin": True,
    }


def list_projects(
    *,
    projects_dir: Path,
    current_project_manifest: Callable[[], dict[str, Any]],
) -> list[dict[str, Any]]:
    projects_dir.mkdir(parents=True, exist_ok=True)
    projects = [current_project_manifest()]
    for path in sorted(projects_dir.glob("*/manifest.json")):
        try:
            projects.append(json.loads(path.read_text(encoding="utf-8")))
        except json.JSONDecodeError:
            continue
    return projects
