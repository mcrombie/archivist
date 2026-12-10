"""Plain language:
    Check when a previously written book-overview answer may be used and whether its citations
    still refer to the intended material.

Technical role:
    Test question/mode/facet eligibility, separation from product help, and prepared-answer
    citation and quotation bounds. Source checks use the local corpus rather than generating a
    new answer.
"""

import re
import hashlib
import json
from pathlib import Path

import pytest

from archivist.services import web_project
from archivist.modes.archivist_modes import ArchivistMode, settings_for_archivist_mode
from archivist.modes.perspectives import AnswerVoice
from archivist.answering.prepared_answers import (
    BOOK_OVERVIEW, PREPARED_ANSWERS, prepared_answer_for, verified_prepared_sources,
)
from archivist.answering.product_help import is_product_help_question
from archivist.api.public_sources import answer_has_extended_verbatim_overlap

MANIFEST = Path(__file__).resolve().parents[2] / "fixtures" / "corpus_manifest.json"


def settings_for(mode):
    lens, voice, worldview = settings_for_archivist_mode(mode)
    return {"historiographical_lens": lens, "voice": voice, "worldview": worldview}


def prepared_in(mode, question, **overrides):
    return prepared_answer_for(
        question,
        archivist_mode=mode,
        **{**settings_for(mode), **overrides},
    )


@pytest.mark.parametrize(
    "question",
    (
        "What is Cradle of the Empire about?",
        "what's cradle of the empire about",
        "What is this book about?",
        "What is the manuscript about?",
        "Waht is Cradle of the Empire about?",
    ),
)
def test_book_overview_questions_use_the_prepared_answer(question):
    assert prepared_in(ArchivistMode.PROFESSIONAL, question) is BOOK_OVERVIEW


@pytest.mark.parametrize(
    "question",
    (
        "What is Chapter 4 about?",
        "Who was Powhatan?",
        "What is Cradle of the Empire about, and who wrote it?",
        "What is Cradle of the Empire about?\nAnd tobacco?",
        "What do you do?",
    ),
)
def test_other_questions_do_not_use_a_prepared_answer(question):
    assert prepared_in(ArchivistMode.PROFESSIONAL, question) is None


@pytest.mark.parametrize(
    "mode",
    (
        ArchivistMode.ESSENTIAL,
        ArchivistMode.CLASSICAL_CHRONICLER,
        ArchivistMode.POLLYANNA,
        ArchivistMode.DOOMSAYER,
    ),
)
def test_other_perspectives_answer_live(mode):
    assert prepared_in(mode, "What is Cradle of the Empire about?") is None


def test_interpretive_overrides_answer_live():
    assert (
        prepared_in(
            ArchivistMode.PROFESSIONAL,
            "What is Cradle of the Empire about?",
            voice=AnswerVoice.ROMANTIC,
        )
        is None
    )


def test_the_overview_question_is_not_product_help():
    assert is_product_help_question("What is Cradle of the Empire about?") is False


def test_prepared_answers_cite_every_source_and_only_real_corpus_passages():
    manifest = MANIFEST.read_text(encoding="utf-8")
    assert len({prepared.answer_id for prepared in PREPARED_ANSWERS}) == len(PREPARED_ANSWERS)
    for prepared in PREPARED_ANSWERS:
        assert prepared.corpus_manifest_sha256 == hashlib.sha256(MANIFEST.read_bytes()).hexdigest()
        records = {chunk["chunk_id"]: chunk for chunk in json.loads(manifest)["chunks"]}
        assert tuple(records[chunk_id]["text_sha256"] for chunk_id in prepared.source_chunk_ids) == prepared.source_text_sha256
        # Answer prose renders as plain text, so markdown emphasis would show literally.
        assert "*" not in prepared.answer and "_" not in prepared.answer
        cited = {int(number) for number in re.findall(r"Source (\d+)", prepared.answer)}
        assert cited == set(range(1, len(prepared.source_chunk_ids) + 1))
        for chunk_id in prepared.source_chunk_ids:
            assert f'"{chunk_id}"' in manifest, f"{chunk_id} is not in the corpus manifest"


@pytest.mark.skipif(
    not web_project.LEGACY_CHUNKS_FILE.exists(),
    reason="the built-in manuscript chunks are not present in this checkout",
)
def test_prepared_answers_paraphrase_rather_than_reproduce_their_sources():
    chunks_by_id = {
        chunk["chunk_id"]: chunk for chunk in web_project.load_project_chunks("current")
    }
    for prepared in PREPARED_ANSWERS:
        sources = [chunks_by_id[chunk_id] for chunk_id in prepared.source_chunk_ids]
        assert verified_prepared_sources(prepared, list(chunks_by_id.values()), MANIFEST.read_bytes()) == sources
        assert not answer_has_extended_verbatim_overlap(prepared.answer, sources)
