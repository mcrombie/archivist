"""Coordinate a project's documents, search index, and answers.

Plain language:
    Connect a question to the right collection of material, choose how to answer
    it, and assemble the result for the browser. This file also retains the tools
    for importing and managing a local project.

Technical role:
    Provide project entry points and answer_project_question_result,
    coordinating corpus checks, retrieval, answer strategies, provider access,
    usage accounting, and progress callbacks. Delegate file paths, JSON I/O, and
    collection naming to data_access.archive_files and archive_names. Delegate
    archive descriptions to services.archive_details and document preparation to
    services.archive_setup. Conversation history and follow-up resolution live
    in services.conversation_context; answer-run reporting lives in
    answering.answer_run_details. services.search_indexing prepares searchable
    collections; services.archive_search owns archive retrieval entry points.
    services.book_index groups the separate tools for a book's names/topics index.
    answering.retrieved_answer_workflow runs the current RAG answer steps.
    answering.manuscript_structure answers chapter counts from checked metadata.
    services.answer_materials loads answer material and coordinates identity checks.
    Keep startup, client factories, check placement, and strategy selection here.
    API routes use api.request_models for validation and the source modules
    for development/public presentation.
"""

from __future__ import annotations

import os
from collections.abc import Mapping, Sequence
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path

from archivist.config.paths import REPOSITORY_ROOT
from time import perf_counter_ns
from typing import Any

import chromadb
import httpx
from dotenv import load_dotenv
from openai import OpenAI

# Retain the source builder used by existing service callers; other presentation
# helpers are imported directly from api.development_sources where needed.
from archivist.api.development_sources import (
    source_payload as source_payload,
)
# Reporting builders used by this coordinator; other builders live with their workflow.
from archivist.answering.answer_run_details import (
    _product_help_generation_trace,
    _prepared_answer_generation_trace,
)
from archivist.answering.answer_progress import (
    AnswerProgressStage,
    CheckedClaimCallback,
    ProgressCallback,
    ProviderStreamMilestoneCallback,
    emit_progress,
)
from archivist.modes.archivist_modes import (
    ArchivistMode,
    application_compiled_modes,
    archivist_mode_metadata,
    resolve_archivist_mode_settings,
)
from archivist.data_access.costs import (
    tracked_embeddings_create,
    tracked_responses_create,
)
from archivist.data_access import archive_files
from archivist.data_access.archive_files import read_json, write_json as write_json
from archivist.data_access.archive_names import collection_name as collection_name, slugify as slugify
from archivist.services import (
    answer_materials,
    archive_details,
    archive_search,
    archive_setup,
    book_index,
    conversation_context,
    search_indexing,
)
from archivist.services.search_indexing import friendly_openai_error as friendly_openai_error
from archivist.answering.authored_response import AUTHORED_RESPONSE_POLICY_VERSION
from archivist.answering.provider_errors import (
    PROVIDER_CREDITS_EXHAUSTED_MESSAGE as PROVIDER_CREDITS_EXHAUSTED_MESSAGE,
)
from archivist.documents.importers import (
    chapter_title_from_text,
)
from archivist.config.model_config import (
    GENERATOR_SETTINGS,
)
from archivist.modes.perspectives import (
    AnswerPerspective,
    AnswerVoice,
    HistoriographicalLens,
    Worldview,
    settings_for_legacy_perspective,
)
from archivist.answering.product_help import (
    PRODUCT_HELP_POLICY_VERSION,
    is_product_help_question,
    render_product_help_answer,
)
from archivist.answering.manuscript_structure import (
    MANUSCRIPT_STRUCTURE_POLICY_VERSION,
    answer_chapter_count,
    is_chapter_count_question,
)
from archivist.answering.book_structure_context import BookStructureSource
from archivist.answering.prepared_answers import (
    PREPARED_ANSWER_POLICY_VERSION,
    PREPARED_ANSWER_STATUS,
    prepared_answer_for,
    verified_prepared_sources,
)
from archivist.data_access.corpus import runtime_manifest_path
from archivist.modes.prompts import (
    build_answer_prompt,
    build_interpretive_answer_prompt,
)
from archivist.retrieval.query_planning import ResolvedTurn, build_question_plan
from archivist.answering.full_context_pipeline import run_full_context_answer
from archivist.answering.rag_pipeline import (
    AnswerModeResult,
    AnswerStrategy,
    EVIDENCE_PLANNED_POLICY,
    RagPolicy,
    preflight_answer_corpus,
    run_evidence_planned_answer,
)
from archivist.retrieval.retrieval import (
    finalize_context_chunks,
    retrieve_from_collection,
    retrieve_semantic_from_collection,
)


