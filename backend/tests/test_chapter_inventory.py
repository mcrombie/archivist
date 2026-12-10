"""Plain language:
    Check chapter lists using invented document records, without a manuscript.

Technical role:
    Exercise title recognition, numeric ordering, source identity, numbering gaps,
    and rejected ambiguous metadata. No file loading, retrieval, or provider calls.
"""

import pytest

from archivist.documents.chapter_inventory import (
    Chapter,
    build_chapter_inventory,
    chapter_number_from_title,
)


@pytest.mark.parametrize(
    ("title", "expected"),
    [
        ("Chapter 3: Crossing the River", 3),
        ("Chapter 20: Crossing the Cosmos", 20),
        ("Chapter  12: A New Route", 12),
        ("Acknowledgments", None),
        ("Table of Contents", None),
        ("Epilogue", None),
        ("Introduction to Chapter 3: Context", None),
        ("Chapter notes: Further reading", None),
        ("Chapter 20 notes", None),
        ("Chapter IV: Another format", None),
    ],
)
def test_chapter_number_from_title(title, expected):
    assert chapter_number_from_title(title) == expected


def test_inventory_orders_chapters_and_keeps_their_document_identity():
    documents = [
        {"filename": "01_Front Matter.md", "chapter_title": "Front Matter"},
        {"filename": "03_Chapter 10.md", "chapter_title": "Chapter 10: A New Route"},
        {"filename": "02_Chapter 2.md", "chapter_title": "Chapter 2: Crossing the River"},
        {"filename": "04_Epilogue.md", "chapter_title": "Epilogue"},
    ]

    inventory = build_chapter_inventory(documents)

    assert inventory == (
        Chapter(2, "Chapter 2: Crossing the River", "02_Chapter 2.md"),
        Chapter(10, "Chapter 10: A New Route", "03_Chapter 10.md"),
    )
    # Gaps do not imply that absent chapters exist, nor do filename prefixes set numbering.
    assert len(inventory) == 2


def test_inventory_rejects_duplicate_chapter_numbers():
    documents = [
        {"filename": "first.md", "chapter_title": "Chapter 2: First Version"},
        {"filename": "second.md", "chapter_title": "Chapter 2: Another Version"},
    ]

    with pytest.raises(ValueError, match="Duplicate chapter number 2"):
        build_chapter_inventory(documents)


@pytest.mark.parametrize("field", ["chapter_title", "filename"])
@pytest.mark.parametrize("value", [None, "", "  ", 3])
def test_inventory_rejects_invalid_metadata_instead_of_silently_undercounting(field, value):
    document = {"filename": "chapter.md", "chapter_title": "Chapter 1: Beginning"}
    if value is None:
        document.pop(field)
    else:
        document[field] = value

    with pytest.raises(ValueError, match=field):
        build_chapter_inventory([document])


@pytest.mark.parametrize("documents", [[], [{"filename": "intro.md", "chapter_title": "Introduction"}]])
def test_inventory_can_have_no_recognized_chapters(documents):
    assert build_chapter_inventory(documents) == ()
