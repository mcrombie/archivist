"""Describe how one answer was produced.

Plain language:
    Build the details used to investigate an answer: whether a model was called,
    whether a fallback was used, and which settings applied. Include records for
    help and prepared answers that do not need a model call.

Technical role:
    Build the existing generation diagnostic dictionaries from supplied outcomes
    and shared prompt/schema metadata. Preserve status fields, fingerprints, and
    answer-length metadata. The caller selects the strategy and supplies validation
    results; these helpers neither call a provider nor assess historical accuracy.
"""

from __future__ import annotations

import hashlib
import json

from archivist.answering.authored_response import (
    AUTHORED_ANSWER_LENGTH_POLICY_VERSION,
    AUTHORED_RESPONSE_POLICY_VERSION,
    AUTHORED_RESPONSE_SETTINGS,
    AuthoredAnswerLengthTarget,
    AuthoredResponse,
    OutlineAuthoredResponse,
    authored_response_prompt_metadata,
)
from archivist.answering.character_conversation import (
    CHARACTER_CONVERSATION_POLICY_VERSION,
    CHARACTER_CONVERSATION_RENDERER_VERSION,
    CHARACTER_CONVERSATION_SETTINGS,
    character_conversation_prompt_metadata,
)
from archivist.answering.prepared_answers import PREPARED_ANSWER_POLICY_VERSION
from archivist.answering.product_help import PRODUCT_HELP_POLICY_VERSION, PRODUCT_HELP_RENDERER_VERSION
from archivist.answering.provider_errors import INSUFFICIENT_QUOTA_CODE
from archivist.answering.book_structure_context import OUTLINE_ANSWER_POLICY_VERSION
from archivist.modes.archivist_modes import ArchivistMode
from archivist.modes.perspectives import AnswerVoice, HistoriographicalLens, Worldview