# The request flag still uses the historical name application_compiled.
# Call the current workflow by its actual name; retain the evaluation constants.
from archivist.answering.retrieved_answer_workflow import (
    run_retrieved_answer,
    AUTHORED_TOTAL_PROVIDER_DEADLINE_SECONDS as AUTHORED_TOTAL_PROVIDER_DEADLINE_SECONDS,
    AUTHORED_EMBEDDING_TIMEOUT_SECONDS as AUTHORED_EMBEDDING_TIMEOUT_SECONDS,
    AUTHORED_AUTHORING_TIMEOUT_SECONDS as AUTHORED_AUTHORING_TIMEOUT_SECONDS,
    CHARACTER_CONVERSATION_TIMEOUT_SECONDS as CHARACTER_CONVERSATION_TIMEOUT_SECONDS,
)


BASE_DIR = REPOSITORY_ROOT
load_dotenv(BASE_DIR / ".env")

DATA_ROOT = Path(os.getenv("ARCHIVIST_DATA_ROOT", str(BASE_DIR))).expanduser().resolve()
PROJECTS_DIR = DATA_ROOT / "projects"
CHROMA_DIR = DATA_ROOT / "chroma_db"
LEGACY_CHUNKS_FILE = DATA_ROOT / "output" / "chunks.json"
LEGACY_MANUSCRIPT_DIR = DATA_ROOT / "manuscript"
EMBED_MODEL = "text-embedding-3-small"

SUPPORTED_UPLOAD_SUFFIXES = archive_setup.SUPPORTED_UPLOAD_SUFFIXES
INDEX_NAME_PATTERN = archive_setup.INDEX_NAME_PATTERN

MAX_CONVERSATION_CONTEXT_TURNS = conversation_context.MAX_CONVERSATION_CONTEXT_TURNS
MAX_CONVERSATION_CONTEXT_CHARS = conversation_context.MAX_CONVERSATION_CONTEXT_CHARS
MAX_CONTEXT_QUESTION_CHARS = conversation_context.MAX_CONTEXT_QUESTION_CHARS
MAX_CONTEXT_ANSWER_CHARS = conversation_context.MAX_CONTEXT_ANSWER_CHARS
MAX_RESOLVED_QUERY_CHARS = conversation_context.MAX_RESOLVED_QUERY_CHARS
MAX_RESOLVED_TURN_OUTPUT_TOKENS = conversation_context.MAX_RESOLVED_TURN_OUTPUT_TOKENS

APPLICATION_COMPILED_MODES = application_compiled_modes()

CONVERSATION_QUERY_INSTRUCTIONS = conversation_context.CONVERSATION_QUERY_INSTRUCTIONS


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _elapsed_ms(start_ns: int) -> float:
    return round(max(0, perf_counter_ns() - start_ns) / 1_000_000, 3)


# Question trail, step 28 of 34 helper: attach supplied timings to an existing answer result.
# Early-answer branches can reach this helper before the ordinary manuscript workflow.
def _with_stage_timings(
    result: AnswerModeResult,
    **stage_timings_ms: float,
) -> AnswerModeResult:
    diagnostics = dict(getattr(result, "diagnostics", {}))
    existing = diagnostics.get("stage_timings_ms")
    timings = dict(existing) if isinstance(existing, Mapping) else {}
    timings.update(stage_timings_ms)
    diagnostics["stage_timings_ms"] = timings
    if not isinstance(result, AnswerModeResult):
        result.diagnostics = diagnostics
        return result
    return replace(result, diagnostics=diagnostics)


# Question trail, step 28 of 34 helper: attach the selected mode's metadata before returning to the API.
def _with_archivist_mode_metadata(
    result: AnswerModeResult,
    archivist_mode: ArchivistMode | str,
) -> AnswerModeResult:
    diagnostics = dict(getattr(result, "diagnostics", {}))
    diagnostics["archivist_mode"] = archivist_mode_metadata(archivist_mode)
    if not isinstance(result, AnswerModeResult):
        result.diagnostics = diagnostics
        return result
    return replace(result, diagnostics=diagnostics)


# Keep the service entry points used by existing callers. These functions supply
# the configured directory; data_access.archive_files owns the path-construction rules.
def project_dir(project_id: str) -> Path:
    return archive_files.project_dir(project_id, projects_dir=PROJECTS_DIR)


def manifest_path(project_id: str) -> Path:
    return archive_files.manifest_path(project_id, projects_dir=PROJECTS_DIR)


def chunks_path(project_id: str) -> Path:
    return archive_files.chunks_path(project_id, projects_dir=PROJECTS_DIR)


def existing_index_path(project_id: str) -> Path:
    return archive_files.existing_index_path(project_id, projects_dir=PROJECTS_DIR)


