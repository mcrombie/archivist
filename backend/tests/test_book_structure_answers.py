"""Keep book-organization evidence separate from historical passage evidence.

Plain language:
    Use an invented contents page to check what the answer writer receives and
    what readers can cite. No manuscript text or live model is needed.
Technical role:
    Test the optional authored schema, support-type validation, workflow source
    numbering, and public manifest binding with controlled provider responses.
"""

import hashlib
import json
from dataclasses import replace
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from openai.lib._pydantic import to_strict_json_schema
from test_authored_response import TURN, _dossier
from test_book_outline import synthetic_book
from test_retrieved_answer_workflow import CHUNKS, RecordingClient, _install_retrieval, _run

from archivist.answering import authored_response as author
from archivist.answering import retrieved_answer_workflow as workflow
from archivist.answering.book_structure_context import (
    BookStructureSource,
    OUTLINE_ANSWER_POLICY_VERSION,
)
from archivist.api.public_sources import PublicSourceError
from archivist.api.structure_sources import attach_structure_sources
from archivist.api import public_routes, web_api
from archivist.answering.rag_pipeline import AnswerModeResult
from archivist.config.exposure_profile import ExposureSettings
from archivist.documents.book_outline import verify_book_outline
from archivist.modes.archivist_modes import ArchivistMode


@pytest.fixture
def outline():
    manifest, chunks = synthetic_book()
    return verify_book_outline(
        manifest,
        chunks,
        manifest_sha256=hashlib.sha256(json.dumps(manifest).encode()).hexdigest(),
        integrity_passed=True,
    ).outline


def structure_response(source, *, kind="structure", support_id=None):
    return author.OutlineAuthoredResponse.model_validate(
        {
            "schema": "archivist.retrieval_authored_answer/2",
            "disposition": "answered",
            "paragraphs": [
                {
                    "runs": [
                        {
                            "kind": kind,
                            "text": "The contents lists three numbered chapters.",
                            "support_unit_ids": [support_id or source.unit_id],
                        }
                    ]
                }
            ],
            "follow_up_questions": [
                {"text": "Would you like to explore a chapter?", "support_unit_ids": []}
            ],
        }
    )


def test_model_context_contains_ordered_outline_without_document_paths(outline):
    dossier = replace(_dossier(), book_structure=BookStructureSource(outline, 3))
    data = json.loads(
        author.build_authored_response_input(
            question="Describe the book's organization",
            resolved_turn=TURN,
            dossier=dossier,
            mode=ArchivistMode.PROFESSIONAL,
        )
    )
    assert data["schema"] == "archivist.authored_response_input/3"
    structure = data["retrieval_dossier"]["book_structure"]
    assert structure["chapter_count"] == 3
    assert [s["title"] for s in structure["sections"]] == [s.title for s in outline.sections]
    assert "private-" not in json.dumps(structure)
    assert len(data["retrieval_dossier"]["units"]) == 2


def test_outline_response_schema_is_strict_and_legacy_schema_stays_separate():
    schema = to_strict_json_schema(author.OutlineAuthoredResponse)
    assert schema["properties"]["schema"]["const"] == "archivist.retrieval_authored_answer/2"
    assert schema["additionalProperties"] is False
    assert schema["$defs"]["StructureAuthoredRun"]["properties"]["kind"]["const"] == "structure"
    assert "support_unit_ids" in schema["$defs"]["StructureAuthoredRun"]["required"]
    assert "StructureAuthoredRun" not in to_strict_json_schema(author.AuthoredResponse)["$defs"]


@pytest.mark.parametrize("passages", [True, False])
def test_structure_claim_is_citable_even_without_retrieved_passages(outline, passages):
    dossier = _dossier()
    if not passages:
        dossier = replace(dossier, units=())
    source = BookStructureSource(outline, len(dossier.units) + 1)
    dossier = replace(dossier, book_structure=source)
    result = author.validate_and_render_authored_response(
        structure_response(source),
        dossier,
        mode=ArchivistMode.PROFESSIONAL,
    )
    assert f"[Source {source.source_number}]" in result.answer
    assert result.used_unit_ids == (source.unit_id,)


