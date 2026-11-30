"""Read prepared passages and locate the files describing their source edition.

Plain language:
    Load the manuscript passages prepared for search, find their supporting
    manifest and page-location files, and look up passages by their identifiers.

Technical role:
    Keep existing runtime-file selection, JSON loading, cached chunk lookups,
    and neighboring-chunk ID helpers. Checkout paths come from config.paths;
    moving this module does not move the corpus or change its cache behavior.
"""

import json
import os
import re
from functools import lru_cache
from pathlib import Path

from archivist.config.paths import REPOSITORY_ROOT


BASE_DIR = REPOSITORY_ROOT
CHUNKS_FILE = BASE_DIR / "output" / "chunks.json"


def runtime_manifest_path(data_root: Path | None = None) -> Path:
    """A self-contained new bundle owns its manifest; legacy installations retain theirs."""
    root = data_root or Path(os.getenv("ARCHIVIST_DATA_ROOT", str(BASE_DIR))).expanduser()
    bundled = root / "output" / "corpus_manifest.json"
    # A new bundle missing its manifest must fail closed, not borrow July identity.
    if bundled.exists() or (root / "output" / "edition_locators.json").exists():
        return bundled
    return BASE_DIR / "fixtures" / "corpus_manifest.json"


def runtime_locator_path(data_root: Path) -> Path:
    bundled = data_root / "output" / "edition_locators.json"
    if bundled.exists() or (data_root / "output" / "corpus_manifest.json").exists():
        return bundled
    return BASE_DIR / "fixtures" / "edition_locators" / "typeset_pdf_0706.json"


def load_chunks(path: Path = CHUNKS_FILE) -> list[dict]:
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def build_chunk_lookup(chunks: list[dict]) -> dict[str, dict]:
    return {chunk["chunk_id"]: chunk for chunk in chunks}


@lru_cache(maxsize=1)
def get_all_chunks() -> list[dict]:
    return load_chunks()


@lru_cache(maxsize=1)
def get_chunk_lookup() -> dict[str, dict]:
    return build_chunk_lookup(get_all_chunks())


def get_neighbor_chunk_ids(chunk_id: str) -> list[str]:
    """
    Given a chunk_id like '04_Introduction_002', return neighboring chunk IDs.
    """
    match = re.match(r"^(.*)_(\d{3})$", chunk_id)
    if not match:
        return []

    prefix = match.group(1)
    number = int(match.group(2))

    neighbors = []
    if number > 1:
        neighbors.append(f"{prefix}_{number - 1:03}")
    neighbors.append(f"{prefix}_{number + 1:03}")

    return neighbors
