"""Keep answer-option rules consistent across local and public requests.

Plain language:
    Describe available answer features, recognize requests that need no model
    call, and attach the right mode information to a response. Both interfaces
    use these same rules when deciding how to handle an accepted question.

Technical role:
    Own the shared request predicates, feature flags, mode metadata, and
    full-context availability check. This module registers no routes and does
    not choose the server exposure profile or perform answering work.
"""

from __future__ import annotations

from fastapi import HTTPException

from archivist.answering.authored_response import authored_response_prompt_metadata
from archivist.answering.character_conversation import character_conversation_prompt_metadata
from archivist.answering.prepared_answers import PREPARED_ANSWER_STATUS, prepared_answer_for
from archivist.answering.product_help import is_product_help_question
from archivist.answering.manuscript_structure import (
    MANUSCRIPT_STRUCTURE_STATUSES,
    is_chapter_count_question,
)
from archivist.answering.rag_pipeline import AnswerStrategy
from archivist.answering.book_structure_context import OUTLINE_ANSWER_POLICY_VERSION
from archivist.api.request_models import (
    _APPLICATION_COMPILED_MODES,
    DevelopmentRagPolicyVersion,
    PublicQuestionRequest,
    QuestionRequest,
)
from archivist.config.exposure_profile import ExposureProfile, ExposureSettings
from archivist.modes.archivist_modes import ArchivistMode, archivist_mode_metadata
from archivist.modes.perspectives import AnswerVoice, HistoriographicalLens, Worldview


def _uses_application_compiled_answer(
    *,
    archivist_mode: ArchivistMode,
    answer_strategy: AnswerStrategy,
    legacy_perspective: bool = False,
    rag_policy_version: DevelopmentRagPolicyVersion | None = None,
) -> bool:
    """Select the product compiler without changing legacy or full-book routes."""

    return (
        answer_strategy is AnswerStrategy.RAG
        and archivist_mode in _APPLICATION_COMPILED_MODES
        and not legacy_perspective
        and rag_policy_version is None
    )


def _is_application_product_help_request(
    request: QuestionRequest | PublicQuestionRequest,
    *,
    project_id: str = "current",
) -> bool:
    """Identify the provider-free product-help route before spend gates."""

    return (
        project_id == "current"
        and is_product_help_question(request.question, has_history=bool(request.history))
        and _uses_application_compiled_answer(
            archivist_mode=request.archivist_mode,
            answer_strategy=request.answer_strategy,
            legacy_perspective=getattr(request, "perspective", None) is not None,
            rag_policy_version=getattr(request, "rag_policy_version", None),
        )
    )


def _is_application_prepared_answer_request(
    request: QuestionRequest | PublicQuestionRequest,
    *,
    project_id: str = "current",
) -> bool:
    """Identify a prepared, cited answer that needs no retrieval or provider call."""

    return (
        project_id == "current"
        and _uses_application_compiled_answer(
            archivist_mode=request.archivist_mode,
            answer_strategy=request.answer_strategy,
            legacy_perspective=getattr(request, "perspective", None) is not None,
            rag_policy_version=getattr(request, "rag_policy_version", None),
        )
        and prepared_answer_for(
            request.question,
            archivist_mode=request.archivist_mode,
            historiographical_lens=request.historiographical_lens,
            voice=request.voice,
            worldview=request.worldview,
        )
        is not None
    )


def _is_provider_free_request(
    request: QuestionRequest | PublicQuestionRequest,
    *,
    project_id: str = "current",
) -> bool:
    """Recognized local answers skip spend gates, including unavailable inventory answers."""

    structure_request = (
        project_id == "current"
        and _uses_application_compiled_answer(
            archivist_mode=request.archivist_mode,
            answer_strategy=request.answer_strategy,
            legacy_perspective=getattr(request, "perspective", None) is not None,
            rag_policy_version=getattr(request, "rag_policy_version", None),
        )
        and is_chapter_count_question(request.question, has_history=bool(request.history))
    )
    return structure_request or _is_application_product_help_request(
        request,
        project_id=project_id,
    ) or _is_application_prepared_answer_request(request, project_id=project_id)