@pytest.mark.parametrize(
    "kind,support",
    [
        ("grounded", "outline"),
        ("structure", "unit:1"),
        ("structure", "forged:id"),
    ],
)
def test_outline_cannot_substitute_for_historical_support(outline, kind, support):
    source = BookStructureSource(outline, 3)
    response = structure_response(
        source, kind=kind, support_id=source.unit_id if support == "outline" else support
    )
    with pytest.raises(author.AuthoredResponseContractError):
        author.validate_and_render_authored_response(
            response,
            replace(_dossier(), book_structure=source),
            mode=ArchivistMode.PROFESSIONAL,
        )


def test_provider_gets_versioned_schema_and_outline_in_one_call(monkeypatch, outline):
    source = BookStructureSource(outline, 3)
    calls = []

    def parse(client, **kwargs):
        calls.append(kwargs)
        assert kwargs["text_format"] is author.OutlineAuthoredResponse
        assert "Verified book structure" in kwargs["instructions"]
        return SimpleNamespace(
            output_parsed=structure_response(source), output=(), status="completed"
        )

    monkeypatch.setattr(author, "tracked_responses_parse", parse)
    result = author.generate_authored_response(
        RecordingClient(),
        question="Describe the contents",
        resolved_turn=TURN,
        dossier=replace(_dossier(), book_structure=source),
        mode=ArchivistMode.PROFESSIONAL,
    )
    assert result.status is author.AuthoredResponseStatus.GENERATED
    assert len(calls) == 1


@pytest.mark.parametrize("passages,cite_outline", [(True, True), (False, True), (True, False)])
def test_workflow_keeps_outline_out_of_retrieval_and_appends_only_cited_reference(
    monkeypatch,
    outline,
    passages,
    cite_outline,
):
    _install_retrieval(monkeypatch, CHUNKS if passages else [])
    seen = []

    def generate(client, *, dossier, **kwargs):
        seen.append(dossier)
        source = dossier.book_structure
        response = (
            structure_response(source)
            if cite_outline
            else structure_response(
                source,
                kind="grounded",
                support_id=dossier.units[0].unit_id,
            )
        )
        return author.validate_and_render_authored_response(
            response, dossier, mode=ArchivistMode.PROFESSIONAL
        )

    monkeypatch.setattr(workflow, "generate_authored_response", generate)
    result = _run(client_factory=RecordingClient, book_outline=outline)
    assert result.status == "retrieval_authored"
    assert result.answer_strategy_version == OUTLINE_ANSWER_POLICY_VERSION
    assert len(seen) == 1
    assert len(result.final_chunks) == int(passages)
    assert all(c["document"] != "private-contents.md" for c in result.final_chunks)
    assert bool(result.structure_sources) is cite_outline
    if cite_outline:
        assert result.structure_sources[0].source_number == len(result.final_chunks) + 1
    assert result.diagnostics["generation"]["normalizer_version"] == OUTLINE_ANSWER_POLICY_VERSION


def test_failed_writer_returns_passages_without_structural_reference(monkeypatch, outline):
    _install_retrieval(monkeypatch, CHUNKS)

    def fail(*args, **kwargs):
        raise RuntimeError("synthetic failure")

    monkeypatch.setattr(workflow, "generate_authored_response", fail)
    result = _run(client_factory=RecordingClient, book_outline=outline)
    assert result.status == "retrieval_authored_fallback"
    assert result.structure_sources == ()
    assert result.final_chunks


