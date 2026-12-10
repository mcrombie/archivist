"""Prepare an archive from supplied documents.

Plain language:
    Save uploaded files, unpack supported documents from ZIPs, and divide their
    text into passages. Recognize book indexes and record the archive's settings
    and source counts so later operations can find its material.

Technical role:
    Coordinate the existing importers, chunk builders, file helpers, and index
    filters. Receive the projects directory, clock, and manifest-saving function
    explicitly. Reject conflicting source names before extraction so uploads cannot
    overwrite documents or produce duplicate passage IDs. Embedding stays separate.
"""

from __future__ import annotations

import re
import shutil
import zipfile
from collections.abc import Callable
from pathlib import Path
from typing import Any

from archivist.data_access.archive_files import (
    chunks_path,
    existing_index_path,
    project_dir,
    source_dir,
    write_json,
)
from archivist.data_access.archive_names import slugify
from archivist.documents.importers import (
    SUPPORTED_DOCUMENT_SUFFIXES,
    build_chunks_for_imported_document,
    import_document,
    split_existing_index_section,
)
from archivist.documents.ingest import clean_title_from_filename, extract_chapter_title
from archivist.retrieval.filters import should_skip_document


SUPPORTED_UPLOAD_SUFFIXES = SUPPORTED_DOCUMENT_SUFFIXES | {".zip"}
INDEX_NAME_PATTERN = re.compile(r"(^|[_\-\s])index($|[_\-\s\.])", re.IGNORECASE)


def is_index_document_name(name: str) -> bool:
    return bool(INDEX_NAME_PATTERN.search(Path(name).name))


def is_index_document(path: Path, text: str) -> bool:
    if is_index_document_name(path.name):
        return True
    title = (
        extract_chapter_title(text, fallback=clean_title_from_filename(path.stem)).strip().lower()
    )
    return title in {"index", "index of names", "general index"}


def copy_upload_to_source(
    project_id: str, filename: str, content: bytes, *, projects_dir: Path
) -> list[str]:
    suffix = Path(filename).suffix.lower()
    if suffix not in SUPPORTED_UPLOAD_SUFFIXES:
        raise ValueError(f"Unsupported file type: {filename}")

    root = source_dir(project_id, projects_dir=projects_dir)
    root.mkdir(parents=True, exist_ok=True)
    stored_files: list[str] = []

    if suffix == ".zip":
        archive_path = root / safe_filename(filename)
        _require_unused_path(archive_path)
        with archive_path.open("xb") as stream:
            stream.write(content)
        extract_root = root / archive_path.stem
        extract_root.mkdir(exist_ok=True)
        with zipfile.ZipFile(archive_path) as archive:
            members = [member for member in archive.infolist() if not member.is_dir()
                       and Path(member.filename).suffix.lower() in SUPPORTED_DOCUMENT_SUFFIXES]
            destinations = [extract_root / safe_filename(Path(member.filename).name)
                            for member in members]
            _require_distinct_documents(root, destinations)
            for member, destination in zip(members, destinations, strict=True):
                with archive.open(member) as src, destination.open("xb") as dst:
                    shutil.copyfileobj(src, dst)
                stored_files.append(str(destination.relative_to(root)))
        return stored_files

    destination = root / safe_filename(filename)
    _require_distinct_documents(root, [destination])
    with destination.open("xb") as stream:
        stream.write(content)
    stored_files.append(destination.name)
    return stored_files


def _require_unused_path(path: Path) -> None:
    # Check case-insensitively on every OS so an archive behaves the same after deployment.
    if any(child.name.casefold() == path.name.casefold() for child in path.parent.iterdir()):
        raise ValueError(f"Duplicate upload name: {path.name}. Rename the source and try again.")


def _require_distinct_documents(root: Path, destinations: list[Path]) -> None:
    # Chunk IDs use the filename stem, so notes.md and notes.txt collide too.
    stems = {path.stem.casefold() for path in root.rglob("*")
             if path.is_file() and path.suffix.lower() in SUPPORTED_DOCUMENT_SUFFIXES}
    for path in destinations:
        _require_unused_path(path)
        if path.stem.casefold() in stems:
            raise ValueError(f"Duplicate document name: {path.name}. Give each source a unique name.")
        stems.add(path.stem.casefold())