def source_dir(project_id: str) -> Path:
    return archive_files.source_dir(project_id, projects_dir=PROJECTS_DIR)


# Keep existing callers and configured paths here; archive_details owns the
# descriptive-record rules. Pass functions without calling them ahead of time.
def load_manifest(project_id: str) -> dict[str, Any]:
    return archive_details.load_manifest(
        project_id,
        manifest_path=manifest_path,
        current_project_manifest=current_project_manifest,
    )


def save_manifest(manifest: dict[str, Any]) -> dict[str, Any]:
    return archive_details.save_manifest(
        manifest, manifest_path=manifest_path, utc_now=utc_now
    )


def load_project_chunks(project_id: str) -> list[dict[str, Any]]:
    if project_id == "current":
        return read_json(LEGACY_CHUNKS_FILE, [])
    return read_json(chunks_path(project_id), [])


def load_existing_index_chunks(project_id: str) -> list[dict[str, Any]]:
    return read_json(existing_index_path(project_id), [])


def current_project_manifest() -> dict[str, Any]:
    return archive_details.current_project_manifest(
        chunks_file=LEGACY_CHUNKS_FILE,
        manuscript_dir=LEGACY_MANUSCRIPT_DIR,
        is_index_document_name=is_index_document_name,
        chroma_collection_count=chroma_collection_count,
    )


def list_projects() -> list[dict[str, Any]]:
    return archive_details.list_projects(
        projects_dir=PROJECTS_DIR, current_project_manifest=current_project_manifest
    )


# Keep setup entry points available to existing callers. The setup module owns
# document preparation; this service supplies the active directory and callbacks.
def is_index_document_name(name: str) -> bool:
    return archive_setup.is_index_document_name(name)


def is_index_document(path: Path, text: str) -> bool:
    return archive_setup.is_index_document(path, text)


def copy_upload_to_source(project_id: str, filename: str, content: bytes) -> list[str]:
    return archive_setup.copy_upload_to_source(
        project_id, filename, content, projects_dir=PROJECTS_DIR
    )


def safe_filename(filename: str) -> str:
    return archive_setup.safe_filename(filename)


def build_project(
    project_name: str,
    uploaded_files: list[tuple[str, bytes]],
    ignore_existing_index: bool,
    consult_existing_index: bool,
) -> dict[str, Any]:
    return archive_setup.build_project(
        project_name,
        uploaded_files,
        ignore_existing_index,
        consult_existing_index,
        projects_dir=PROJECTS_DIR,
        utc_now=utc_now,
        save_manifest=save_manifest,
    )


def unique_project_id(project_name: str) -> str:
    return archive_setup.unique_project_id(project_name, projects_dir=PROJECTS_DIR)


def openai_client() -> OpenAI:
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise RuntimeError("OPENAI_API_KEY is not set.")
    if should_trust_environment_proxy():
        return OpenAI(api_key=api_key)
    return OpenAI(api_key=api_key, http_client=httpx.Client(trust_env=False))


def should_trust_environment_proxy() -> bool:
    return os.getenv("ARCHIVIST_TRUST_ENV_PROXY", "").strip().lower() in {"1", "true", "yes", "on"}



def chroma_client() -> chromadb.PersistentClient:
    CHROMA_DIR.mkdir(parents=True, exist_ok=True)
    return chromadb.PersistentClient(path=str(CHROMA_DIR))


def active_collection_name(project_id: str) -> str:
    return archive_details.active_collection_name(project_id, manifest_path=manifest_path)


def chroma_collection_count(project_id: str) -> int:
    try:
        collection = chroma_client().get_collection(name=active_collection_name(project_id))
        return int(collection.count())
    except Exception:
        return 0


def current_answer_corpus_integrity():
    """Run the full local, text-free identity preflight used by Answer Mode."""

    return answer_materials.current_answer_corpus_integrity(
        data_root=DATA_ROOT,
        chroma_client=chroma_client,
        load_project_chunks=load_project_chunks,
        preflight_answer_corpus=preflight_answer_corpus,
    )


# Supply configuration and callbacks without constructing clients ahead of the
# workflow's own checks. Existing service entry points keep their call signatures.
def embed_texts(client: OpenAI, texts: list[str]) -> list[list[float]]:
    return search_indexing.embed_texts(
        client,
        texts,
        embedding_model=EMBED_MODEL,
        create_embeddings=tracked_embeddings_create,
        describe_error=friendly_openai_error,
    )


def embed_project(project_id: str) -> dict[str, Any]:
    return search_indexing.embed_project(
        project_id,
        load_manifest=load_manifest,
        load_project_chunks=load_project_chunks,
        openai_client=openai_client,
        chroma_client=chroma_client,
        embed_texts=embed_texts,
        save_manifest=save_manifest,
    )


