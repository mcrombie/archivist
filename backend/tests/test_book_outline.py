"""Verify contents outlines without private manuscript text or provider calls.

Plain language:
    Use an invented book to catch missing chapters, changed titles, broken source
    identities, and incorrectly reconstructed overlapping text pieces.
Technical role:
    Exercise the pure outline verifier with hash-bound synthetic manifest records.
"""

import hashlib
from copy import deepcopy

import pytest

from archivist.documents.book_outline import verify_book_outline


def synthetic_book():
    titles = [
        "Introduction",
        "Chapter 1: Beginnings",
        "Chapter 2: Changes",
        "Chapter 3: Horizons",
        "Epilogue",
        "Appendix A: Records",
    ]
    text = "\n\n".join(f"{title}\t{i + 1}" for i, title in enumerate(titles))
    chunk = {
        "chunk_id": "contents_001",
        "document": "private-contents.md",
        "text": text,
        "paragraph_start": 1,
        "paragraph_end": len(titles),
    }
    manifest = {
        "source": {"sha256": "b" * 64},
        "documents": [
            {
                "filename": "private-contents.md",
                "chapter_title": "Table of Contents",
                "sha256": "c" * 64,
                "paragraph_count": len(titles),
            },
            *[
                {"filename": f"private-section-{i}.md", "chapter_title": title}
                for i, title in enumerate(titles)
            ],
        ],
        "chunks": [
            {k: v for k, v in chunk.items() if k != "text"}
            | {
                "text_sha256": hashlib.sha256(text.encode()).hexdigest(),
            }
        ],
    }
    return manifest, [chunk]


def check(manifest, chunks, **kwargs):
    return verify_book_outline(
        manifest, chunks, manifest_sha256="a" * 64, integrity_passed=kwargs.get("passed", True)
    )


def test_contents_has_order_types_count_and_no_private_paths_in_model_payload():
    manifest, chunks = synthetic_book()
    result = check(manifest, chunks)
    assert result.error_code is None
    assert result.outline.chapter_count == 3
    assert [s.kind for s in result.outline.sections] == [
        "introduction",
        "chapter",
        "chapter",
        "chapter",
        "epilogue",
        "appendix",
    ]
    assert "private-" not in str(result.outline.to_payload())


@pytest.mark.parametrize(
    "damage,reason",
    [
        ("text", "contents_hash_mismatch"),
        ("missing_chunk", "contents_chunks_missing_or_duplicate"),
        ("duplicate_chunk", "contents_chunks_missing_or_duplicate"),
        ("missing_document", "contents_title_missing_or_conflicting"),
        ("changed_title", "contents_title_missing_or_conflicting"),
        ("extra_chapter", "chapter_missing_from_contents"),
        ("paragraph_count", "contents_paragraphs_missing"),
    ],
)
def test_inconsistent_source_returns_no_outline(damage, reason):
    manifest, chunks = synthetic_book()
    if damage == "text":
        chunks[0]["text"] += " changed"
    elif damage == "missing_chunk":
        chunks.clear()
    elif damage == "duplicate_chunk":
        chunks.append(deepcopy(chunks[0]))
    elif damage == "missing_document":
        manifest["documents"].pop(3)
    elif damage == "changed_title":
        manifest["documents"][3]["chapter_title"] = "Chapter 2: A different title"
    elif damage == "extra_chapter":
        manifest["documents"].append({"filename": "extra.md", "chapter_title": "Chapter 4: Extra"})
    elif damage == "paragraph_count":
        manifest["documents"][0]["paragraph_count"] += 1
    result = check(manifest, chunks)
    assert result.outline is None
    assert result.error_code == reason


def test_failed_corpus_identity_cannot_produce_outline():
    manifest, chunks = synthetic_book()
    assert check(manifest, chunks, passed=False).error_code == "corpus_integrity_failed"


def replace_contents(manifest, chunks, text):
    chunks[0]["text"] = text
    manifest["chunks"][0]["text_sha256"] = hashlib.sha256(text.encode()).hexdigest()


@pytest.mark.parametrize(
    "damage,reason",
    [
        ("order", "chapter_sequence_conflict"),
        ("duplicate", "duplicate_contents_entry"),
        ("missing_chapter", "chapter_missing_from_contents"),
        ("oversized", "contents_size_limit"),
    ],
)
def test_hash_valid_contents_still_requires_consistent_chapter_coverage(damage, reason):
    manifest, chunks = synthetic_book()
    lines = chunks[0]["text"].split("\n\n")
    if damage == "order":
        lines[1], lines[2] = lines[2], lines[1]
    elif damage == "duplicate":
        lines[2] = lines[1]
    elif damage == "missing_chapter":
        lines.pop(2)
        manifest["documents"][0]["paragraph_count"] -= 1
        chunks[0]["paragraph_end"] -= 1
        manifest["chunks"][0]["paragraph_end"] -= 1
    else:
        manifest["documents"][0]["paragraph_count"] = 129
    replace_contents(manifest, chunks, "\n\n".join(lines))
    assert check(manifest, chunks).error_code == reason


def test_comparison_case_tolerance_does_not_erase_chapter_identity():
    manifest, chunks = synthetic_book()
    replace_contents(manifest, chunks, chunks[0]["text"].replace("Chapter", "CHAPTER"))
    assert check(manifest, chunks).outline.chapter_count == 3


@pytest.mark.parametrize("conflicting", [False, True])
def test_overlapping_contents_chunks_must_agree(conflicting):
    manifest, chunks = synthetic_book()
    overlap = deepcopy(chunks[0])
    overlap["chunk_id"] = "contents_overlap"
    overlap["paragraph_start"] = 4
    overlap["text"] = "\n\n".join(overlap["text"].split("\n\n")[3:])
    if conflicting:
        overlap["text"] += " changed"
    chunks.append(overlap)
    manifest["chunks"].append(
        {k: v for k, v in overlap.items() if k != "text"}
        | {
            "text_sha256": hashlib.sha256(overlap["text"].encode()).hexdigest(),
        }
    )
    result = check(manifest, chunks)
    if conflicting:
        assert result.error_code == "contents_overlap_conflict"
    else:
        assert result.outline.chapter_count == 3


def test_legacy_punctuation_encoding_is_compared_without_changing_stored_records():
    manifest, chunks = synthetic_book()
    title = "Chapter 1: Beginnings (1000\u20131100)"
    manifest["documents"][2]["chapter_title"] = title.encode().decode("cp1252")
    chunks[0]["text"] = chunks[0]["text"].replace("Chapter 1: Beginnings", title)
    manifest["chunks"][0]["text_sha256"] = hashlib.sha256(chunks[0]["text"].encode()).hexdigest()
    result = check(manifest, chunks)
    assert result.outline.sections[1].title == title
    assert manifest["documents"][2]["chapter_title"] != title