def safe_filename(filename: str) -> str:
    name = Path(filename).name.strip()
    cleaned = re.sub(r"[^a-zA-Z0-9._() \-]+", "_", name)
    return cleaned or "upload.md"


def build_project(
    project_name: str,
    uploaded_files: list[tuple[str, bytes]],
    ignore_existing_index: bool,
    consult_existing_index: bool,
    *,
    projects_dir: Path,
    utc_now: Callable[[], str],
    save_manifest: Callable[[dict[str, Any]], dict[str, Any]],
) -> dict[str, Any]:
    project_id = unique_project_id(project_name, projects_dir=projects_dir)
    root = project_dir(project_id, projects_dir=projects_dir)
    root.mkdir(parents=True, exist_ok=False)

    stored_files: list[str] = []
    for filename, content in uploaded_files:
        stored_files.extend(
            copy_upload_to_source(project_id, filename, content, projects_dir=projects_dir)
        )

    chunks: list[dict[str, Any]] = []
    existing_index_chunks: list[dict[str, Any]] = []
    ignored_documents: set[str] = set()
    index_documents: set[str] = set()

    for file_path in sorted(source_dir(project_id, projects_dir=projects_dir).rglob("*")):
        if not file_path.is_file() or file_path.suffix.lower() not in SUPPORTED_DOCUMENT_SUFFIXES:
            continue
        imported_document = import_document(file_path)
        manuscript_document, embedded_index_document = split_existing_index_section(
            imported_document
        )
        index_doc = is_index_document(file_path, imported_document.text)
        skip_doc = should_skip_document(file_path.name)
        embedded_index_chunks: list[dict[str, object]] = []

        if index_doc:
            index_documents.add(file_path.name)
            existing_index_chunks.extend(build_chunks_for_imported_document(imported_document))
            if ignore_existing_index:
                ignored_documents.add(file_path.name)
                continue

        if embedded_index_document:
            index_documents.add(embedded_index_document.document_name)
            embedded_index_chunks = build_chunks_for_imported_document(embedded_index_document)
            existing_index_chunks.extend(embedded_index_chunks)

        if skip_doc:
            ignored_documents.add(file_path.name)
            continue

        if manuscript_document:
            chunks.extend(build_chunks_for_imported_document(manuscript_document))

        if embedded_index_document:
            if ignore_existing_index:
                ignored_documents.add(embedded_index_document.document_name)
            else:
                chunks.extend(embedded_index_chunks)

    for records in (chunks, existing_index_chunks):
        ids = [chunk["chunk_id"] for chunk in records]
        if len(ids) != len(set(ids)):
            raise ValueError("Documents produced duplicate passage identifiers. Rename conflicting sources.")
    write_json(chunks_path(project_id, projects_dir=projects_dir), chunks)
    write_json(existing_index_path(project_id, projects_dir=projects_dir), existing_index_chunks)

    manifest = {
        "id": project_id,
        "name": project_name.strip() or project_id,
        "created_at": utc_now(),
        "updated_at": utc_now(),
        "settings": {
            "ignore_existing_index": bool(ignore_existing_index),
            "consult_existing_index": bool(consult_existing_index),
        },
        "source_files": stored_files,
        "ignored_documents": sorted(ignored_documents),
        "existing_index_documents": sorted(index_documents),
        "stats": {
            "source_files": len(stored_files),
            "chunks": len(chunks) + len(existing_index_chunks),
            "searchable_chunks": len(chunks),
            "existing_index_chunks": len(existing_index_chunks),
        },
        "embedded": False,
        "embedded_chunks": 0,
        "is_builtin": False,
    }
    return save_manifest(manifest)


def unique_project_id(project_name: str, *, projects_dir: Path) -> str:
    base = slugify(project_name) or "project"
    candidate = base
    counter = 2
    while project_dir(candidate, projects_dir=projects_dir).exists():
        candidate = f"{base}-{counter}"
        counter += 1
    return candidate