def retrieve_project(project_id: str, query: str, n_results: int = 5) -> dict[str, Any]:
    return archive_search.retrieve_project(
        project_id,
        query,
        n_results=n_results,
        data_root=DATA_ROOT,
        current_chunks_file=LEGACY_CHUNKS_FILE,
        chunks_path=chunks_path,
        chroma_client=chroma_client,
        load_project_chunks=load_project_chunks,
        openai_client=openai_client,
        retrieve_from_collection=retrieve_from_collection,
        active_collection_name=active_collection_name,
    )


def retrieve_project_semantic(
    project_id: str,
    query: str,
    n_results: int = 5,
) -> dict[str, Any]:
    return archive_search.retrieve_project_semantic(
        project_id,
        query,
        n_results=n_results,
        chroma_client=chroma_client,
        openai_client=openai_client,
        retrieve_semantic_from_collection=retrieve_semantic_from_collection,
        active_collection_name=active_collection_name,
    )


# Preserve conversation entry points while conversation_context owns their rules.
# Pass the client factory without creating a client before history is checked.
def _truncate_conversation_text(value: object, limit: int) -> str:
    return conversation_context._truncate_conversation_text(value, limit)


def bounded_conversation_history(
    history: Sequence[Mapping[str, object]],
) -> list[dict[str, str]]:
    return conversation_context.bounded_conversation_history(history)


def build_conversation_query_input(
    question: str,
    history: Sequence[Mapping[str, object]],
) -> str:
    return conversation_context.build_conversation_query_input(question, history)


# Question trail, step 11 of 34 wrapper (other answering paths): Supply the resolver's dependencies.
def resolve_conversation_turn(
    question: str,
    history: Sequence[Mapping[str, object]],
) -> ResolvedTurn:
    # Question trail, step 11 of 34 call: conversation_context.resolve_conversation_turn is defined in
    # backend/src/archivist/services/conversation_context.py.
    return conversation_context.resolve_conversation_turn(
        question, history, openai_client=openai_client
    )


def resolve_conversation_query(
    question: str,
    history: Sequence[Mapping[str, object]],
) -> str:
    return conversation_context.resolve_conversation_query(
        question, history, resolve_conversation_turn=resolve_conversation_turn
    )


# Question trail, step 11 of 34 wrapper (current built-in RAG): Delegate local follow-up resolution.
def resolve_application_compiled_turn(
    question: str,
    history: Sequence[Mapping[str, object]],
) -> ResolvedTurn:
    # Question trail, step 11 of 34 call: conversation_context.resolve_application_compiled_turn
    # is defined in backend/src/archivist/services/conversation_context.py.
    return conversation_context.resolve_application_compiled_turn(question, history)


def annotate_chapter_titles(chunks: list[dict[str, Any]]) -> list[dict[str, Any]]:
    annotated: list[dict[str, Any]] = []
    current_document: str | None = None
    current_title: str | None = None
    for chunk in chunks:
        item = dict(chunk)
        document = str(item.get("document", ""))
        if document != current_document:
            current_document = document
            current_title = str(item.get("chapter_title") or "")
        detected = chapter_title_from_text(str(item.get("text", "")))
        if detected:
            current_title = detected
        item["chapter_title"] = current_title or item.get("chapter_title", "N/A")
        annotated.append(item)
    return annotated


def _resolved_answer_style(
    *,
    archivist_mode: ArchivistMode | str,
    perspective: AnswerPerspective | str | None,
    historiographical_lens: HistoriographicalLens | str | None,
    voice: AnswerVoice | str | None,
    worldview: Worldview | str | None,
) -> tuple[ArchivistMode, HistoriographicalLens, AnswerVoice, Worldview]:
    selected_mode, lens, selected_voice, selected_worldview = resolve_archivist_mode_settings(
        archivist_mode,
        historiographical_lens,
        voice,
        worldview,
    )
    if perspective is None:
        return selected_mode, lens, selected_voice, selected_worldview

    legacy_lens, legacy_voice, legacy_worldview = settings_for_legacy_perspective(perspective)
    if (
        historiographical_lens is None
        or historiographical_lens == HistoriographicalLens.EVIDENCE_FIRST
    ):
        lens = legacy_lens
    if voice is None or voice == AnswerVoice.SCHOLARLY:
        selected_voice = legacy_voice
    if worldview is None or worldview == Worldview.NONE:
        selected_worldview = legacy_worldview
    return selected_mode, lens, selected_voice, selected_worldview


