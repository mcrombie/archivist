"""Provider-free publication audit, including glyph accounting and reproducibility.

Plain language:
    Audit the prepared published-book material to see whether extraction preserved its text
    accounting and can be reproduced.

Technical role:
    Check source and manifest hashes, glyph counts, edition locators, and rebuilt corpus bytes;
    optionally write the audit report. This offline publication audit makes no provider calls.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend" / "src"))

from build_staged_index import validate_manifest
from archivist.documents.edition_locators import build_published_pdf_artifact
from archivist.documents.embedding_plan import embedding_plan
from archivist.api.public_sources import load_locator_index
from archivist.documents.published_pdf import PDF_SHA256, digest, json_bytes, write_prepared_corpus

NOTE = re.compile(r"\{\{fn:(\d+)\}\}")


def read(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def glyphs(text: str) -> Counter:
    return Counter(re.sub(r"\s", "", text))


def verify(pdf_path: Path, staging: Path, *, repeat: Path | None = None) -> dict:
    import pymupdf

    require(digest(pdf_path.read_bytes()) == PDF_SHA256, "Source hash mismatch")
    output = staging / "output"
    manifest = read(output / "corpus_manifest.json")
    chunks = read(output / "chunks.json")
    eligible, _ = validate_manifest(
        output / "chunks.json", chunks, manifest, collection_name="manuscript"
    )
    origins = read(output / "page_provenance.private.json")
    lines_by_page = read(staging / "page_lines.private.json")
    events = read(staging / "reconstruction_review.private.json")
    require(not any(e["action"] == "unresolved" for e in events), "Unresolved decisions")
    require(len({e["id"] for e in events}) == len(events), "Duplicate decisions")
    event_index = {(f"{e['page']}:{e['line']}", e["next_page"]): e for e in events}
    lines = {f"{n}:{line['ordinal']}": line for n, page in lines_by_page.items() for line in page}
    require(len(lines_by_page) == 499, "Substantive page coverage mismatch")
    assigned: Counter = Counter()

    def reconstruct(items: list[dict]) -> str:
        text = items[0]["text"]
        for previous, current in zip(items, items[1:]):
            key = (f"{previous['page']}:{previous['ordinal']}", current["page"])
            event = event_index.get(key)
            if event and event["kind"] == "line_end_hyphen":
                require(text.endswith("-"), "Review no longer aligns with source")
                text = (text[:-1] if event["action"] == "join" else text) + current["text"]
            else:
                text += ("" if event and event["action"] == "join" else " ") + current["text"]
        return re.sub(r"\s+", " ", text).strip()

    for number, note in origins["notes"].items():
        note_lines = [dict(lines[key]) for key in note["lines"]]
        require(note_lines[0]["text"].startswith(f"{{{{fn:{number}}}}}"), "Note marker mismatch")
        note_lines[0]["text"] = NOTE.sub("", note_lines[0]["text"], count=1).strip()
        require(reconstruct(note_lines) == note["text"], "Footnote reconstruction mismatch")
        assigned.update(note["lines"])
    reference_count = Counter()
    for document, paragraphs in origins["paragraphs"].items():
        start = paragraphs[0]["lines"][0]["page"]
        title = " ".join(
            line["text"] for line in lines_by_page[str(start)] if line["kind"] == "heading"
        )
        require(
            title == next(c["chapter_title"] for c in chunks if c["document"] == document),
            "Chapter title differs from visible PDF heading",
        )
        previous_position = (0, 0)
        for paragraph in paragraphs:
            for line in paragraph["lines"]:
                key = f"{line['page']}:{line['ordinal']}"
                require(line == lines[key], "Paragraph line differs from PDF geometry")
                require((line["page"], line["ordinal"]) > previous_position, "Source order changed")
                previous_position = (line["page"], line["ordinal"])
                assigned[key] += 1
            raw = reconstruct(paragraph["lines"])
            references = NOTE.findall(raw)
            reference_count.update(references)
            expanded = NOTE.sub(
                lambda m: f" [Footnote {m[1]}: {origins['notes'][m[1]]['text']}]", raw
            )
            require(expanded == paragraph["text"], "Substantive wording differs from source lines")
        expected = "# " + next(c["chapter_title"] for c in chunks if c["document"] == document)
        expected += "\n\n" + "\n\n".join(p["text"] for p in paragraphs) + "\n"
        require(
            (staging / "manuscript" / document).read_text(encoding="utf-8") == expected,
            "Markdown differs from verified paragraphs",
        )
    require(
        reference_count == Counter({str(n): 1 for n in range(2, 629)}), "Note coverage mismatch"
    )
    expected_lines = {
        key for key, line in lines.items() if line["kind"] not in {"heading", "margin"}
    }
    require(
        set(assigned) == expected_lines and set(assigned.values()) == {1},
        "A source line was omitted or duplicated",
    )
    # Independent of the line-merging/paragraph code: every raw text glyph on each
    # retained page must survive in the classified line inventory, including margins.
    with pymupdf.open(pdf_path) as pdf:
        for n, page_lines in lines_by_page.items():
            raw = "".join(
                s["text"]
                for b in pdf[int(n) - 1].get_text("dict")["blocks"]
                for line in b.get("lines", [])
                for s in line["spans"]
            )
            classified = "".join(NOTE.sub(lambda m: m[1], line["text"]) for line in page_lines)
            require(glyphs(raw) == glyphs(classified), f"Raw glyph accounting failed on page {n}")
    for chunk in chunks:
        selected = origins["paragraphs"][chunk["document"]][
            chunk["paragraph_start"] - 1 : chunk["paragraph_end"]
        ]
        require(chunk["text"] == "\n\n".join(p["text"] for p in selected), "Chunk wording mismatch")
        pages = sorted({line["page"] for p in selected for line in p["lines"]})
        pages = sorted(
            set(pages)
            | {
                page
                for p in selected
                for note in p["note_ids"]
                for page in origins["notes"][str(note)]["pages"]
            }
        )
        require(
            origins["chunks"][chunk["chunk_id"]]["physical_pages"] == pages, "Chunk page mismatch"
        )
    locator = build_published_pdf_artifact(
        pdf_path=pdf_path,
        chunks_path=output / "chunks.json",
        manifest_path=output / "corpus_manifest.json",
        provenance_path=output / "page_provenance.private.json",
    )
    require(read(output / "edition_locators.json") == locator, "Locator artifact differs")
    load_locator_index(output / "edition_locators.json", output / "corpus_manifest.json")
    repeat_count = 0
    if repeat is not None:
        write_prepared_corpus(pdf_path, repeat)
        repeat_output = repeat / "output"
        repeated_locator = build_published_pdf_artifact(
            pdf_path=pdf_path,
            chunks_path=repeat_output / "chunks.json",
            manifest_path=repeat_output / "corpus_manifest.json",
            provenance_path=repeat_output / "page_provenance.private.json",
        )
        (repeat_output / "edition_locators.json").write_bytes(json_bytes(repeated_locator))
        for source in repeat.rglob("*"):
            if source.is_file():
                require(
                    source.read_bytes() == (staging / source.relative_to(repeat)).read_bytes(),
                    f"Nondeterministic artifact: {source.name}",
                )
                repeat_count += 1
    return {
        "status": "verified_unembedded"
        if manifest["store"]["embedded_chunk_count"] == 0
        else "verified",
        "source_sha256": PDF_SHA256,
        "chunks_sha256": manifest["chunks_sha256"],
        "accounted_substantive_lines": len(assigned),
        "glyph_checked_pages": len(lines_by_page),
        "section_count": len(origins["paragraphs"]),
        "footnote_count": len(origins["notes"]),
        "eligible_chunk_count": len(eligible),
        "locator_count": len(locator["locators"]),
        "reconstruction_decisions": len(events),
        "unresolved_decisions": 0,
        "repeat_identical_files": repeat_count,
        "embedding_plan": embedding_plan(eligible),
        "api_calls": 0,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path)
    parser.add_argument("staging", type=Path)
    parser.add_argument(
        "--repeat", type=Path, help="Fresh ignored directory for deterministic rebuild"
    )
    args = parser.parse_args()
    report = verify(args.pdf, args.staging, repeat=args.repeat)
    path = args.staging / "offline_verification.json"
    path.write_bytes(json_bytes(report))
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
