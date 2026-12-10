"""Synthetic publication tests; no manuscript passages or private PDF required.

Plain language:
    Check preparation of a published-book PDF using invented examples, including cases where
    joining text could accidentally change its meaning.

Technical role:
    Test discretionary hyphens, reviewed URL continuations, paragraph boundaries, source-bound
    review records, edition locators, and runtime identity/readiness. No private PDF or
    manuscript passages are required.
"""

from archivist.api import public_routes

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from archivist.data_access.corpus import runtime_locator_path, runtime_manifest_path
from archivist.documents.edition_locators import PUBLISHED_EDITION_ID, edition_page_label
from archivist.api.public_sources import PublicSourceError, load_locator_index, public_source_payload
from archivist.api.public_telemetry import public_runtime_identity
from archivist.documents.published_pdf import (
    PDF_SHA256,
    Line,
    PdfPreparationError,
    _span_text,
    digest,
    extract_published_pdf,
    join_lines,
    json_bytes,
    page_lines,
    paragraph_break,
    validate_review,
    write_prepared_corpus,
)


def line(text, *, page=15, ordinal=1, x=73, y=50, kind="body"):
    return Line(page, ordinal, x, y, 370, 11.5, text, kind)


def test_discretionary_hyphen_uses_only_unambiguous_same_source_evidence():
    lines = [line("A synthetic exam-"), line("ple continues.", ordinal=2, y=64)]
    events = []
    assert join_lines(lines, {"example"}, {}, events) == "A synthetic example continues."
    assert events[0]["reason"] == "same_pdf_unbroken_word"
    events = []
    join_lines(lines, {"example", "exam-ple"}, {}, events)
    assert events[0]["action"] == "unresolved"
    decision = {events[0]["id"]: {"action": "keep"}}
    assert join_lines(lines, set(), decision, []) == "A synthetic exam-ple continues."


def test_url_continuation_requires_explicit_source_bound_review():
    lines = [line("https://example.invalid/path/"), line("next", ordinal=2, y=64)]
    events = []
    join_lines(lines, set(), {}, events)
    assert events[0]["action"] == "unresolved"
    assert join_lines(lines, set(), {events[0]["id"]: {"action": "join"}}, []) == (
        "https://example.invalid/path/next"
    )
    changed = [lines[0], line("different", ordinal=2, y=64)]
    second = []
    join_lines(changed, set(), {events[0]["id"]: {"action": "join"}}, second)
    assert second[0]["action"] == "unresolved"


def test_paragraph_indentation_survives_page_break_without_splitting_continuation():
    previous = line("continues", y=570)
    assert not paragraph_break(previous, line("here", page=16, x=48.5, y=35.5))
    assert paragraph_break(previous, line("New paragraph", page=16, x=83, y=35.5))
    assert paragraph_break(previous, line("Quotation", kind="quotation"))


def test_detached_note_marker_merges_and_appendix_top_line_is_not_a_running_head():
    spans = [
        {"text": "Synthetic text", "size": 11.5, "bbox": (73, 35.5, 135, 48)},
        {"text": "12", "size": 6.744, "bbox": (135, 34.5, 143, 42)},
    ]
    assert _span_text(spans) == "Synthetic text{{fn:12}}"
    page = SimpleNamespace(
        get_text=lambda _: {
            "blocks": [{"type": 0, "lines": [{"bbox": s["bbox"], "spans": [s]} for s in spans]}]
        },
        get_drawings=lambda: [],
    )
    parsed = page_lines(page, 505)
    assert len(parsed) == 1 and parsed[0].kind == "body"
    assert parsed[0].text == "Synthetic text{{fn:12}}"


def test_source_hash_and_target_boundaries_fail_before_extraction(tmp_path):
    pdf = tmp_path / "wrong.pdf"
    pdf.write_bytes(b"synthetic wrong source")
    with pytest.raises(PdfPreparationError, match="authoritative"):
        extract_published_pdf(pdf)
    with pytest.raises(PdfPreparationError, match="ignored runtime"):
        write_prepared_corpus(pdf, Path(__file__).resolve().parents[2] / "manuscript")


def test_committed_review_is_source_bound_and_contains_no_prose_fields():
    review = json.loads(
        (Path(__file__).resolve().parents[2] / "fixtures/published_pdf_review.json").read_text()
    )
    assert len(validate_review(review)) > 0
    bad = {"source_sha256": PDF_SHA256, "decisions": {"a" * 64: {"text": "private"}}}
    with pytest.raises(PdfPreparationError, match="prose-bearing"):
        validate_review(bad)


