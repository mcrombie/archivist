"""Prepare full source passages for the local development interface.

Plain language:
    Give a local reader the selected passage text, readable chapter/paragraph
    references, and neighboring excerpts grouped for display. Public source
    references use the separate public_sources module and its excerpt limits.

Technical role:
    Build the existing sources/display_groups payload after retrieval, preserving
    source numbering, labels, ordering, and overlap handling. These helpers do not
    retrieve passages or modify stored chunks. The router owns exposure selection;
    this module applies no public excerpt limits and imports no application setup.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any


def citation_label(chunk: dict[str, Any]) -> str:
    chapter = str(chunk.get("chapter_title") or "").strip()
    if not chapter or chapter == "N/A" or re.fullmatch(r"page\s+\d+", chapter, flags=re.IGNORECASE):
        chapter = Path(str(chunk.get("document") or "Manuscript")).stem
    if len(chapter) > 90:
        chapter = chapter[:87].rstrip() + "..."
    start = chunk.get("paragraph_start", "?")
    end = chunk.get("paragraph_end", "?")
    paragraph_label = f"¶{start}" if start == end else f"¶{start}–{end}"
    return f"{chapter}, {paragraph_label}"


def merge_adjacent_chunks(chunks: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Merge selected neighboring chunks after retrieval without changing stored RAG chunks."""
    if not chunks:
        return []

    ranked = list(enumerate(chunks))
    ranked.sort(
        key=lambda item: (
            str(item[1].get("document", "")),
            int(item[1].get("paragraph_start") or 0),
            item[0],
        )
    )
    merged: list[dict[str, Any]] = []

    for _, chunk in ranked:
        current = dict(chunk)
        current["chunk_ids"] = list(chunk.get("chunk_ids") or [str(chunk.get("chunk_id", "N/A"))])
        if not merged:
            merged.append(current)
            continue

        previous = merged[-1]
        same_document = previous.get("document") == current.get("document")
        same_chapter = previous.get("chapter_title") == current.get("chapter_title")
        previous_end = int(previous.get("paragraph_end") or 0)
        current_start = int(current.get("paragraph_start") or 0)
        neighboring = current_start <= previous_end + 1

        if not same_document or not same_chapter or not neighboring:
            merged.append(current)
            continue

        overlap = max(0, previous_end - current_start + 1)
        current_paragraphs = str(current.get("text", "")).split("\n\n")
        new_text = "\n\n".join(current_paragraphs[overlap:]).strip()
        if new_text:
            previous["text"] = f"{str(previous.get('text', '')).rstrip()}\n\n{new_text}"
        previous["paragraph_end"] = max(
            previous_end, int(current.get("paragraph_end") or previous_end)
        )
        previous["chunk_ids"] = [*previous["chunk_ids"], *current["chunk_ids"]]
        if "source_numbers" in current:
            previous["source_numbers"] = [
                *previous.get("source_numbers", []),
                *current["source_numbers"],
            ]
    return merged


# Question trail, step 29 of 34 entry (development): attach full passages and display groups.
# Public requests instead call public_source_payload in api/public_sources.py.
def source_payload(chunks: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    sources = []
    for i, chunk in enumerate(chunks, start=1):
        sources.append(
            {
                "source_number": i,
                "citation_label": citation_label(chunk),
                "document": chunk.get("document", "N/A"),
                "chapter_title": chunk.get("chapter_title", "N/A"),
                "chunk_id": chunk.get("chunk_id", "N/A"),
                "chunk_ids": [chunk.get("chunk_id", "N/A")],
                "paragraph_start": chunk.get("paragraph_start"),
                "paragraph_end": chunk.get("paragraph_end"),
                "text": chunk.get("text", ""),
            }
        )

    numbered_chunks = [{**chunk, "source_numbers": [i]} for i, chunk in enumerate(chunks, start=1)]
    display_groups = []
    for group in merge_adjacent_chunks(numbered_chunks):
        numbers = group["source_numbers"]
        display_groups.append(
            {
                "source_numbers": numbers,
                "text": group.get("text", ""),
                "citation_labels": [sources[number - 1]["citation_label"] for number in numbers],
            }
        )
    return {"sources": sources, "display_groups": display_groups}
