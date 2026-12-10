"""Verify the book's contents against the documents in its loaded archive.

Plain language:
    Recover the contents from stored text pieces, check that its entries match
    imported documents, and keep the book's order without guessing missing sections.
Technical role:
    Build immutable outline records from manifest-bound TOC chunks. Validate chunk
    hashes, paragraph coverage, title agreement, and chapter coverage without I/O.
    Page labels in the contents are not treated as verified edition locators.
"""

from __future__ import annotations

import hashlib
import re
import unicodedata
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from archivist.documents.chapter_inventory import build_chapter_inventory, chapter_number_from_title

BOOK_OUTLINE_SCHEMA = "archivist.book_outline/1"
MAX_OUTLINE_SECTIONS = 128
MAX_OUTLINE_CHARACTERS = 30_000
_HASH = re.compile(r"[a-f0-9]{64}")


@dataclass(frozen=True)
class OutlineSection:
    title: str
    kind: str
    chapter_number: int | None
    document: str

    def to_payload(self) -> dict[str, object]:
        # Document paths are internal identities, not model or browser content.
        return {"title": self.title, "kind": self.kind, "chapter_number": self.chapter_number}


@dataclass(frozen=True)
class BookOutline:
    sections: tuple[OutlineSection, ...]
    corpus_manifest_sha256: str
    source_sha256: str
    toc_document_sha256: str

    @property
    def chapter_count(self) -> int:
        return sum(section.chapter_number is not None for section in self.sections)

    @property
    def support_id(self) -> str:
        return "outline:" + self.corpus_manifest_sha256[:24]

    def to_payload(self) -> dict[str, object]:
        return {
            "schema": BOOK_OUTLINE_SCHEMA,
            "chapter_count": self.chapter_count,
            "sections": [section.to_payload() for section in self.sections],
            "scope": "Section titles, order, and chapter count; not historical evidence or page counts.",
        }


@dataclass(frozen=True)
class BookOutlineCheck:
    outline: BookOutline | None
    error_code: str | None = None


class _InvalidOutline(ValueError):
    pass


def _require(condition: bool, code: str) -> None:
    if not condition:
        raise _InvalidOutline(code)


def _title_key(value: str) -> str:
    # Some legacy headings contain UTF-8 punctuation decoded as Windows-1252.
    # Repair only a reversible encoding error for comparison; retain the TOC title.
    if "\u00e2" in value or "\u00c3" in value:
        try:
            value = value.encode("cp1252").decode("utf-8")
        except (UnicodeError, LookupError):
            pass
    value = unicodedata.normalize("NFKC", value).translate(
        str.maketrans(
            {
                "\u2013": "-",
                "\u2014": "-",
                "\u2011": "-",
                "\u2019": "'",
            }
        )
    )
    value = " ".join(value.casefold().split())
    return re.sub(r"\s*([:()\-])\s*", r"\1", value)


def _kind(title: str, number: int | None) -> str:
    if number is not None:
        return "chapter"
    for kind in ("appendix", "introduction", "prologue", "epilogue", "afterword", "index"):
        if re.match(rf"^{kind}\b", title, re.IGNORECASE):
            return kind
    return "other_section"