def make_publication(tmp_path):
    manifest = {
        "source": {"kind": "pdf", "sha256": PDF_SHA256},
        "publication": {"edition_id": PUBLISHED_EDITION_ID},
        "extraction": {"searchable_chunk_count": 1},
        "chunks": [{"chunk_id": "05_Synthetic_001", "document": "05_Synthetic.md"}],
    }
    output = tmp_path / "output"
    output.mkdir()
    manifest_path = output / "corpus_manifest.json"
    manifest_path.write_bytes(json_bytes(manifest))
    artifact = {
        "schema": "archivist.edition_locators/1",
        "edition": {
            "edition_id": PUBLISHED_EDITION_ID,
            "display_name": "Published First Edition (2026)",
            "locator_kind": "page",
            "source_asset_sha256": PDF_SHA256,
            "corpus_manifest_sha256": digest(manifest_path.read_bytes()),
            "mapping_version": "synthetic",
            "status": "verified",
            "physical_page_count": 630,
        },
        "locators": [
            {
                "chunk_id": "05_Synthetic_001",
                "edition_id": PUBLISHED_EDITION_ID,
                "label_start": "1",
                "label_end": "2",
                "physical_page_start": 15,
                "physical_page_end": 16,
                "confidence": "high",
                "method": "synthetic",
                "matched_anchor_count": 0,
                "sampled_anchor_count": 0,
                "repeated_anchor_count": 0,
            }
        ],
    }
    locator_path = output / "edition_locators.json"
    locator_path.write_bytes(json_bytes(artifact))
    return manifest_path, locator_path


@pytest.fixture
def publication(tmp_path):
    return make_publication(tmp_path)


def test_published_locators_use_manifest_count_and_correct_printed_labels(publication):
    manifest, locators = publication
    assert edition_page_label(11, PUBLISHED_EDITION_ID) == "xi"
    assert edition_page_label(15, PUBLISHED_EDITION_ID) == "1"
    assert edition_page_label(507, PUBLISHED_EDITION_ID) == "493"
    payload = public_source_payload(
        "Synthetic claim. [Source 1]",
        [
            {
                "chunk_id": "05_Synthetic_001",
                "text": "Synthetic claim.",
                "chapter_title": "Synthetic",
            }
        ],
        locator_path=locators,
        manifest_path=manifest,
    )
    assert payload["sources"][0]["edition"]["name"] == "Published First Edition (2026)"
    assert payload["sources"][0]["locator"]["start"] == "1"
    assert len(payload["sources"][0]["excerpt"]) <= 280
    data = json.loads(manifest.read_text())
    data["source"]["sha256"] = "0" * 64
    manifest.write_bytes(json_bytes(data))
    with pytest.raises(PublicSourceError):
        load_locator_index(locators, manifest)


def test_bundle_paths_fail_closed_if_only_one_identity_file_exists(publication):
    manifest, locators = publication
    root = manifest.parent.parent
    assert runtime_manifest_path(root) == manifest
    assert runtime_locator_path(root) == locators
    manifest.unlink()
    assert runtime_manifest_path(root) == manifest
    assert not manifest.exists()


def test_new_publication_identity_does_not_claim_historical_evaluation(publication):
    manifest, _ = publication
    identity = public_runtime_identity(corpus_manifest_path=manifest, environment={})
    assert identity["schema"] == "archivist.public_runtime_identity/6"
    assert identity["frozen_candidate_commit"] is None
    assert identity["frozen_candidate_rag_policy"] is None


@pytest.mark.parametrize("embedded,expected", [(480, 200), (481, 503), (0, 503)])
def test_public_readiness_uses_verified_current_count(monkeypatch, embedded, expected):
    from fastapi.testclient import TestClient
    from archivist.config.exposure_profile import ExposureSettings
    from archivist.api import web_api

    monkeypatch.setattr(
        public_routes,
        "_public_project_config",
        lambda _: {
            "project": {
                "embedded": True,
                "embedded_chunks": embedded,
                "stats": {"searchable_chunks": 480},
            }
        },
    )
    app = web_api.create_app(ExposureSettings.public_demo(monthly_budget_usd="5.00"))
    assert TestClient(app).get("/api/health").status_code == expected