def answer_project_question_legacy(
    project_id: str,
    question: str,
    n_results: int = 5,
    perspective: AnswerPerspective | str | None = None,
    *,
    historiographical_lens: HistoriographicalLens | str | None = None,
    voice: AnswerVoice | str | None = None,
    worldview: Worldview | str | None = None,
    archivist_mode: ArchivistMode | str = ArchivistMode.ESSENTIAL,
    progress_callback: ProgressCallback | None = None,
) -> tuple[str, list[dict[str, Any]]]:
    emit_progress(progress_callback, AnswerProgressStage.RETRIEVING_SOURCES)
    results = retrieve_project(project_id, question, n_results=n_results)
    emit_progress(progress_callback, AnswerProgressStage.PREPARING_CONTEXT)
    final_chunks = finalize_context_chunks(results, chunks=load_project_chunks(project_id))
    selected_mode, historiographical_lens, voice, worldview = _resolved_answer_style(
        archivist_mode=archivist_mode,
        perspective=perspective,
        historiographical_lens=historiographical_lens,
        voice=voice,
        worldview=worldview,
    )

    all_defaults = (
        selected_mode is ArchivistMode.ESSENTIAL
        and historiographical_lens == HistoriographicalLens.EVIDENCE_FIRST
        and voice == AnswerVoice.SCHOLARLY
        and worldview == Worldview.NONE
    )
    prompt = (
        build_answer_prompt(question, final_chunks)
        if all_defaults
        else build_interpretive_answer_prompt(
            question,
            final_chunks,
            historiographical_lens,
            voice,
            worldview,
            archivist_mode=selected_mode,
        )
    )
    emit_progress(progress_callback, AnswerProgressStage.GENERATING_ANSWER)
    response = tracked_responses_create(
        openai_client(),
        operation="answer_generation",
        input=prompt,
        **GENERATOR_SETTINGS.responses_create_kwargs(),
    )
    emit_progress(progress_callback, AnswerProgressStage.VALIDATING_ANSWER)
    return response.output_text, final_chunks


