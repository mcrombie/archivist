"""Expose the local development tools and project-addressed question routes.

Plain language:
    Let a local developer inspect projects and sources, prepare searchable
    material, manage costs, and ask questions. These broader tools belong to
    the development interface; the public reader interface has its own routes.

Technical role:
    Register existing handlers in their original order on a development
    FastAPI app with CORS and static assets. Keep development preflight,
    request dispatch, and full-text source responses here; web_api selects the app.
"""

from __future__ import annotations
from archivist.api.structure_sources import attach_structure_sources

import logging
from typing import Annotated

from fastapi import FastAPI, File, Form, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

from archivist.answering.answer_progress import (
    CheckedClaimCallback,
    ProgressCallback,
    ProviderStreamMilestoneCallback,
)
from archivist.answering.rag_pipeline import (
    V27_COMPACT_CANDIDATE_POLICY,
    AnswerStrategy,
    RagPolicy,
    answer_run_diagnostics,
)
from archivist.api.answer_options import (
    _answer_mode_metadata,
    _feature_flags,
    _is_provider_free_request,
    _require_full_context_available,
    _uses_application_compiled_answer,
)
from archivist.api.development_sources import source_payload
from archivist.api.progressive_delivery import _progressive_answer_response
from archivist.api.request_models import (
    SAFE_USAGE_ID_PATTERN,
    CostSettingsRequest,
    DevelopmentRagPolicyVersion,
    IndexEntryRequest,
    QuestionRequest,
)
from archivist.config.exposure_profile import ExposureProfile, ExposureSettings
from archivist.data_access.costs import CostLimitExceeded, UsageLedger, enforce_usage_budget, usage_scope
from archivist.documents.importers import chapter_title_from_text
from archivist.services.web_project import (
    BASE_DIR,
    answer_project_question_result,
    build_project,
    candidate_terms,
    embed_project,
    generate_index_entry,
    list_projects,
    load_manifest,
    load_project_chunks,
    search_existing_index,
    source_dir,
)

FRONTEND_DIST = BASE_DIR / "frontend" / "dist"
logger = logging.getLogger("web_api")
EXPOSURE_SETTINGS = ExposureSettings.from_env()


def _development_rag_policy(
    project_id: str,
    request: QuestionRequest,
) -> RagPolicy | None:
    """Resolve the local experiment without widening the public API contract."""

    if request.rag_policy_version in {None, DevelopmentRagPolicyVersion.V26}:
        # Keep the established path's downstream call shape unchanged.
        return None
    if project_id != "current":
        raise HTTPException(
            status_code=422,
            detail={
                "code": "experimental_rag_policy_unavailable",
                "message": "The compact RAG experiment is available only for the built-in manuscript.",
            },
        )
    if request.answer_strategy is not AnswerStrategy.RAG:
        raise HTTPException(
            status_code=422,
            detail={
                "code": "experimental_rag_policy_requires_retrieval",
                "message": "The compact RAG experiment applies only to Retrieved passages.",
            },
        )
    return V27_COMPACT_CANDIDATE_POLICY


def _development_config() -> dict[str, object]:
    return {
        "exposure_profile": ExposureProfile.DEVELOPMENT.value,
        "project": load_manifest("current"),
        "features": _feature_flags(ExposureProfile.DEVELOPMENT, EXPOSURE_SETTINGS),
    }


def health() -> dict[str, str]:
    return {"status": "ok"}


def app_config() -> dict[str, object]:
    return _development_config()


def cost_summary(
    project_id: Annotated[str | None, Query(max_length=128)] = None,
    conversation_id: Annotated[
        str | None,
        Query(pattern=SAFE_USAGE_ID_PATTERN, max_length=128),
    ] = None,
    turn_id: Annotated[
        str | None,
        Query(pattern=SAFE_USAGE_ID_PATTERN, max_length=128),
    ] = None,
) -> dict[str, object]:
    return UsageLedger().summary(
        project_id=project_id,
        conversation_id=conversation_id,
        turn_id=turn_id,
    )