def _retrieval_authored_generation_trace(
    *,
    mode: ArchivistMode,
    generation_called: bool,
    generation_valid: bool,
    historiographical_lens: HistoriographicalLens | None = None,
    voice: AnswerVoice | None = None,
    worldview: Worldview | None = None,
    fallback_code: str | None = None,
    content_outcome: str | None = None,
    answer_length_target: AuthoredAnswerLengthTarget | None = None,
    with_book_structure: bool = False,
) -> dict[str, object]:
    length_trace: dict[str, object] = {
        "answer_length_policy_version": (
            AUTHORED_ANSWER_LENGTH_POLICY_VERSION
            if answer_length_target is not None
            else "not-applicable"
        ),
        "answer_length_profile": (
            answer_length_target.scope.value
            if answer_length_target is not None
            else "not-applicable"
        ),
        "answer_length_rationale_code": (
            answer_length_target.rationale_code
            if answer_length_target is not None
            else "not-applicable"
        ),
        "target_answer_tokens_minimum": (
            answer_length_target.target_output_token_minimum
            if answer_length_target is not None
            else None
        ),
        "target_answer_tokens_maximum": (
            answer_length_target.target_output_token_maximum
            if answer_length_target is not None
            else None
        ),
        "requested_max_output_tokens": (
            answer_length_target.max_output_tokens
            if answer_length_target is not None
            else None
        ),
    }
    if not generation_called:
        failed_before_call = fallback_code is not None
        return {
            "status": (
                "retrieval_failed"
                if fallback_code in {"retrieval_failure", INSUFFICIENT_QUOTA_CODE}
                else ("fallback_to_direct_evidence" if failed_before_call else "not_called")
            ),
            "validation_result": (
                "invalid"
                if failed_before_call
                else ("valid" if generation_valid else "not_run")
            ),
            "error_code": fallback_code,
            "content_outcome": (
                None
                if failed_before_call
                else ("valid_partial" if generation_valid else "insufficient_evidence")
            ),
            "repair_applied": False,
            "repair_codes": [],
            "prompt_version": "not-applicable",
            "normalizer_version": (
                OUTLINE_ANSWER_POLICY_VERSION if with_book_structure else AUTHORED_RESPONSE_POLICY_VERSION
            ),
            "instructions_sha256": "not-applicable",
            "schema_sha256": "not-applicable",
            "generator_model": "not-applicable",
            "generator_reasoning_effort": "not-applicable",
            "generator_verbosity": "not-applicable",
            "structured_generation_called": False,
            "fallback_code": fallback_code,
            **length_trace,
        }

    metadata = authored_response_prompt_metadata(
        mode,
        historiographical_lens=historiographical_lens,
        voice=voice,
        worldview=worldview,
        with_book_structure=with_book_structure,
    )
    schema_sha256 = hashlib.sha256(
        json.dumps(
            (OutlineAuthoredResponse if with_book_structure else AuthoredResponse).model_json_schema(),
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
    ).hexdigest()
    return {
        "status": "generated" if generation_valid else "fallback_to_direct_evidence",
        "validation_result": "valid" if generation_valid else "invalid",
        "error_code": (None if generation_valid else (fallback_code or "invalid_response")),
        "content_outcome": content_outcome if generation_valid else None,
        "repair_applied": False,
        "repair_codes": [],
        "prompt_version": metadata["authored_response_renderer_version"],
        "normalizer_version": OUTLINE_ANSWER_POLICY_VERSION if with_book_structure else AUTHORED_RESPONSE_POLICY_VERSION,
        "instructions_sha256": metadata["authored_response_prompt_sha256"],
        "schema_sha256": schema_sha256,
        "generator_model": AUTHORED_RESPONSE_SETTINGS.model,
        "generator_reasoning_effort": AUTHORED_RESPONSE_SETTINGS.reasoning_effort,
        "generator_verbosity": AUTHORED_RESPONSE_SETTINGS.verbosity,
        "structured_generation_called": True,
        "fallback_code": fallback_code,
        **length_trace,
    }


def _character_conversation_generation_trace(
    *,
    mode: ArchivistMode,
    generation_called: bool,
    response_valid: bool,
    fallback_code: str | None = None,
) -> dict[str, object]:
    """Bind the compact social-turn prompt without pretending retrieval ran."""

    metadata = character_conversation_prompt_metadata(mode)
    return {
        "status": "generated" if fallback_code is None else "local_character_fallback",
        # Both branches return an application-validated character reply. A
        # provider/schema failure is preserved as fallback_code, but must not
        # falsely mark the deterministic local response itself invalid.
        "validation_result": "valid" if response_valid else "invalid",
        "error_code": None if response_valid else (fallback_code or "invalid_response"),
        "content_outcome": "valid_complete" if response_valid else None,
        "repair_applied": False,
        "repair_codes": [],
        "prompt_version": CHARACTER_CONVERSATION_RENDERER_VERSION,
        "normalizer_version": CHARACTER_CONVERSATION_POLICY_VERSION,
        "instructions_sha256": metadata["character_conversation_prompt_sha256"],
        "schema_sha256": metadata["character_conversation_schema_sha256"],
        "generator_model": (
            CHARACTER_CONVERSATION_SETTINGS.model if generation_called else "not-applicable"
        ),
        "generator_reasoning_effort": (
            CHARACTER_CONVERSATION_SETTINGS.reasoning_effort
            if generation_called
            else "not-applicable"
        ),
        "generator_verbosity": (
            CHARACTER_CONVERSATION_SETTINGS.verbosity
            if generation_called
            else "not-applicable"
        ),
        "structured_generation_called": generation_called,
        "fallback_code": fallback_code,
    }


def _product_help_generation_trace() -> dict[str, object]:
    """Describe an application-owned help answer without implying a model call."""

    return {
        "status": "application_owned",
        "validation_result": "valid",
        "error_code": None,
        "content_outcome": "valid_complete",
        "repair_applied": False,
        "repair_codes": [],
        "prompt_version": PRODUCT_HELP_RENDERER_VERSION,
        "normalizer_version": PRODUCT_HELP_POLICY_VERSION,
        "instructions_sha256": "not-applicable",
        "schema_sha256": "not-applicable",
        "generator_model": "not-applicable",
        "generator_reasoning_effort": "not-applicable",
        "generator_verbosity": "not-applicable",
        "structured_generation_called": False,
        "fallback_code": None,
    }


def _prepared_answer_generation_trace() -> dict[str, object]:
    """Describe a prepared, cited answer without implying a model call."""

    trace = _product_help_generation_trace()
    trace.update(
        {
            "prompt_version": PREPARED_ANSWER_POLICY_VERSION,
            "normalizer_version": PREPARED_ANSWER_POLICY_VERSION,
        }
    )
    return trace
