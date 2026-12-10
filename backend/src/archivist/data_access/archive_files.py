"""Find an archive's files and read or save their JSON data.

Plain language:
    Locate the files holding an archive's settings, prepared passages, and source
    documents, and read or save JSON data. Naming rules live in archive_names.

Technical role:
    Construct paths from the explicitly supplied projects directory and perform
    UTF-8 JSON I/O, including atomic replacement for manifests selecting active indexes.
    Preserve the existing project_id parameters and filenames.
    Missing files return the supplied default; malformed JSON and I/O errors
    propagate. This module does not load environment settings or open Chroma.
"""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from typing import Any

from archivist.data_access.archive_names import slugify


def read_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def write_json_atomic(path: Path, data: Any) -> None:
    """Publish a complete JSON file; a failed write leaves the previous file intact."""
    text = json.dumps(data, indent=2, ensure_ascii=False)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=path.parent, prefix=f".{path.name}.",
            suffix=".tmp", delete=False,
        ) as stream:
            temporary = Path(stream.name)
            stream.write(text)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def project_dir(project_id: str, *, projects_dir: Path) -> Path:
    return projects_dir / slugify(project_id)


def manifest_path(project_id: str, *, projects_dir: Path) -> Path:
    return project_dir(project_id, projects_dir=projects_dir) / "manifest.json"


def chunks_path(project_id: str, *, projects_dir: Path) -> Path:
    return project_dir(project_id, projects_dir=projects_dir) / "chunks.json"


def existing_index_path(project_id: str, *, projects_dir: Path) -> Path:
    return project_dir(project_id, projects_dir=projects_dir) / "existing_index_chunks.json"


def source_dir(project_id: str, *, projects_dir: Path) -> Path:
    return project_dir(project_id, projects_dir=projects_dir) / "source"
