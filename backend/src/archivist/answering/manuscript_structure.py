"""Answer a narrow chapter-count question from the verified contents outline.

Plain language:
    Count the chapters listed in the contents after checking them against imported
    documents. Explain when those records cannot establish a reliable count.
Technical role:
    Share an exact intent classifier between API spend gates and service dispatch.
    Render a typed, provider-free outcome from BookOutlineCheck after corpus preflight.
    The documents layer owns verification; this module owns the reader's answer.
"""

from __future__ import annotations

from dataclasses import dataclass

from archivist.documents.book_outline import BookOutlineCheck


MANUSCRIPT_STRUCTURE_POLICY_VERSION = "manuscript-structure-v2"
MANUSCRIPT_STRUCTURE_STATUSES = frozenset(
    {
        "manuscript_structure",
        "manuscript_structure_unavailable",
    }
)

# Closed phrases keep topic questions and compound requests on their ordinary path.
_BARE_COUNT_QUESTIONS = frozenset(
    {
        "how many chapters are there",
        "how many chapters",
        "what is the chapter count",
    }
)
_EXPLICIT_COUNT_QUESTIONS = frozenset(
    phrase
    for subject in ("the manuscript", "this manuscript", "the book", "this book")
    for phrase in (
        f"how many chapters are in {subject}",
        f"how many chapters are there in {subject}",
        f"how many chapters does {subject} have",
        f"how many chapters does {subject} contain",
        f"what is the chapter count of {subject}",
    )
)


def is_chapter_count_question(question: str, *, has_history: bool = False) -> bool:
    """Match whole questions; do not reinterpret an ambiguous conversational follow-up."""
    if "\n" in question or "\r" in question:
        return False
    normalized = " ".join(question.strip().casefold().split()).rstrip("?.!").rstrip()
    return normalized in _EXPLICIT_COUNT_QUESTIONS or (
        not has_history and normalized in _BARE_COUNT_QUESTIONS
    )


@dataclass(frozen=True)
class ChapterCountAnswer:
    answer: str
    status: str
    chapter_count: int | None = None
    reason: str | None = None


# Question trail branch after step 10: the coordinator in services/web_project.py
# supplies checked materials. Return a local outcome for its step 28 result envelope.
def answer_chapter_count(
    outline_check: BookOutlineCheck,
    *,
    integrity_passed: bool,
) -> ChapterCountAnswer:
    """Return safe copy even for bad metadata; never fall through to a model."""
    if not integrity_passed:
        return ChapterCountAnswer(
            "I cannot verify the chapter count because the archive's integrity check failed.",
            "corpus_integrity_failed",
            reason="corpus_integrity_failed",
        )

    if outline_check.outline is None:
        return _unavailable(outline_check.error_code or "outline_unavailable")
    count = outline_check.outline.chapter_count
    noun = "chapter" if count == 1 else "chapters"
    return ChapterCountAnswer(
        f"The verified contents outline lists {count} numbered {noun}. "
        "The contents entries have been checked against the imported documents; "
        "unnumbered sections are excluded from this count. [Source 1]",
        "manuscript_structure",
        chapter_count=count,
    )


def _unavailable(reason: str) -> ChapterCountAnswer:
    return ChapterCountAnswer(
        "I cannot establish a reliable chapter count because the contents and imported "
        "document records could not be verified together.",
        "manuscript_structure_unavailable",
        reason=reason,
    )
