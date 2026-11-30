"""Help prepare the names-and-topics index at the back of a book.

Plain language:
    Suggest terms from prepared passages, find mentions in an existing book index,
    and ask a model to draft an entry using relevant passages. These tools support
    the earlier development interface; they do not build the chatbot's search index.

Technical role:
    Coordinate term counting, existing-index lookup, and tracked entry generation.
    Reuse shared document filters, matching, context selection, prompts, and model
    settings. The service supplies loaders, search callbacks, and provider access;
    this module does not load startup configuration or open clients on import.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Callable
from typing import Any

from archivist.config.model_config import GENERATOR_SETTINGS
from archivist.modes.prompts import build_index_prompt_web
from archivist.retrieval.filters import should_skip_document
from archivist.retrieval.retrieval import finalize_index_context, find_exact_match_chunks


def search_existing_index(
    project_id: str,
    term: str,
    limit: int = 8,
    *,
    load_existing_index_chunks: Callable[[str], list[dict[str, Any]]],
) -> list[dict[str, Any]]:
    index_chunks = load_existing_index_chunks(project_id)
    matches = find_exact_match_chunks(term, index_chunks, empty_term_matches=False)
    return matches[:limit]


def generate_index_entry(
    project_id: str,
    term: str,
    consult_existing_index: bool,
    *,
    retrieve_project_semantic: Callable[..., dict[str, Any]],
    load_project_chunks: Callable[[str], list[dict[str, Any]]],
    search_existing_index: Callable[..., list[dict[str, Any]]],
    openai_client: Callable[[], Any],
    tracked_responses_create: Callable[..., Any],
) -> tuple[str, list[dict[str, Any]], list[dict[str, Any]]]:
    semantic_results = retrieve_project_semantic(project_id, term, n_results=5)
    chunks = load_project_chunks(project_id)
    final_chunks = finalize_index_context(
        term,
        semantic_results,
        chunks=chunks,
        empty_term_matches=False,
    )
    existing_index_chunks = (
        search_existing_index(project_id, term) if consult_existing_index else []
    )
    prompt = build_index_prompt_web(term, final_chunks, existing_index_chunks)
    response = tracked_responses_create(
        openai_client(),
        operation="index_generation",
        input=prompt,
        **GENERATOR_SETTINGS.responses_create_kwargs(),
    )
    return response.output_text, final_chunks, existing_index_chunks


def candidate_terms(
    project_id: str,
    limit: int = 50,
    *,
    load_project_chunks: Callable[[str], list[dict[str, Any]]],
) -> list[dict[str, Any]]:
    chunks = load_project_chunks(project_id)
    counter: Counter[str] = Counter()
    stop = {
        "The",
        "A",
        "An",
        "And",
        "But",
        "For",
        "This",
        "That",
        "These",
        "Those",
        "In",
        "On",
        "At",
        "By",
        "From",
        "As",
        "It",
        "Its",
        "They",
        "Their",
        "Chapter",
        "Appendix",
        "Introduction",
    }
    phrase_pattern = re.compile(
        r"\b([A-Z][A-Za-z]+(?:\s+(?:of|the|and|de|du|[A-Z][A-Za-z]+)){0,4})\b"
    )
    for chunk in chunks:
        if should_skip_document(chunk.get("document", "")):
            continue
        for match in phrase_pattern.finditer(chunk.get("text", "")):
            phrase = re.sub(r"\s+", " ", match.group(1)).strip()
            first = phrase.split()[0]
            if first in stop or len(phrase) < 4:
                continue
            counter[phrase] += 1
    return [{"term": term, "count": count} for term, count in counter.most_common(limit)]