# Question trail, step 9 of 34: Receive the question and answer options from the API layer.
# Coordinate the selected answering path and return its answer, status, and source
# chunks. The public caller then applies its own checks before releasing those details.
def answer_project_question_result(
    project_id: str,
    question: str,
    n_results: int = 5,
    perspective: AnswerPerspective | str | None = None,
    *,
    historiographical_lens: HistoriographicalLens | str | None = None,
    voice: AnswerVoice | str | None = None,
    worldview: Worldview | str | None = None,
    archivist_mode: ArchivistMode | str = ArchivistMode.ESSENTIAL,
    resolved_turn: ResolvedTurn | None = None,
    history: Sequence[Mapping[str, object]] = (),
    answer_strategy: AnswerStrategy | str = AnswerStrategy.RAG,
    rag_policy: RagPolicy = EVIDENCE_PLANNED_POLICY,
    application_compiled: bool = False,
    allow_prepared_answers: bool = False,
    progress_callback: ProgressCallback | None = None,
    checked_claim_callback: CheckedClaimCallback | None = None,
    stream_milestone_callback: ProviderStreamMilestoneCallback | None = None,
) -> AnswerModeResult:
    """Answer through the selected evidence scope's pipeline.

    Grounded strategies share preflight and conversation resolution. A recognized
    chapter-count request returns after preflight, before resolution or retrieval.
    All branches return the same result shape to their API caller.
    Prepared answers are opt-in so evaluation runs keep exercising the live pipeline.
    """
    answer_run_started_ns = perf_counter_ns()
    selected_strategy = AnswerStrategy(answer_strategy)
    if selected_strategy is AnswerStrategy.FULL_CONTEXT and rag_policy != EVIDENCE_PLANNED_POLICY:
        raise ValueError("experimental RAG policies apply only to retrieval-backed answers")
    selected_mode, historiographical_lens, voice, worldview = _resolved_answer_style(
        archivist_mode=archivist_mode,
        perspective=perspective,
        historiographical_lens=historiographical_lens,
        voice=voice,
        worldview=worldview,
    )
    if application_compiled and (
        project_id != "current"
        or selected_strategy is not AnswerStrategy.RAG
        or selected_mode not in APPLICATION_COMPILED_MODES
    ):
        raise ValueError(
            "application-compiled answers require the built-in retrieval corpus "
            "and a supported reader mode"
        )

    if (
        application_compiled
        and resolved_turn is None
        and is_product_help_question(question, has_history=bool(history))
    ):
        # Question trail branch: direct product help returns before step 10, without corpus/model work.
        # A bounded question about the product has one stable, application-owned
        # answer. It must remain available without corpus loading, retrieval, or a
        # provider call, and it must not borrow a fictional character biography.
        emit_progress(progress_callback, AnswerProgressStage.GENERATING_ANSWER)
        emit_progress(progress_callback, AnswerProgressStage.VALIDATING_ANSWER)
        result = AnswerModeResult(
            answer=render_product_help_answer(),
            final_chunks=[],
            status="product_help",
            plan=None,
            evidence_decision="not_applicable",
            diagnostics={
                "rag_policy_version": AUTHORED_RESPONSE_POLICY_VERSION,
                "planner": {"status": "not_called"},
                "generation": _product_help_generation_trace(),
                "response_route": PRODUCT_HELP_POLICY_VERSION,
            },
            answer_strategy_version=AUTHORED_RESPONSE_POLICY_VERSION,
            resolved_question_text=question.strip(),
        )
        # Question trail, step 28 of 34 early return: _with_stage_timings and
        # _with_archivist_mode_metadata are defined above in this file,
        # backend/src/archivist/services/web_project.py. This branch rejoins the API return.
        return _with_stage_timings(
            _with_archivist_mode_metadata(result, selected_mode),
            answer_generation=0.0,
            answer_validation=0.0,
            total=_elapsed_ms(answer_run_started_ns),
        )

    prepared = (
        # Question trail branch: an enabled prepared answer can return before step 10.
        prepared_answer_for(
            question,
            archivist_mode=selected_mode,
            historiographical_lens=historiographical_lens,
            voice=voice,
            worldview=worldview,
        )
        if allow_prepared_answers and application_compiled and resolved_turn is None
        else None
    )
    if prepared is not None:
        # A stable question about the book itself has an answer written once from
        # the passages it cites. Check the approved manifest and exact cited text;
        # this needs no retrieval, embedding, or authoring call.
        emit_progress(progress_callback, AnswerProgressStage.GENERATING_ANSWER)
        sources = verified_prepared_sources(
            prepared, load_project_chunks(project_id), runtime_manifest_path(DATA_ROOT).read_bytes()
        )
        result = AnswerModeResult(
            answer=prepared.answer,
            final_chunks=sources,
            status=PREPARED_ANSWER_STATUS,
            plan=None,
            evidence_decision="direct_answer",
            diagnostics={
                "rag_policy_version": AUTHORED_RESPONSE_POLICY_VERSION,
                "planner": {"status": "not_called"},
                "generation": _prepared_answer_generation_trace(),
                "response_route": PREPARED_ANSWER_POLICY_VERSION,
            },
            answer_strategy_version=PREPARED_ANSWER_POLICY_VERSION,
            resolved_question_text=question.strip(),
        )
        emit_progress(progress_callback, AnswerProgressStage.VALIDATING_ANSWER)
        # Question trail, step 28 of 34 early return: _with_stage_timings and
        # _with_archivist_mode_metadata are defined above in this file,
        # backend/src/archivist/services/web_project.py. This branch rejoins the API return.
        return _with_stage_timings(
            _with_archivist_mode_metadata(result, selected_mode),
            answer_generation=0.0,
            answer_validation=0.0,
            total=_elapsed_ms(answer_run_started_ns),
        )

    # Custom projects do not yet persist the independent per-chunk identity
    # manifest required to certify a whole-corpus absence. Keep their established
    # behavior until project ingestion writes that snapshot.
    # Question trail branch: custom projects use the legacy path below, not steps 10-27.
    if project_id != "current":
        if rag_policy != EVIDENCE_PLANNED_POLICY:
            raise ValueError(
                "experimental RAG policies are available only for the built-in manuscript"
            )
        emit_progress(progress_callback, AnswerProgressStage.RESOLVING_QUESTION)
        turn = resolved_turn or resolve_conversation_turn(question, history)
        answer, final_chunks = answer_project_question_legacy(
            project_id,
            turn.standalone_question,
            n_results=n_results,
            historiographical_lens=historiographical_lens,
            voice=voice,
            worldview=worldview,
            archivist_mode=selected_mode,
            **({"progress_callback": progress_callback} if progress_callback is not None else {}),
        )
        result = AnswerModeResult(
            answer=answer,
            final_chunks=final_chunks,
            status="legacy_answer",
            plan=build_question_plan(turn),
            evidence_decision="legacy_unclassified",
            diagnostics={},
        )
        # Question trail, step 28 of 34 early return: _with_stage_timings and
        # _with_archivist_mode_metadata are defined above in this file,
        # backend/src/archivist/services/web_project.py. This branch rejoins the API return.
        return _with_stage_timings(
            _with_archivist_mode_metadata(result, selected_mode),
            total=_elapsed_ms(answer_run_started_ns),
        )

    emit_progress(progress_callback, AnswerProgressStage.CHECKING_CORPUS)
    # Question trail, step 10 of 34 call: load_answer_materials is defined in
    # backend/src/archivist/services/answer_materials.py. Load/check the built-in corpus materials.
    materials = answer_materials.load_answer_materials(
        project_id,
        data_root=DATA_ROOT,
        current_chunks_file=LEGACY_CHUNKS_FILE,
        chunks_path=chunks_path,
        chroma_client=chroma_client,
        load_project_chunks=load_project_chunks,
        preflight_answer_corpus=preflight_answer_corpus,
    )
    if (
        application_compiled
        and resolved_turn is None
        and is_chapter_count_question(question, has_history=bool(history))
    ):
        # Question trail branch after step 10: answer_chapter_count is defined in
        # answering/manuscript_structure.py. Use the contents outline just verified,
        # not retrieved passages. Success AND failure return here: no paid fallback.
        # Rejoin steps 28-30 below; ordinary RAG steps 11-27 are not needed.
        emit_progress(progress_callback, AnswerProgressStage.GENERATING_ANSWER)
        structure = answer_chapter_count(
            materials.outline_check, integrity_passed=materials.integrity.passed,
        )
        emit_progress(progress_callback, AnswerProgressStage.VALIDATING_ANSWER)
        result = AnswerModeResult(
            answer=structure.answer,
            final_chunks=[],
            status=structure.status,
            plan=None,
            evidence_decision=(
                "verified_book_outline" if structure.chapter_count is not None else "insufficient_evidence"
            ),
            diagnostics={
                "rag_policy_version": "not-applicable",
                "planner": {"status": "not_called"},
                "generation": {
                    "status": "not_called",
                    "validation_result": "not_run",
                    "content_outcome": (
                        "valid_complete" if structure.chapter_count is not None
                        else "insufficient_evidence"
                    ),
                    "structured_generation_called": False,
                    "prompt_version": "not-applicable",
                    "normalizer_version": MANUSCRIPT_STRUCTURE_POLICY_VERSION,
                    "instructions_sha256": "not-applicable",
                    "schema_sha256": "not-applicable",
                    "generator_model": "not-applicable",
                    "generator_reasoning_effort": "not-applicable",
                    "generator_verbosity": "not-applicable",
                },
                "response_route": MANUSCRIPT_STRUCTURE_POLICY_VERSION,
                "structure": {
                    "chapter_count": structure.chapter_count,
                    "reason": structure.reason,
                    "corpus_manifest_sha256": materials.corpus_manifest_sha256,
                },
            },
            answer_strategy_version=MANUSCRIPT_STRUCTURE_POLICY_VERSION,
            resolved_question_text=question.strip(),
            structure_sources=(
                (BookStructureSource(materials.outline_check.outline, 1),)
                if structure.chapter_count is not None and materials.outline_check.outline else ()
            ),
        )
        return _with_stage_timings(
            _with_archivist_mode_metadata(result, selected_mode),
            preflight=materials.preflight_ms,
            total=_elapsed_ms(answer_run_started_ns),
        )
    # Question trail, step 11 of 34: Reuse an already-resolved turn, or use conversation
    # history to clarify this question when the corpus check passed. If it failed,
    # keep the original question; the answering workflow will handle that failure.
    resolution_started_ns = perf_counter_ns()
    emit_progress(progress_callback, AnswerProgressStage.RESOLVING_QUESTION)
    turn = resolved_turn
    if turn is None:
        turn = (
            (
                # Question trail, step 11 of 34 calls: resolve_application_compiled_turn and
                # resolve_conversation_turn are wrappers defined above in this file,
                # backend/src/archivist/services/web_project.py. Follow the selected wrapper.
                resolve_application_compiled_turn(question, history)
                if application_compiled
                else resolve_conversation_turn(question, history)
            )
            if materials.integrity.passed
            else ResolvedTurn(
                standalone_question=question,
                trusted_user_texts=(question,),
            )
        )
    conversation_resolution_ms = _elapsed_ms(resolution_started_ns)
    if application_compiled:
        # Question trail, step 12 of 34 call: run_retrieved_answer is defined in
        # backend/src/archivist/answering/retrieved_answer_workflow.py. Pass the turn and materials.
        result = run_retrieved_answer(
            original_question=question,
            resolved_turn=turn,
            collection_handle=materials.collection,
            chunks=materials.chunks,
            corpus_trace=materials.corpus_trace,
            book_outline=materials.outline_check.outline,
            client_factory=openai_client,
            n_results=n_results,
            archivist_mode=selected_mode,
            historiographical_lens=historiographical_lens,
            voice=voice,
            worldview=worldview,
            integrity=materials.integrity,
            progress_callback=progress_callback,
            checked_claim_callback=checked_claim_callback,
        )
    # Question trail branch: Full Context and the historical policy below are alternative workflows.
    elif selected_strategy is AnswerStrategy.FULL_CONTEXT:
        client = openai_client() if materials.integrity.passed else object()
        # n_results has no referent here: full context has no retrieval depth to
        # tune. It is ignored rather than rejected so an existing client need not
        # conditionally omit a field based on the reader's evidence scope.
        result = run_full_context_answer(
            resolved_turn=turn,
            collection_handle=materials.collection,
            chunks=materials.chunks,
            client=client,
            corpus_trace=materials.corpus_trace,
            corpus_manifest=materials.corpus_manifest,
            corpus_manifest_sha256=materials.corpus_manifest_sha256,
            corpus_integrity=materials.integrity,
            require_store_identity=True,
            historiographical_lens=historiographical_lens,
            voice=voice,
            worldview=worldview,
            archivist_mode=selected_mode,
            **({"progress_callback": progress_callback} if progress_callback is not None else {}),
            **(
                {"checked_claim_callback": checked_claim_callback}
                if checked_claim_callback is not None
                else {}
            ),
            **(
                {"stream_milestone_callback": stream_milestone_callback}
                if stream_milestone_callback is not None
                else {}
            ),
        )
    else:
        client = openai_client() if materials.integrity.passed else object()
        result = run_evidence_planned_answer(
            resolved_turn=turn,
            collection_handle=materials.collection,
            chunks=materials.chunks,
            client=client,
            n_results=n_results,
            corpus_trace=materials.corpus_trace,
            corpus_manifest=materials.corpus_manifest,
            corpus_manifest_sha256=materials.corpus_manifest_sha256,
            corpus_integrity=materials.integrity,
            require_store_identity=True,
            historiographical_lens=historiographical_lens,
            voice=voice,
            worldview=worldview,
            archivist_mode=selected_mode,
            policy=rag_policy,
            **({"progress_callback": progress_callback} if progress_callback is not None else {}),
            **(
                {"checked_claim_callback": checked_claim_callback}
                if checked_claim_callback is not None
                else {}
            ),
            **(
                {"stream_milestone_callback": stream_milestone_callback}
                if stream_milestone_callback is not None
                else {}
            ),
        )
    # Question trail, step 28 of 34 return: attach settings metadata and elapsed times.
    # _with_archivist_mode_metadata and _with_stage_timings are defined above in
    # backend/src/archivist/services/web_project.py. Return to the API wrapper (step 29).
    return _with_stage_timings(
        _with_archivist_mode_metadata(result, selected_mode),
        preflight=materials.preflight_ms,
        conversation_resolution=conversation_resolution_ms,
        total=_elapsed_ms(answer_run_started_ns),
    )