def test_public_reference_is_bound_to_manifest_and_has_no_paths(outline, tmp_path):
    manifest, _ = synthetic_book()
    path = tmp_path / "manifest.json"
    path.write_bytes(json.dumps(manifest).encode())
    result = SimpleNamespace(structure_sources=(BookStructureSource(outline, 1),))
    released = attach_structure_sources({"sources": []}, result, manifest_path=path)
    assert released["sources"][0]["kind"] == "book_structure"
    assert "private-" not in json.dumps(released)
    assert "sections" not in released["sources"][0]
    path.write_bytes(b"{}")
    with pytest.raises(PublicSourceError, match="corpus identity mismatch"):
        attach_structure_sources({"sources": []}, result, manifest_path=path)


def test_reference_cannot_overwrite_passage_source_number(outline):
    result = SimpleNamespace(structure_sources=(BookStructureSource(outline, 1),))
    with pytest.raises(PublicSourceError, match="numbering mismatch"):
        attach_structure_sources({"sources": [{"source_number": 1}]}, result)


@pytest.mark.parametrize("progressive", [False, True])
@pytest.mark.parametrize("with_passage", [False, True])
def test_public_generated_answer_releases_structural_reference_in_both_deliveries(
    monkeypatch,
    outline,
    tmp_path,
    progressive,
    with_passage,
):
    manifest, _ = synthetic_book()
    path = tmp_path / "manifest.json"
    path.write_bytes(json.dumps(manifest).encode())
    monkeypatch.setenv("ARCHIVIST_USAGE_DB", str(tmp_path / "usage.sqlite3"))
    monkeypatch.setattr(public_routes, "runtime_manifest_path", lambda *_: path)
    source = BookStructureSource(outline, 2 if with_passage else 1)
    returned = AnswerModeResult(
        answer=f"The contents lists three chapters [Source {source.source_number}].",
        final_chunks=CHUNKS if with_passage else [],
        status="retrieval_authored",
        plan=None,
        evidence_decision="direct_answer",
        diagnostics={},
        answer_strategy_version=OUTLINE_ANSWER_POLICY_VERSION,
        structure_sources=(source,),
    )
    monkeypatch.setattr(public_routes, "answer_project_question_result", lambda *a, **k: returned)

    def passage_references(*args, **kwargs):
        assert with_passage, "an outline-only answer needs no invented passage locator"
        return {
            "source_schema": "archivist.public_sources/1",
            "sources": [
                {
                    "kind": "public_locator",
                    "source_number": 1,
                    "title": "Synthetic chapter",
                }
            ],
        }

    monkeypatch.setattr(public_routes, "public_source_payload", passage_references)
    settings = ExposureSettings.public_demo(monthly_budget_usd="5.00")
    with TestClient(web_api.create_app(settings)) as client:
        response = client.post(
            "/api/projects/current/question" + ("/progressive" if progressive else ""),
            json={"question": "Describe the book's organization", "archivist_mode": "professional"},
        )
    assert response.status_code == 200
    if progressive:
        frame = json.loads(response.text.splitlines()[-1])
        assert frame["type"] == "complete"
        payload = frame["result"]
    else:
        payload = response.json()
    assert payload["sources"][-1]["kind"] == "book_structure"
    assert payload["source_schema"] == "archivist.public_sources/2"
    assert payload["sources"][-1]["source_number"] == source.source_number
    assert payload["prose_renderer_version"] == "retrieval-authored-outline-renderer-v1"
    assert "private-" not in response.text


def test_outline_timeout_diagnostics_keep_the_attempted_policy_without_a_model_claim():
    from archivist.answering.answer_run_details import _retrieval_authored_generation_trace

    trace = _retrieval_authored_generation_trace(
        mode=ArchivistMode.PROFESSIONAL,
        generation_called=False,
        generation_valid=False,
        fallback_code="request_timeout",
        with_book_structure=True,
    )
    assert trace["normalizer_version"] == OUTLINE_ANSWER_POLICY_VERSION
    assert trace["structured_generation_called"] is False
    assert trace["generator_model"] == "not-applicable"