def verify_book_outline(
    manifest: Mapping[str, object] | None,
    chunks: Sequence[Mapping[str, object]],
    *,
    manifest_sha256: str | None,
    integrity_passed: bool,
) -> BookOutlineCheck:
    """Return a verified outline or a text-free reason; never synthesize a replacement."""
    try:
        _require(integrity_passed, "corpus_integrity_failed")
        _require(isinstance(manifest, Mapping), "manifest_missing")
        _require(
            isinstance(manifest_sha256, str) and bool(_HASH.fullmatch(manifest_sha256)),
            "manifest_identity_missing",
        )
        documents = manifest.get("documents")
        records = manifest.get("chunks")
        source = manifest.get("source")
        _require(isinstance(documents, list) and bool(documents), "documents_missing")
        _require(all(isinstance(d, Mapping) for d in documents), "invalid_documents")
        inventory = build_chapter_inventory(documents)
        _require(bool(inventory) and all(c.number > 0 for c in inventory), "invalid_chapters")
        names = [d["filename"] for d in documents]
        _require(len(set(names)) == len(names), "duplicate_document")
        toc_documents = [
            d
            for d in documents
            if _title_key(d["chapter_title"])
            in {
                "contents",
                "table of contents",
            }
        ]
        _require(len(toc_documents) == 1, "contents_document_missing_or_ambiguous")
        toc = toc_documents[0]
        _require(
            isinstance(source, Mapping) and bool(_HASH.fullmatch(str(source.get("sha256", "")))),
            "source_identity_missing",
        )
        _require(bool(_HASH.fullmatch(str(toc.get("sha256", "")))), "contents_identity_missing")
        _require(
            isinstance(records, list) and all(isinstance(r, Mapping) for r in records),
            "chunk_records_missing",
        )
        expected = [r for r in records if r.get("document") == toc["filename"]]
        actual = [
            c for c in chunks if isinstance(c, Mapping) and c.get("document") == toc["filename"]
        ]
        expected_ids = [r.get("chunk_id") for r in expected]
        _require(
            bool(expected)
            and all(isinstance(i, str) and i for i in expected_ids)
            and len(set(expected_ids)) == len(expected_ids),
            "invalid_contents_chunks",
        )
        _require(
            len(actual) == len(expected)
            and {c.get("chunk_id") for c in actual} == set(expected_ids),
            "contents_chunks_missing_or_duplicate",
        )
        by_id = {c["chunk_id"]: c for c in actual}
        paragraphs: dict[int, str] = {}
        for record in expected:
            chunk = by_id[record["chunk_id"]]
            text = chunk.get("text")
            _require(isinstance(text, str) and bool(text.strip()), "invalid_contents_text")
            _require(
                hashlib.sha256(text.encode("utf-8")).hexdigest() == record.get("text_sha256"),
                "contents_hash_mismatch",
            )
            start, end = record.get("paragraph_start"), record.get("paragraph_end")
            _require(
                type(start) is int and type(end) is int and 1 <= start <= end,
                "invalid_contents_range",
            )
            _require(
                chunk.get("paragraph_start") == start and chunk.get("paragraph_end") == end,
                "contents_range_mismatch",
            )
            parts = re.split(r"\n\s*\n", text.strip())
            _require(len(parts) == end - start + 1, "unsupported_contents_layout")
            for index, paragraph in enumerate(parts, start):
                _require(
                    index not in paragraphs or paragraphs[index] == paragraph,
                    "contents_overlap_conflict",
                )
                paragraphs[index] = paragraph
        count = toc.get("paragraph_count")
        _require(type(count) is int and 0 < count <= MAX_OUTLINE_SECTIONS, "contents_size_limit")
        _require(set(paragraphs) == set(range(1, count + 1)), "contents_paragraphs_missing")
        _require(
            sum(len(p) for p in paragraphs.values()) <= MAX_OUTLINE_CHARACTERS,
            "contents_size_limit",
        )
        sections = []
        seen_documents: set[str] = set()
        for index in range(1, count + 1):
            entry = paragraphs[index].strip()
            # Accept explicit tab or dot-leader page separators. Do not guess that
            # an arbitrary trailing number is pagination rather than part of a title.
            title = re.sub(
                r"(?:\t+|\.{2,})\s*(?:\d+|[ivxlcdm]+)\s*$", "", entry, flags=re.I
            ).strip()
            _require(
                bool(title) and "\n" not in title and len(title) <= 500,
                "unsupported_contents_layout",
            )
            matches = [d for d in documents if _title_key(d["chapter_title"]) == _title_key(title)]
            _require(len(matches) == 1, "contents_title_missing_or_conflicting")
            document = matches[0]["filename"]
            _require(
                document != toc["filename"] and document not in seen_documents,
                "duplicate_contents_entry",
            )
            seen_documents.add(document)
            # Comparison tolerates typography/case; chapter identity still comes
            # from the validated document convention, not a looser TOC spelling.
            number = chapter_number_from_title(matches[0]["chapter_title"])
            sections.append(OutlineSection(title, _kind(title, number), number, document))
        _require({c.filename for c in inventory} <= seen_documents, "chapter_missing_from_contents")
        numbers = [s.chapter_number for s in sections if s.chapter_number is not None]
        _require(numbers == list(range(1, len(numbers) + 1)), "chapter_sequence_conflict")
        return BookOutlineCheck(
            BookOutline(
                tuple(sections),
                manifest_sha256,
                source["sha256"],
                toc["sha256"],
            )
        )
    except _InvalidOutline as exc:
        return BookOutlineCheck(None, str(exc))
    except (KeyError, TypeError, ValueError):
        return BookOutlineCheck(None, "invalid_outline_metadata")