def answer_project_question(
    project_id: str,
    question: str,
    n_results: int = 5,
    perspective: AnswerPerspective | str | None = None,
    *,
    historiographical_lens: HistoriographicalLens | str | None = None,
    voice: AnswerVoice | str | None = None,
    worldview: Worldview | str | None = None,
    archivist_mode: ArchivistMode | str = ArchivistMode.ESSENTIAL,
    resolved_turn: ResolvedTurn | None = None,
    history: Sequence[Mapping[str, object]] = (),
) -> tuple[str, list[dict[str, Any]]]:
    """Compatibility wrapper for callers that only need prose and sources."""
    result = answer_project_question_result(
        project_id,
        question,
        n_results=n_results,
        perspective=perspective,
        historiographical_lens=historiographical_lens,
        voice=voice,
        worldview=worldview,
        archivist_mode=archivist_mode,
        resolved_turn=resolved_turn,
        history=history,
    )
    return result.answer, result.final_chunks


# Preserve entry points for the earlier development book-index tools.
# Pass loaders and provider callbacks without invoking them ahead of the workflow.
def search_existing_index(project_id: str, term: str, limit: int = 8) -> list[dict[str, Any]]:
    return book_index.search_existing_index(
        project_id,
        term,
        limit=limit,
        load_existing_index_chunks=load_existing_index_chunks,
    )


def generate_index_entry(
    project_id: str, term: str, consult_existing_index: bool
) -> tuple[str, list[dict[str, Any]], list[dict[str, Any]]]:
    return book_index.generate_index_entry(
        project_id,
        term,
        consult_existing_index,
        retrieve_project_semantic=retrieve_project_semantic,
        load_project_chunks=load_project_chunks,
        search_existing_index=search_existing_index,
        openai_client=openai_client,
        tracked_responses_create=tracked_responses_create,
    )


def candidate_terms(project_id: str, limit: int = 50) -> list[dict[str, Any]]:
    return book_index.candidate_terms(
        project_id,
        limit=limit,
        load_project_chunks=load_project_chunks,
    )
