"""Offline, source-bound preparation of the published 2026 interior.

Plain language:
    Prepare the verified published book from its PDF layout while keeping extracted text and
    review material in private staging files.

Technical role:
    Apply the publication-specific line/paragraph adapter, source and review checks, and
    prepared-corpus writer. This layout adapter is not a general PDF importer and does not
    modify active data in place.

Implementation notes:
This is a layout adapter for one verified publication, not a general PDF importer.
All extracted prose, geometric provenance, and review candidates remain private.
The old DOCX preparer and the retrieval/chunking algorithms are unchanged.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from dataclasses import asdict, dataclass, field
from pathlib import Path

from archivist.config.paths import REPOSITORY_ROOT

from archivist.documents.ingest import PARAGRAPHS_PER_CHUNK, PARAGRAPH_OVERLAP, chunk_paragraphs
from archivist.documents.manuscript_docx import build_corpus_manifest


PDF_SHA256 = "72e41e8df4c35455419c16b3433d7f21ebf9420d385e7a322efc2b594430ccf4"
PDF_BYTES = 48_027_813
PDF_PAGES = 630
EXTRACTION_VERSION = "published-pdf-layout-v1"
EDITION_ID = "published_first_edition_2026"
EDITION_NAME = "Published First Edition (2026)"
ROOT = REPOSITORY_ROOT
DEFAULT_REVIEW = ROOT / "fixtures" / "published_pdf_review.json"
_NOTE = re.compile(r"\{\{fn:(\d+)\}\}")
_WORD = re.compile(r"[^\W_]+(?:[-’'][^\W_]+)*", re.UNICODE)


class PdfPreparationError(ValueError):
    """A source or reconstruction cannot satisfy the publication contract."""


def digest(value: bytes | str) -> str:
    return hashlib.sha256(value.encode("utf-8") if isinstance(value, str) else value).hexdigest()


def json_bytes(value: object) -> bytes:
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


@dataclass
class Line:
    page: int
    ordinal: int
    x: float
    y: float
    right: float
    size: float
    text: str
    kind: str

    @property
    def key(self) -> str:
        return f"{self.page}:{self.ordinal}"


@dataclass
class Paragraph:
    kind: str
    lines: list[Line] = field(default_factory=list)
    text: str = ""
    note_ids: list[int] = field(default_factory=list)


def _span_text(spans: list[dict]) -> str:
    parts = []
    previous = None
    for span in sorted(spans, key=lambda item: item["bbox"][0]):
        text = span["text"].replace("\xa0", " ")
        if previous is not None:
            gap = span["bbox"][0] - previous["bbox"][2]
            if (
                parts
                and not parts[-1].endswith(" ")
                and not text.startswith(" ")
                and gap > min(span["size"], previous["size"]) * 0.2
            ):
                parts.append(" ")
        if 6 < span["size"] < 8 and text.strip().isdigit():
            parts.append(f"{{{{fn:{int(text.strip())}}}}}")
            if text.endswith(" "):
                parts.append(" ")
        else:
            parts.append(text)
        previous = span
    return re.sub(r"\s+", " ", "".join(parts)).strip()


def page_lines(page, physical_page: int) -> list[Line]:
    """Merge disjoint text objects geometrically, including detached note numbers."""
    data = page.get_text("dict")
    images = [b["bbox"] for b in data["blocks"] if b["type"] == 1]
    rules = [
        d["rect"].y0
        for d in page.get_drawings()
        if d["rect"].height < 0.1 and 135 < d["rect"].width < 140
    ]
    if len(rules) > 1:
        raise PdfPreparationError(f"Ambiguous footnote rules on physical page {physical_page}")
    rule = rules[0] if rules else 590
    raw = [
        line
        for b in data["blocks"]
        for line in b.get("lines", [])
        if any(s["text"].strip() for s in line["spans"])
    ]
    groups: list[list[dict]] = []
    for line in sorted(raw, key=lambda item: (item["bbox"][1], item["bbox"][0])):
        if groups and abs(line["bbox"][1] - min(s["bbox"][1] for s in groups[-1])) < 2:
            groups[-1].extend(line["spans"])
        else:
            groups.append(list(line["spans"]))
    result = []
    for ordinal, spans in enumerate(groups, 1):
        x = min(s["bbox"][0] for s in spans)
        y = min(s["bbox"][1] for s in spans)
        right = max(s["bbox"][2] for s in spans)
        size = max(s["size"] for s in spans)
        text = _span_text(spans)
        if not text:
            continue
        if size > 18:
            kind = "heading"
        elif y < 33 or y > 590:
            kind = "margin"
            if y > 590 and re.fullmatch(r"[\divxlcdm]+", text) and text != page.get_label():
                raise PdfPreparationError(f"Printed page label mismatch at {physical_page}")
        elif y > rule:
            kind = "footnote"
        elif any(box[3] < y < box[3] + 38 for box in images):
            kind = "caption"
        elif size > 12:
            kind = "epigraph"
        elif size < 11:
            kind = "quotation"
        elif x > (73 if physical_page % 2 else 48.5) + 50:
            kind = "attribution"
        else:
            kind = "body"
        result.append(
            Line(
                physical_page,
                ordinal,
                round(x, 3),
                round(y, 3),
                round(right, 3),
                round(size, 3),
                text,
                kind,
            )
        )
    return result


def paragraph_break(previous: Line, current: Line) -> bool:
    if previous.kind != current.kind:
        return True
    if current.kind in {"caption", "epigraph", "attribution"}:
        return current.page != previous.page or current.y - previous.y > 25
    base = 73 if current.page % 2 else 48.5
    if current.kind == "body" and abs(current.x - base - 34.5) < 2:
        return True
    if current.kind == "quotation" and current.x > base + 50:
        return True
    # A return from a quotation is handled by kind; a nonindented paragraph
    # after a deliberate vertical gap must also stay separate.
    return current.page == previous.page and current.y - previous.y > 20


def _review_key(previous: Line, current: Line, kind: str) -> str:
    return digest(f"{kind}|{previous.key}|{previous.text}|{current.key}|{current.text}")


def validate_review(review: dict) -> dict:
    """Keep the committed reconstruction ledger source-bound and prose-free."""
    if review.get("source_sha256") != PDF_SHA256:
        raise PdfPreparationError("Review decisions belong to another PDF")
    decisions = review.get("decisions")
    if not isinstance(decisions, dict):
        raise PdfPreparationError("Review decisions must be an object")
    for key, decision in decisions.items():
        if (
            not re.fullmatch(r"[0-9a-f]{64}", key)
            or not isinstance(decision, dict)
            or set(decision) != {"action", "basis", "physical_page"}
            or decision["action"] not in {"join", "keep", "space"}
            or not re.fullmatch(r"[a-z_]+", str(decision["basis"]))
            or not isinstance(decision["physical_page"], int)
            or not 11 <= decision["physical_page"] <= 509
        ):
            raise PdfPreparationError("Invalid or prose-bearing review decision")
    return decisions


def join_lines(lines: list[Line], vocabulary: set[str], decisions: dict, events: list[dict]) -> str:
    """Undo wrapping using same-PDF evidence or a source-bound reviewed decision."""
    text = lines[0].text
    for previous, current in zip(lines, lines[1:]):
        right = current.text
        before = re.search(r"([^\W_]+)-$", text, re.UNICODE)
        after = re.match(r"([^\W_]+)", right, re.UNICODE)
        if before and after:
            left_word, right_word = before[1], after[1]
            joined = (left_word + right_word).casefold()
            hyphenated = (left_word + "-" + right_word).casefold()
            key = _review_key(previous, current, "line_end_hyphen")
            reviewed = decisions.get(key)
            if reviewed:
                action, reason = reviewed["action"], "reviewed_pdf"
            elif joined in vocabulary and hyphenated not in vocabulary:
                action, reason = "join", "same_pdf_unbroken_word"
            elif hyphenated in vocabulary and joined not in vocabulary:
                action, reason = "keep", "same_pdf_unbroken_compound"
            else:
                action, reason = "unresolved", "ambiguous_line_end_hyphen"
            if action not in {"join", "keep", "unresolved"}:
                raise PdfPreparationError(f"Invalid reconstruction action: {key}")
            events.append(
                {
                    "id": key,
                    "kind": "line_end_hyphen",
                    "page": previous.page,
                    "line": previous.ordinal,
                    "next_page": current.page,
                    "left": previous.text,
                    "right": current.text,
                    "candidate": hyphenated,
                    "action": action,
                    "reason": reason,
                }
            )
            text = text[:-1] + right if action == "join" else text + right
        elif re.search(r"https?://\S*$", text) and not re.search(r"[.,;)]$", text):
            # URL continuations need explicit review, even if their next line
            # resembles prose. They must never be silently joined to a sentence.
            key = _review_key(previous, current, "url_wrap")
            action = decisions.get(key, {}).get("action", "unresolved")
            if action not in {"join", "space", "unresolved"}:
                raise PdfPreparationError(f"Invalid URL action: {key}")
            events.append(
                {
                    "id": key,
                    "kind": "url_wrap",
                    "page": previous.page,
                    "line": previous.ordinal,
                    "next_page": current.page,
                    "left": previous.text,
                    "right": current.text,
                    "action": action,
                    "reason": "reviewed_pdf" if action != "unresolved" else "ambiguous_url_wrap",
                }
            )
            text += ("" if action == "join" else " ") + right
        else:
            text += " " + right
    return re.sub(r"\s+", " ", text).strip()


def extract_published_pdf(pdf_path: Path, review_path: Path | None = DEFAULT_REVIEW) -> dict:
    source = pdf_path.read_bytes()
    if len(source) != PDF_BYTES or digest(source) != PDF_SHA256:
        raise PdfPreparationError("The source does not match the authoritative published PDF")
    import pymupdf

    if pymupdf.VersionBind != "1.28.0":
        raise PdfPreparationError("Preparation requires the locked PyMuPDF 1.28.0")
    review = (
        json.loads(review_path.read_text(encoding="utf-8"))
        if (review_path and review_path.is_file())
        else {"source_sha256": PDF_SHA256, "decisions": {}}
    )
    decisions = validate_review(review)
    with pymupdf.open(stream=source, filetype="pdf") as pdf:
        if len(pdf) != PDF_PAGES or any(tuple(p.rect)[2:] != (432, 648) for p in pdf):
            raise PdfPreparationError("Unexpected page count or trim size")
        outline = pdf.get_toc()
        # The PDF outline locates sections; visible headings supply their wording.
        starts = [p for _, _, p in outline if 11 <= p <= 507]
        if len(starts) != 28 or starts[0] != 11 or starts[-1] != 507:
            raise PdfPreparationError("The publication must contain 28 substantive sections")
        all_lines = {n: page_lines(pdf[n - 1], n) for n in range(11, 510)}
        labels = {n: pdf[n - 1].get_label() for n in range(1, 631)}
        # Only complete tokens from individual lines qualify as word evidence.
        vocabulary = set()
        for page in pdf:
            for line in page.get_text(sort=True).splitlines():
                tokens = list(_WORD.finditer(line))
                for token in tokens:
                    if token.start() == 0 or line[token.start() - 1 : token.start()] == "-":
                        continue
                    if line[token.end() :].strip() == "-":
                        continue
                    vocabulary.add(token[0].casefold())
    events: list[dict] = []
    documents = []
    all_notes: dict[int, dict] = {}
    references: Counter = Counter()
    for section_index, start in enumerate(starts):
        stop = starts[section_index + 1] if section_index + 1 < len(starts) else 510
        lines = [line for n in range(start, stop) for line in all_lines[n]]
        title_lines = [line for line in lines if line.kind == "heading"]
        if not title_lines or any(line.page != start for line in title_lines):
            raise PdfPreparationError(f"Unexpected heading structure at physical page {start}")
        title = " ".join(line.text for line in title_lines)
        notes: dict[int, list[Line]] = {}
        note_id = None
        for line in lines:
            if line.kind != "footnote":
                continue
            marker = _NOTE.match(line.text)
            if marker:
                note_id = int(marker[1])
                if note_id in notes or note_id in all_notes:
                    raise PdfPreparationError(f"Duplicate note definition {note_id}")
                notes[note_id] = []
                line = Line(**{**asdict(line), "text": line.text[marker.end() :].strip()})
            if note_id is None:
                raise PdfPreparationError(f"Orphan footnote line {line.key}")
            notes[note_id].append(line)
        for number, note_lines in notes.items():
            all_notes[number] = {
                "text": join_lines(note_lines, vocabulary, decisions, events),
                "lines": [line.key for line in note_lines],
                "pages": sorted({line.page for line in note_lines}),
            }
        paragraphs: list[Paragraph] = []
        for line in lines:
            if line.kind in {"heading", "margin", "footnote"}:
                continue
            if not paragraphs or paragraph_break(paragraphs[-1].lines[-1], line):
                paragraphs.append(Paragraph(line.kind))
            paragraphs[-1].lines.append(line)
        for paragraph in paragraphs:
            text = join_lines(paragraph.lines, vocabulary, decisions, events)
            paragraph.note_ids = [int(n) for n in _NOTE.findall(text)]
            references.update(paragraph.note_ids)
            if any(n not in notes for n in paragraph.note_ids):
                raise PdfPreparationError(f"Unresolved footnote reference at physical page {start}")
            paragraph.text = _NOTE.sub(
                lambda match: f" [Footnote {match[1]}: {all_notes[int(match[1])]['text']}]", text
            )
        # Keep the established Introduction filename; later ordinals follow the
        # published order, with no phantom geological-formation document.
        safe = re.sub(r'[<>:"/\\|?*\x00-\x1f]+', "_", title).strip(" ._")
        filename = f"{section_index + 5:02d}_{safe}.md"
        if section_index == 0:
            filename = "05_Introduction.md"
        documents.append(
            {
                "filename": filename,
                "title": title,
                "physical_start": start,
                "physical_stop_exclusive": stop,
                "paragraphs": paragraphs,
            }
        )
    if set(all_notes) != set(range(2, 629)) or references != Counter({n: 1 for n in all_notes}):
        raise PdfPreparationError(
            "Expected exactly one definition/reference for notes 2 through 628; "
            f"missing definitions={sorted(set(range(2, 629)) - set(all_notes))}, "
            f"reference anomalies={[(n, references[n]) for n in all_notes if references[n] != 1]}"
        )
    used = {event["id"] for event in events if event["reason"] == "reviewed_pdf"}
    if any(
        decisions[e["id"]]["physical_page"] != e["page"] for e in events if e["id"] in decisions
    ):
        raise PdfPreparationError("Review page no longer matches the source")
    if set(decisions) - used:
        raise PdfPreparationError(
            "Stale or unused review decisions: " + str(len(set(decisions) - used))
        )
    return {
        "documents": documents,
        "notes": all_notes,
        "events": events,
        "labels": labels,
        "lines": all_lines,
        "review_sha256": digest(json_bytes(review)),
    }


def write_prepared_corpus(
    pdf_path: Path,
    target: Path,
    *,
    review_path: Path | None = DEFAULT_REVIEW,
    inspect_only: bool = False,
) -> dict:
    """Write only into a fresh ignored staging directory; never touch active data."""
    target = target.resolve()
    if not target.is_relative_to(ROOT / "runtime"):
        raise PdfPreparationError("Published preparation targets must be under ignored runtime/")
    if target.exists():
        raise PdfPreparationError("Preparation target must not exist")
    extraction = extract_published_pdf(pdf_path, review_path)
    unresolved = [event for event in extraction["events"] if event["action"] == "unresolved"]
    target.mkdir(parents=True)
    (target / "reconstruction_review.private.json").write_bytes(json_bytes(extraction["events"]))
    (target / "page_lines.private.json").write_bytes(
        json_bytes(
            {n: [asdict(line) for line in lines] for n, lines in extraction["lines"].items()}
        )
    )
    if unresolved or inspect_only:
        report = {
            "status": "review_required" if unresolved else "inspected",
            "unresolved_decisions": len(unresolved),
            "decision_count": len(extraction["events"]),
            "section_count": len(extraction["documents"]),
            "api_calls": 0,
        }
        (target / "preparation_report.json").write_bytes(json_bytes(report))
        return report
    manuscript = target / "manuscript"
    output = target / "output"
    manuscript.mkdir()
    output.mkdir()
    chunks = []
    provenance = {}
    for document in extraction["documents"]:
        paragraphs = document["paragraphs"]
        paragraph_texts = [paragraph.text for paragraph in paragraphs]
        (manuscript / document["filename"]).write_text(
            "# " + document["title"] + "\n\n" + "\n\n".join(paragraph_texts) + "\n",
            encoding="utf-8",
            newline="\n",
        )
        records = chunk_paragraphs(paragraph_texts, PARAGRAPHS_PER_CHUNK, PARAGRAPH_OVERLAP)
        covered = set()
        for ordinal, record in enumerate(records, 1):
            chunk_id = f"{Path(document['filename']).stem}_{ordinal:03}"
            chunks.append(
                {
                    "document": document["filename"],
                    "chapter_title": document["title"],
                    "chunk_id": chunk_id,
                    **record,
                }
            )
            selected = paragraphs[record["paragraph_start"] - 1 : record["paragraph_end"]]
            pages = sorted({line.page for paragraph in selected for line in paragraph.lines})
            pages = sorted(
                set(pages)
                | {
                    page
                    for paragraph in selected
                    for note in paragraph.note_ids
                    for page in extraction["notes"][note]["pages"]
                }
            )
            provenance[chunk_id] = {"physical_pages": pages, "text_sha256": digest(record["text"])}
            covered.update(range(record["paragraph_start"], record["paragraph_end"] + 1))
        if covered != set(range(1, len(paragraphs) + 1)):
            raise PdfPreparationError("Existing chunker left an uncovered paragraph")
    chunks_path = output / "chunks.json"
    chunks_path.write_bytes(json_bytes(chunks))
    manifest = build_corpus_manifest(
        manuscript,
        chunks_path,
        source_pdf=pdf_path,
        title="Cradle of the Empire",
        embedded_chunk_count=0,
        extraction_stats={
            "footnote_definition_count": len(extraction["notes"]),
            "footnote_reference_count": len(extraction["notes"]),
            "resolved_footnote_reference_count": len(extraction["notes"]),
            "unresolved_decision_count": 0,
        },
    )
    manifest["publication"] = {
        "edition_id": EDITION_ID,
        "display_name": EDITION_NAME,
        "physical_page_count": PDF_PAGES,
        "arabic_page_one_physical": 15,
        "extraction_version": EXTRACTION_VERSION,
        "pymupdf_version": "1.28.0",
        # The Git parent alone cannot identify an implementation still under review.
        # Normalize checkout newlines so these hashes also reproduce on Linux.
        "preparation_code_sha256": {
            name: digest((ROOT / name).read_text(encoding="utf-8"))
            for name in ("backend/src/archivist/documents/published_pdf.py", "backend/src/archivist/documents/ingest.py", "backend/src/archivist/documents/manuscript_docx.py")
        },
        "review_sha256": extraction["review_sha256"],
        "excluded_physical_ranges": [[1, 10], [510, 630]],
        "caption_policy": "retain captions within substantive sections, as in the DOCX corpus",
    }
    manifest_path = output / "corpus_manifest.json"
    manifest_path.write_bytes(json_bytes(manifest))
    (output / "page_provenance.private.json").write_bytes(
        json_bytes(
            {
                "source_sha256": PDF_SHA256,
                "chunks_sha256": manifest["chunks_sha256"],
                "chunks": provenance,
                "paragraphs": {
                    d["filename"]: [asdict(p) for p in d["paragraphs"]]
                    for d in extraction["documents"]
                },
                "notes": extraction["notes"],
            }
        )
    )
    report = {
        "status": "prepared_unembedded",
        "eligible_chunk_count": len(chunks),
        "paragraph_count": manifest["extraction"]["paragraph_count"],
        "section_count": len(extraction["documents"]),
        "footnote_count": len(extraction["notes"]),
        "unresolved_decisions": 0,
        "decision_count": len(extraction["events"]),
        "api_calls": 0,
        "source_sha256": PDF_SHA256,
        "chunks_sha256": manifest["chunks_sha256"],
    }
    (target / "preparation_report.json").write_bytes(json_bytes(report))
    return report
