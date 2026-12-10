"""Identify numbered chapters in an archive's document metadata.

Plain language:
    Build a chapter list from document titles, keeping each chapter's number,
    title, and filename. Report conflicting chapter numbers instead of guessing.

Technical role:
    Parse the explicit "Chapter N:" title convention and return immutable records
    in numeric order. Accept manifest document records without reading files or
    calling providers. This recognizes titles; it does not certify corpus completeness.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass


@dataclass(frozen=True)
class Chapter:
    number: int
    title: str
    filename: str


def chapter_number_from_title(title: str) -> int | None:
    """Recognize a leading, case-sensitive 'Chapter N:' with a decimal number."""
    match = re.match(r"^Chapter\s+(\d+):", title)
    if match:
        return int(match.group(1))
    return None


def build_chapter_inventory(documents: Iterable[Mapping[str, object]]) -> tuple[Chapter, ...]:
    """List recognized chapters from one manuscript's manifest['documents'].

    Titles outside the supported convention are excluded. Missing or invalid
    metadata and repeated chapter numbers raise ValueError. Numbering gaps are
    preserved: len(inventory) counts records, never the highest chapter number.
    """
    chapters: dict[int, Chapter] = {}
    for document in documents:
        title = document.get("chapter_title")
        filename = document.get("filename")
        if not isinstance(title, str) or not title.strip():
            raise ValueError("Each document needs a nonempty chapter_title string")
        if not isinstance(filename, str) or not filename.strip():
            raise ValueError("Each document needs a nonempty filename string")

        number = chapter_number_from_title(title)
        if number is None:
            continue
        if number in chapters:
            raise ValueError(
                f"Duplicate chapter number {number}: "
                f"{chapters[number].filename!r} and {filename!r}"
            )
        chapters[number] = Chapter(number=number, title=title, filename=filename)

    return tuple(chapters[number] for number in sorted(chapters))