def _answer_mode_metadata(
    *,
    archivist_mode: ArchivistMode,
    historiographical_lens: HistoriographicalLens,
    voice: AnswerVoice,
    worldview: Worldview,
    application_compiled: bool,
    answer_status: str | None = None,
    answer_strategy_version: str | None = None,
) -> dict[str, object]:
    """Bind compatibility metadata to the exact authored prompt in use."""

    metadata = dict(archivist_mode_metadata(archivist_mode))
    if application_compiled and answer_status in {
        "product_help", PREPARED_ANSWER_STATUS, *MANUSCRIPT_STRUCTURE_STATUSES,
        "corpus_integrity_failed",
    }:
        metadata.update(
            {
                "prose_renderer_version": None,
                "prose_renderer_prompt_sha256": None,
                "prose_renderer_mode_instruction_sha256": None,
                "prose_renderer_influence_prompt_sha256": None,
            }
        )
    elif application_compiled and answer_status in {
        "character_conversation",
        "character_conversation_fallback",
    }:
        character_metadata = character_conversation_prompt_metadata(archivist_mode)
        metadata.update(
            {
                "prose_renderer_version": character_metadata[
                    "character_conversation_renderer_version"
                ],
                "prose_renderer_prompt_sha256": character_metadata[
                    "character_conversation_prompt_sha256"
                ],
                "prose_renderer_mode_instruction_sha256": character_metadata[
                    "character_conversation_mode_instruction_sha256"
                ],
                # The compact social prompt uses its own fictional-character
                # brief and does not claim that the historical influence file
                # was included in this call.
                "prose_renderer_influence_prompt_sha256": None,
            }
        )
    elif application_compiled and archivist_mode is not ArchivistMode.ESSENTIAL:
        authored_metadata = authored_response_prompt_metadata(
            archivist_mode,
            historiographical_lens=historiographical_lens,
            voice=voice,
            worldview=worldview,
            with_book_structure=answer_strategy_version == OUTLINE_ANSWER_POLICY_VERSION,
        )
        metadata.update(
            {
                # Preserve the established API field names while fingerprinting
                # the actual one-call authored-response prompt, not the retired
                # cue renderer.
                "prose_renderer_version": authored_metadata[
                    "authored_response_renderer_version"
                ],
                "prose_renderer_prompt_sha256": authored_metadata[
                    "authored_response_prompt_sha256"
                ],
                "prose_renderer_mode_instruction_sha256": authored_metadata[
                    "authored_response_mode_instruction_sha256"
                ],
                "prose_renderer_influence_prompt_sha256": authored_metadata[
                    "authored_response_influence_prompt_sha256"
                ],
            }
        )
    else:
        metadata.update(
            {
                "prose_renderer_version": None,
                "prose_renderer_prompt_sha256": None,
                "prose_renderer_mode_instruction_sha256": None,
                "prose_renderer_influence_prompt_sha256": None,
            }
        )
    return metadata


def _feature_flags(
    profile: ExposureProfile,
    settings: ExposureSettings | None = None,
) -> dict[str, bool]:
    public = profile is ExposureProfile.PUBLIC_DEMO
    return {
        "cost_ledger": not public,
        # Every answer reports its own estimated cost. The public demo shows readers
        # only those per-answer figures, never the ledger's totals or budget.
        "conversation_costs": True,
        "full_source_text": not public,
        "local_tools": not public,
        "public_page_locators": public,
        "progressive_answers": True,
        # The compact-schema experiment remains callable by an explicit local
        # development request, but it is no longer a reader-facing product
        # option now that the application-owned evidence compiler is active.
        "experimental_compact_rag": False,
        # Lets a client hide an option it cannot use. This is presentation only:
        # the server still rejects an explicit request for a disabled strategy,
        # because a stale or modified client must not be able to spend on one.
        "full_context_answers": bool(settings is not None and settings.full_context_available),
    }


def _require_full_context_available(
    settings: ExposureSettings,
    answer_strategy: AnswerStrategy,
) -> None:
    """Reject a disabled strategy outright rather than quietly answering another way.

    A silent downgrade to retrieval would be indistinguishable from a successful
    full-context answer, hiding both the cost difference and any disagreement
    between the two strategies - which is the comparison this feature exists for.
    """

    if answer_strategy is not AnswerStrategy.FULL_CONTEXT:
        return
    if settings.full_context_available:
        return
    raise HTTPException(
        status_code=422,
        detail={
            "code": "full_context_disabled",
            "message": "Full-context answers are not enabled on this server.",
            "requested_strategy": answer_strategy.value,
        },
    )