def cost_settings() -> dict[str, object]:
    return UsageLedger().get_settings()


def update_cost_settings(request: CostSettingsRequest) -> dict[str, object]:
    return UsageLedger().update_settings(
        monthly_budget_usd=request.monthly_budget_usd,
        warning_threshold_percent=request.warning_threshold_percent,
        hard_limit_enabled=request.hard_limit_enabled,
    )


def projects() -> dict[str, object]:
    return {"projects": list_projects()}


def project(project_id: str) -> dict[str, object]:
    try:
        return {"project": load_manifest(project_id)}
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


async def create_project(
    project_name: Annotated[str, Form()],
    ignore_existing_index: Annotated[bool, Form()] = True,
    consult_existing_index: Annotated[bool, Form()] = False,
    files: Annotated[list[UploadFile], File()] = [],
) -> dict[str, object]:
    if not files:
        raise HTTPException(status_code=400, detail="Upload at least one manuscript file.")

    uploaded_files: list[tuple[str, bytes]] = []
    for upload in files:
        uploaded_files.append((upload.filename or "upload.md", await upload.read()))

    try:
        manifest = build_project(
            project_name=project_name,
            uploaded_files=uploaded_files,
            ignore_existing_index=ignore_existing_index,
            consult_existing_index=consult_existing_index,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return {"project": manifest}


def embed(project_id: str) -> dict[str, object]:
    try:
        with usage_scope(project_id=project_id, enforce_budget=True):
            enforce_usage_budget()
            return {"project": embed_project(project_id)}
    except CostLimitExceeded as exc:
        raise _archive_tool_budget_error(exc) from exc
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Embedding failed: {exc}") from exc


def _development_question_preflight(
    request: QuestionRequest,
    *,
    project_id: str = "current",
) -> UsageLedger:
    _require_full_context_available(EXPOSURE_SETTINGS, request.answer_strategy)
    ledger = UsageLedger()
    if _is_provider_free_request(request, project_id=project_id):
        return ledger
    budget = ledger.budget_state()
    if budget["hard_limit_enabled"] and budget["exceeded"] and not request.allow_over_budget:
        raise HTTPException(
            status_code=402,
            detail={
                "code": "cost_limit_exceeded",
                "message": (
                    "The local monthly OpenAI cost limit has been reached. "
                    "Set allow_over_budget to true to run this request anyway."
                ),
                "budget": budget,
            },
        )
    return ledger


# Question trail, step 8 of 34 (development): Apply development policy and usage checks,
# call the shared answer service, and assemble the development response.
# Public requests instead use _run_public_question in api/public_routes.py.
def _run_development_question(
    project_id: str,
    request: QuestionRequest,
    *,
    progress_callback: ProgressCallback | None = None,
    checked_claim_callback: CheckedClaimCallback | None = None,
    stream_milestone_callback: ProviderStreamMilestoneCallback | None = None,
) -> dict[str, object]:
    rag_policy = _development_rag_policy(project_id, request)
    application_compiled = project_id == "current" and _uses_application_compiled_answer(
        archivist_mode=request.archivist_mode,
        answer_strategy=request.answer_strategy,
        legacy_perspective=request.perspective is not None,
        rag_policy_version=request.rag_policy_version,
    )
    ledger = _development_question_preflight(request, project_id=project_id)

    try:
        with usage_scope(
            project_id=project_id,
            conversation_id=request.conversation_id,
            turn_id=request.turn_id,
            enforce_budget=True,
            allow_over_budget=request.allow_over_budget,
        ):
            answer_kwargs: dict[str, object] = {
                "n_results": request.n_results,
                "historiographical_lens": request.historiographical_lens,
                "voice": request.voice,
                "worldview": request.worldview,
                "history": [turn.model_dump(exclude_none=True) for turn in request.history],
                "answer_strategy": request.answer_strategy,
            }
            if "archivist_mode" in request.model_fields_set:
                answer_kwargs["archivist_mode"] = request.archivist_mode
            if progress_callback is not None:
                answer_kwargs["progress_callback"] = progress_callback
            if checked_claim_callback is not None:
                answer_kwargs["checked_claim_callback"] = checked_claim_callback
            if stream_milestone_callback is not None:
                answer_kwargs["stream_milestone_callback"] = stream_milestone_callback
            if rag_policy is not None:
                answer_kwargs["rag_policy"] = rag_policy
            if application_compiled:
                answer_kwargs["application_compiled"] = True
                answer_kwargs["allow_prepared_answers"] = True
            # Question trail, step 9 of 34 call: answer_project_question_result is defined in
            # backend/src/archivist/services/web_project.py. Keep development options on this path.
            answer_result = answer_project_question_result(
                project_id,
                request.question,
                **answer_kwargs,
            )
            resolved_query = answer_result.resolved_question
            answer = answer_result.answer
            chunks = answer_result.final_chunks
            run_diagnostics = answer_run_diagnostics(answer_result)
        try:
            ledger.record_answer_run_diagnostics(
                project_id=project_id,
                conversation_id=request.conversation_id,
                turn_id=request.turn_id,
                diagnostics=run_diagnostics,
            )
        except Exception:
            logger.exception("Could not persist text-free answer-run diagnostics")
        try:
            costs = ledger.summary(
                project_id=project_id,
                conversation_id=request.conversation_id,
                turn_id=request.turn_id,
            )
        except Exception:
            logger.exception("Could not load the post-answer local cost summary")
            costs = None
        mode_metadata = _answer_mode_metadata(
            archivist_mode=request.archivist_mode,
            historiographical_lens=request.historiographical_lens,
            voice=request.voice,
            worldview=request.worldview,
            application_compiled=application_compiled,
            answer_status=answer_result.status,
            answer_strategy_version=getattr(answer_result, "answer_strategy_version", None),
        )
        # Question trail, steps 29-30 (development): source_payload below is defined in
        # backend/src/archivist/api/development_sources.py. This response may expose full
        # passages and diagnostics; it is not the public response. Continue in browser step 31.
        return {
            "answer": answer,
            "answer_status": answer_result.status,
            "content_outcome": getattr(answer_result, "content_outcome", None),
            "answer_strategy": getattr(
                answer_result,
                "answer_strategy",
                AnswerStrategy.RAG.value,
            ),
            "answer_strategy_version": getattr(
                answer_result,
                "answer_strategy_version",
                None,
            ),
            "evidence_decision": answer_result.evidence_decision,
            "run_diagnostics": run_diagnostics,
            "resolved_query": resolved_query,
            "conversation_id": request.conversation_id,
            "turn_id": request.turn_id,
            "archivist_mode": request.archivist_mode.value,
            "archivist_mode_version": mode_metadata["archivist_mode_version"],
            "influence_profile_id": mode_metadata["influence_profile_id"],
            "influence_profile_version": mode_metadata["influence_profile_version"],
            "influence_prompt_sha256": mode_metadata["influence_prompt_sha256"],
            "influence_provenance": mode_metadata["influence_provenance"],
            "prose_renderer_version": mode_metadata["prose_renderer_version"],
            "prose_renderer_prompt_sha256": mode_metadata["prose_renderer_prompt_sha256"],
            "prose_renderer_mode_instruction_sha256": mode_metadata[
                "prose_renderer_mode_instruction_sha256"
            ],
            "prose_renderer_influence_prompt_sha256": mode_metadata[
                "prose_renderer_influence_prompt_sha256"
            ],
            "historiographical_lens": request.historiographical_lens.value,
            "voice": request.voice.value,
            "worldview": request.worldview.value,
            "perspective": request.perspective.value if request.perspective is not None else None,
            **attach_structure_sources(source_payload(chunks), answer_result),
            "costs": costs,
        }
    except CostLimitExceeded as exc:
        raise HTTPException(
            status_code=402,
            detail={
                "code": "cost_limit_exceeded",
                "message": (
                    "The local monthly OpenAI cost limit has been reached. "
                    "Set allow_over_budget to true to run this request anyway."
                ),
                "budget": exc.budget,
            },
        ) from exc
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Question failed: {exc}") from exc


# Question trail, step 7 of 34 (Complete/development): The app registers this handler for
# POST /api/projects/{project_id}/question below. FastAPI supplies the project ID from
# the URL and validates the JSON as QuestionRequest before calling this function.
def question(project_id: str, request: QuestionRequest) -> dict[str, object]:
    """Return the established complete JSON answer contract."""

    # Question trail, step 8 of 34 call: _run_development_question is defined above in this file,
    # backend/src/archivist/api/development_routes.py.
    return _run_development_question(project_id, request)


# Question trail, step 7 of 34 (Progressive/development): Check the request, then arrange
# for the streamed-answer worker to call the development step 8 function.
async def progressive_question(
    project_id: str,
    request: QuestionRequest,
) -> StreamingResponse:
    # Preserve ordinary HTTP errors for feature and spend checks. The worker
    # repeats this preflight to close the race with another in-flight request.
    _development_rag_policy(project_id, request)
    _development_question_preflight(request, project_id=project_id)
    # Question trail, step 30 of 34 transport setup: _progressive_answer_response is defined
    # in backend/src/archivist/api/progressive_delivery.py. The callback below starts step 8.
    return _progressive_answer_response(
        # Question trail, step 8 of 34 call (worker callback): _run_development_question is defined in
        # this file, backend/src/archivist/api/development_routes.py.
        lambda progress, checked_claim, stream_milestone: _run_development_question(
            project_id,
            request,
            progress_callback=progress,
            checked_claim_callback=checked_claim,
            stream_milestone_callback=stream_milestone,
        ),
        public=False,
    )


def _archive_tool_budget_error(exc: CostLimitExceeded) -> HTTPException:
    return HTTPException(status_code=402, detail={
        "code": "cost_limit_exceeded",
        "message": "The local monthly OpenAI cost limit has been reached.",
        "budget": exc.budget,
    })


def index_entry(project_id: str, request: IndexEntryRequest) -> dict[str, object]:
    try:
        with usage_scope(project_id=project_id, enforce_budget=True):
            enforce_usage_budget()
            output, chunks, existing_index_chunks = generate_index_entry(
                project_id=project_id,
                term=request.term,
                consult_existing_index=request.consult_existing_index,
            )
        payload = source_payload(chunks)
        return {
            "entry": output,
            **payload,
            "existing_index_sources": source_payload(existing_index_chunks)["sources"],
        }
    except CostLimitExceeded as exc:
        raise _archive_tool_budget_error(exc) from exc
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Index entry failed: {exc}") from exc


def existing_index_search(
    project_id: str,
    term: Annotated[str, Query(min_length=1)],
    limit: Annotated[int, Query(ge=1, le=20)] = 8,
) -> dict[str, object]:
    try:
        chunks = search_existing_index(project_id, term, limit=limit)
        return {"results": source_payload(chunks)["sources"]}
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


def index_candidates(
    project_id: str,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> dict[str, object]:
    try:
        return {"terms": candidate_terms(project_id, limit=limit)}
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


def sources(
    project_id: str,
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
    search: Annotated[str | None, Query(max_length=200)] = None,
    document: Annotated[str | None, Query(max_length=300)] = None,
) -> dict[str, object]:
    chunks = load_project_chunks(project_id)
    reading_chunks: list[dict[str, object]] = []
    previous_document: str | None = None
    previous_end = 0
    current_chapter_title: str | None = None

    for chunk in chunks:
        reading_chunk = dict(chunk)
        document = str(chunk.get("document", ""))
        start = int(chunk.get("paragraph_start") or 1)
        end = int(chunk.get("paragraph_end") or start)

        if document != previous_document:
            current_chapter_title = str(chunk.get("chapter_title", "N/A"))
        detected_title = chapter_title_from_text(str(chunk.get("text", "")))
        if detected_title:
            current_chapter_title = detected_title
        reading_chunk["chapter_title"] = current_chapter_title or "N/A"

        if document == previous_document and start <= previous_end:
            overlap = previous_end - start + 1
            paragraphs = str(chunk.get("text", "")).split("\n\n")
            reading_chunk["text"] = "\n\n".join(paragraphs[overlap:])
            reading_chunk["paragraph_start"] = start + overlap

        if str(reading_chunk.get("text", "")).strip():
            reading_chunks.append(reading_chunk)

        previous_document = document
        previous_end = end

    documents = sorted({str(chunk.get("document", "N/A")) for chunk in reading_chunks})
    filtered_chunks = reading_chunks
    if document:
        filtered_chunks = [
            chunk for chunk in filtered_chunks if str(chunk.get("document", "")) == document
        ]
    if search and search.strip():
        needle = search.strip().casefold()
        filtered_chunks = [
            chunk
            for chunk in filtered_chunks
            if needle in str(chunk.get("text", "")).casefold()
            or needle in str(chunk.get("chapter_title", "")).casefold()
        ]

    selected = filtered_chunks[offset : offset + limit]
    return {
        "total": len(filtered_chunks),
        "sources": source_payload(selected)["sources"],
        "documents": documents,
    }


def source_file(project_id: str, file_path: str) -> FileResponse:
    root = source_dir(project_id).resolve()
    requested = (root / file_path).resolve()
    try:
        requested.relative_to(root)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Invalid source file path.") from exc
    if not requested.is_file():
        raise HTTPException(status_code=404, detail="Source file not found.")
    return FileResponse(
        requested, media_type="application/pdf" if requested.suffix.lower() == ".pdf" else None
    )


def app_shell(full_path: str) -> FileResponse:
    index_file = FRONTEND_DIST / "index.html"
    if index_file.exists():
        return FileResponse(
            index_file,
            headers={
                "Cache-Control": "no-store, max-age=0",
                "Pragma": "no-cache",
            },
        )
    raise HTTPException(status_code=404, detail="Frontend has not been built yet.")


def create_development_app() -> FastAPI:
    """Assemble local routes in their existing order, after static assets."""

    app = FastAPI(
        title="Archivist API",
        version="0.1.0",
        description="Local-first manuscript RAG and indexing API.",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    if FRONTEND_DIST.exists():
        app.mount("/assets", StaticFiles(directory=FRONTEND_DIST / "assets"), name="assets")
    app.get("/api/health")(health)
    app.get("/api/config")(app_config)
    app.get("/api/costs/summary")(cost_summary)
    app.get("/api/costs/settings")(cost_settings)
    app.put("/api/costs/settings")(update_cost_settings)
    app.get("/api/projects")(projects)
    app.get("/api/projects/{project_id}")(project)
    app.post("/api/projects")(create_project)
    app.post("/api/projects/{project_id}/embed")(embed)
    app.post("/api/projects/{project_id}/question")(question)
    app.post("/api/projects/{project_id}/question/progressive")(progressive_question)
    app.post("/api/projects/{project_id}/index/entry")(index_entry)
    app.get("/api/projects/{project_id}/index/search")(existing_index_search)
    app.get("/api/projects/{project_id}/index/candidates")(index_candidates)
    app.get("/api/projects/{project_id}/sources")(sources)
    app.get("/api/projects/{project_id}/source-file/{file_path:path}")(source_file)
    app.get("/{full_path:path}")(app_shell)
    return app
