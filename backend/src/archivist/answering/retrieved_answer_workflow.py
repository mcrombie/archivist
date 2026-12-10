"""Turn a resolved question into a current RAG answer.

Plain language:
    Find relevant passages, assemble the evidence, and return excerpts or ask a
    model to write an answer. If writing fails, return the prepared excerpts.
    When available, the verified contents also tells the writer how the book is
    organized. A narrow social-question branch replies without searching the manuscript.

Technical role:
    Coordinate retrieval-authored-v5 using the shared retrieval core, dossier,
    authoring, and reporting modules. Preserve provider deadlines, no-retry calls,
    fallbacks, source ordering, and progress callbacks. The service supplies the
    resolved turn, loaded corpus, integrity result, optional verified outline, and a
    client factory to call later. Outline-enabled authoring has its own policy identity.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from time import perf_counter_ns
from typing import Any
from dataclasses import replace
from archivist.documents.book_outline import BookOutline
from archivist.answering.book_structure_context import BookStructureSource, OUTLINE_ANSWER_POLICY_VERSION

from archivist.answering.answer_run_details import (
    _retrieval_authored_generation_trace,
    _character_conversation_generation_trace,
)
from archivist.answering.answer_progress import (
    AnswerProgressStage,
    CheckedClaimCallback,
    CheckedClaimCandidate,
    ProgressCallback,
    emit_checked_claim,
    emit_progress,
)
from archivist.modes.archivist_modes import ArchivistMode
from archivist.data_access.costs import CostLimitExceeded
from archivist.answering.authored_response import (
    AUTHORED_RESPONSE_POLICY_VERSION,
    AuthoredAnswerLengthTarget,
    AuthoredAnswerScope,
    AuthoredDisposition,
    AuthoredFailureCode,
    AuthoredResponseResult,
    AuthoredResponseStatus,
    authored_failure_code_for_exception,
    authored_answer_length_target,
    generate_authored_response,
)
from archivist.answering.character_conversation import (
    CHARACTER_CONVERSATION_POLICY_VERSION,
    CharacterConversationFailureCode,
    CharacterConversationStatus,
    deterministic_character_conversation_fallback,
    generate_character_conversation,
    is_character_conversation_question,
)
from archivist.answering.evidence_compiler import (
    compile_evidence_packet,
    render_direct_evidence_answer,
    render_evidence_card_claim,
)
from archivist.answering.evidence_dossier import RetrievalDossier, build_retrieval_dossier
from archivist.modes.perspectives import AnswerVoice, HistoriographicalLens, Worldview
from archivist.answering.provider_errors import (
    INSUFFICIENT_QUOTA_CODE,
    PROVIDER_CREDITS_EXHAUSTED_MESSAGE,
    PROVIDER_CREDITS_EXHAUSTED_STATUS,
    is_insufficient_quota_error,
)
from archivist.retrieval.query_planning import ResolvedTurn, RouteTrait, build_question_plan
from archivist.answering.rag_pipeline import AnswerModeResult, without_automatic_retries
from archivist.retrieval.retrieval import plan_context_chunks, retrieve_from_collection


AUTHORED_TOTAL_PROVIDER_DEADLINE_SECONDS = 35.0
AUTHORED_EMBEDDING_TIMEOUT_SECONDS = 8.0
AUTHORED_AUTHORING_TIMEOUT_SECONDS = 30.0
AUTHORED_MIN_AUTHORING_TIMEOUT_SECONDS = 1.0
CHARACTER_CONVERSATION_TIMEOUT_SECONDS = 12.0


def _elapsed_ms(start_ns: int) -> float:
    return round(max(0, perf_counter_ns() - start_ns) / 1_000_000, 3)


def _provider_client_with_timeout(client: object, timeout_seconds: float) -> object:
    """Derive a no-retry timeout view without constructing another SDK client."""

    with_options = getattr(client, "with_options", None)
    if callable(with_options):
        try:
            return with_options(max_retries=0, timeout=float(timeout_seconds))
        except TypeError:
            # Lightweight test doubles may implement only the retry argument.
            pass
    return without_automatic_retries(client)


def _remaining_provider_deadline_seconds(deadline_ns: int) -> float:
    return max(0.0, (deadline_ns - perf_counter_ns()) / 1_000_000_000)


# Question trail, step 16 of 34 helper: read the local plan's broad-synthesis trait.
# This selects a writing target, not a retrieval query or a guaranteed answer length.
def _authored_answer_length_target_for_plan(
    plan: object,
) -> AuthoredAnswerLengthTarget:
    traits = tuple(getattr(plan, "traits", ()) or ())
    scope = (
        AuthoredAnswerScope.BROAD
        if RouteTrait.BROAD_SYNTHESIS in traits
        else AuthoredAnswerScope.ORDINARY
    )
    return authored_answer_length_target(scope)


# Question trail, step 12 of 34: Continue from services/web_project.py with the question,
# resolved turn, and prepared materials. Coordinate the current answering workflow
# below, then return its structured result to the service.
def run_retrieved_answer(
    *,
    original_question: str,
    resolved_turn: ResolvedTurn,
    collection_handle: object,
    chunks: list[dict[str, Any]],
    corpus_trace: Mapping[str, object],
    client_factory: Callable[[], object],
    n_results: int,
    archivist_mode: ArchivistMode,
    historiographical_lens: HistoriographicalLens,
    voice: AnswerVoice,
    worldview: Worldview,
    integrity: object,
    progress_callback: ProgressCallback | None,
    checked_claim_callback: CheckedClaimCallback | None,
    book_outline: BookOutline | None = None,
) -> AnswerModeResult:
    """Retrieve a rich dossier, then answer directly or author prose once."""

    pipeline_started_ns = perf_counter_ns()
    timings: dict[str, float] = {}
    # Question trail, step 13 of 34 call: build_question_plan is defined in
    # backend/src/archivist/retrieval/query_planning.py.
    # This call supplies no planner output, so it uses local rules in steps 14-15.
    # Their returns resume here. The plan is used for length/reporting; step 17
    # searches standalone_question directly, not every facet stored in this plan.
    plan = build_question_plan(resolved_turn)
    # Question trail, step 16 of 34 resume: after planning returns, choose the length target
    # through _authored_answer_length_target_for_plan, defined above in this file.
    # Then check corpus integrity and the social-question branch before retrieval.
    answer_length_target = (
        None
        if archivist_mode is ArchivistMode.ESSENTIAL
        else _authored_answer_length_target_for_plan(plan)
    )
    if not bool(getattr(integrity, "passed", False)):
        return AnswerModeResult(
            answer=(
                "The manuscript index could not be verified against its promoted corpus "
                "snapshot. Rebuild or restore the index before asking another question."
            ),
            final_chunks=[],
            status="corpus_integrity_failed",
            plan=plan,
            evidence_decision="indeterminate",
            diagnostics={
                "rag_policy_version": AUTHORED_RESPONSE_POLICY_VERSION,
                "planner": {"status": "not_called"},
                "generation": _retrieval_authored_generation_trace(
                    mode=archivist_mode,
                    generation_called=False,
                    generation_valid=False,
                    answer_length_target=answer_length_target,
                ),
                "stage_timings_ms": {"pipeline_total": _elapsed_ms(pipeline_started_ns)},
            },
            answer_strategy_version=AUTHORED_RESPONSE_POLICY_VERSION,
        )

    # Question trail branch: a recognized social question skips manuscript steps 17-26.
    # Its separate character answer returns to the service (step 28).
    if is_character_conversation_question(original_question, archivist_mode):
        # This is a deliberately narrow non-evidentiary route. A direct social
        # question should not pay for or disclose irrelevant manuscript retrieval,
        # and its answer must not masquerade as a corpus-grounded result.
        emit_progress(progress_callback, AnswerProgressStage.GENERATING_ANSWER)
        generation_started_ns = perf_counter_ns()
        generation_called = False
        try:
            provider_client = without_automatic_retries(client_factory())
            authoring_client = _provider_client_with_timeout(
                provider_client,
                CHARACTER_CONVERSATION_TIMEOUT_SECONDS,
            )
            generation_called = True
            character = generate_character_conversation(
                authoring_client,
                question=original_question,
                mode=archivist_mode,
            )
        except CostLimitExceeded:
            raise
        except Exception:
            character = deterministic_character_conversation_fallback(
                archivist_mode,
                CharacterConversationFailureCode.PROVIDER_FAILURE,
            )
        timings["answer_generation"] = _elapsed_ms(generation_started_ns)
        generated = character.status is CharacterConversationStatus.GENERATED
        failure_code = (
            character.failure_code.value if character.failure_code is not None else None
        )
        emit_progress(progress_callback, AnswerProgressStage.VALIDATING_ANSWER)
        timings["answer_validation"] = 0.0
        timings["pipeline_total"] = _elapsed_ms(pipeline_started_ns)
        return AnswerModeResult(
            answer=character.answer,
            final_chunks=[],
            status=(
                "character_conversation"
                if generated
                else "character_conversation_fallback"
            ),
            plan=plan,
            evidence_decision="indeterminate",
            diagnostics={
                "rag_policy_version": AUTHORED_RESPONSE_POLICY_VERSION,
                "planner": {"status": "not_called"},
                "generation": _character_conversation_generation_trace(
                    mode=archivist_mode,
                    generation_called=generation_called,
                    response_valid=True,
                    fallback_code=failure_code,
                ),
                "response_route": CHARACTER_CONVERSATION_POLICY_VERSION,
                "stage_timings_ms": timings,
            },
            answer_strategy_version=AUTHORED_RESPONSE_POLICY_VERSION,
        )

    emit_progress(progress_callback, AnswerProgressStage.RETRIEVING_SOURCES)
    retrieval_started_ns = perf_counter_ns()
    provider_client = without_automatic_retries(client_factory())
    provider_deadline_ns = perf_counter_ns() + int(
        AUTHORED_TOTAL_PROVIDER_DEADLINE_SECONDS * 1_000_000_000
    )
    embedding_client = _provider_client_with_timeout(
        provider_client,
        min(
            AUTHORED_EMBEDDING_TIMEOUT_SECONDS,
            AUTHORED_TOTAL_PROVIDER_DEADLINE_SECONDS,
        ),
    )
    try:
        # Question trail, step 17 of 34 call: retrieve_from_collection is defined in
        # backend/src/archivist/retrieval/retrieval.py. Search with the resolved question.
        retrieval_results = retrieve_from_collection(
            resolved_turn.standalone_question,
            collection_handle,
            chunks,
            n_results=n_results,
            embedding_client=embedding_client,
            corpus=corpus_trace,
        )
    except CostLimitExceeded:
        raise
    except Exception as exc:
        timings["retrieval"] = _elapsed_ms(retrieval_started_ns)
        timings["pipeline_total"] = _elapsed_ms(pipeline_started_ns)
        # An exhausted OpenAI balance will not clear on retry, so say what is wrong
        # instead of inviting the reader to try again.
        credits_exhausted = is_insufficient_quota_error(exc)
        return AnswerModeResult(
            answer=(
                PROVIDER_CREDITS_EXHAUSTED_MESSAGE
                if credits_exhausted
                else (
                    "Archivist could not complete the evidence search for this question. "
                    "Please try again."
                )
            ),
            final_chunks=[],
            status=(
                PROVIDER_CREDITS_EXHAUSTED_STATUS
                if credits_exhausted
                else "retrieval_unavailable"
            ),
            plan=plan,
            evidence_decision="indeterminate",
            diagnostics={
                "rag_policy_version": AUTHORED_RESPONSE_POLICY_VERSION,
                "planner": {"status": "not_called"},
                "generation": _retrieval_authored_generation_trace(
                    mode=archivist_mode,
                    generation_called=False,
                    generation_valid=False,
                    fallback_code=(
                        INSUFFICIENT_QUOTA_CODE if credits_exhausted else "retrieval_failure"
                    ),
                    answer_length_target=answer_length_target,
                ),
                "stage_timings_ms": timings,
            },
            answer_strategy_version=AUTHORED_RESPONSE_POLICY_VERSION,
        )
    # Question trail, step 21 of 34 call: plan_context_chunks is defined in
    # backend/src/archivist/retrieval/retrieval.py. Finalize the ordered passage context.
    retrieval_outcome = plan_context_chunks(retrieval_results, chunks=chunks)
    timings["retrieval"] = _elapsed_ms(retrieval_started_ns)

    emit_progress(progress_callback, AnswerProgressStage.CHECKING_EVIDENCE)
    compilation_started_ns = perf_counter_ns()
    # Question trail, step 22 of 34 call: build_retrieval_dossier is defined in
    # backend/src/archivist/answering/evidence_dossier.py. Package selected evidence within limits.
    dossier: RetrievalDossier = build_retrieval_dossier(
        resolved_turn.standalone_question,
        retrieval_outcome.final_chunks,
        retrieval_query=resolved_turn.standalone_question,
    )
    # Question trail, step 22: the verified outline travels beside ranked passages.
    # It consumes no retrieval slot and never enters the direct-excerpt fallback.
    if book_outline is not None and archivist_mode is not ArchivistMode.ESSENTIAL:
        dossier = replace(
            dossier,
            book_structure=BookStructureSource(book_outline, len(dossier.units) + 1),
        )
    finalized_by_id = {
        str(chunk.get("chunk_id") or ""): dict(chunk)
        for chunk in retrieval_outcome.final_chunks
    }
    dossier_chunks: list[dict[str, Any]] = []
    for unit in dossier.units:
        chunk = dict(finalized_by_id[unit.chunk_id])
        chunk["text"] = unit.text
        chunk["paragraph_start"] = unit.source.paragraph_start
        chunk["paragraph_end"] = unit.source.paragraph_end
        dossier_chunks.append(chunk)
    # Question trail, step 23 of 34 call: compile_evidence_packet is defined in
    # backend/src/archivist/answering/evidence_compiler.py. Prepare direct cited excerpts.
    packet = compile_evidence_packet(
        resolved_turn.standalone_question,
        dossier_chunks,
    )
    # Question trail, step 23 of 34 call: render_direct_evidence_answer is defined in
    # backend/src/archivist/answering/evidence_compiler.py. Keep this answer for Essential/fallback.
    direct = render_direct_evidence_answer(packet)
    timings["evidence_gate"] = _elapsed_ms(compilation_started_ns)
    compiler_diagnostics = {
        **dossier.diagnostics,
        "direct_evidence": packet.diagnostics,
        "retrieval": {
            "retrieval_kind": "hybrid_bm25_rrf",
            "finalized_chunk_count": len(retrieval_outcome.final_chunks),
            "dossier_chunk_count": len(dossier_chunks),
        },
    }

    emit_progress(progress_callback, AnswerProgressStage.PREPARING_CONTEXT)

    # Question trail branch: no evidence or Essential skips authoring steps 24-26,
    # uses the direct result, and rejoins at step 27. Generated modes continue below.
    if not dossier.units and dossier.book_structure is None:
        generation = _retrieval_authored_generation_trace(
            mode=archivist_mode,
            generation_called=False,
            generation_valid=False,
            answer_length_target=answer_length_target,
        )
        answer = direct.answer
        status = "retrieval_authored_direct"
        evidence_decision = "indeterminate"
    elif archivist_mode is ArchivistMode.ESSENTIAL:
        # Progressive delivery treats these locally assembled excerpts as
        # checked answer content, so announce the assembly phase before any
        # claim frame. No prose-generation provider call is made.
        emit_progress(progress_callback, AnswerProgressStage.GENERATING_ANSWER)
        for card in packet.cards:
            emit_checked_claim(
                checked_claim_callback,
                CheckedClaimCandidate(
                    paragraph=card.source_number,
                    text=render_evidence_card_claim(card),
                    source_chunks=packet.source_chunks,
                    audit_chunks=packet.source_chunks,
                ),
            )
        generation = _retrieval_authored_generation_trace(
            mode=archivist_mode,
            generation_called=False,
            generation_valid=True,
            answer_length_target=answer_length_target,
        )
        answer = direct.answer
        status = "retrieval_authored_direct"
        evidence_decision = "direct_answer" if packet.cards else "indeterminate"
    else:
        emit_progress(progress_callback, AnswerProgressStage.GENERATING_ANSWER)
        generation_started_ns = perf_counter_ns()
        remaining_provider_seconds = _remaining_provider_deadline_seconds(
            provider_deadline_ns
        )
        generation_attempted = (
            remaining_provider_seconds >= AUTHORED_MIN_AUTHORING_TIMEOUT_SECONDS
        )
        if not generation_attempted:
            authored = AuthoredResponseResult(
                status=AuthoredResponseStatus.FALLBACK_REQUIRED,
                mode=archivist_mode,
                answer=None,
                disposition=None,
                paragraphs=(),
                follow_up_questions=(),
                used_unit_ids=(),
                used_source_numbers=(),
                failure_code=AuthoredFailureCode.REQUEST_TIMEOUT,
            )
        else:
            authoring_client = _provider_client_with_timeout(
                provider_client,
                min(
                    AUTHORED_AUTHORING_TIMEOUT_SECONDS,
                    remaining_provider_seconds,
                ),
            )
            try:
                # Question trail, step 24 of 34 call: generate_authored_response is defined in
                # backend/src/archivist/answering/authored_response.py. Prepare one writing attempt.
                authored = generate_authored_response(
                    authoring_client,
                    question=original_question,
                    resolved_turn=resolved_turn,
                    dossier=dossier,
                    mode=archivist_mode,
                    historiographical_lens=historiographical_lens,
                    voice=voice,
                    worldview=worldview,
                    answer_length_target=answer_length_target,
                )
            except CostLimitExceeded:
                raise
            except Exception as exc:
                authored = AuthoredResponseResult(
                    status=AuthoredResponseStatus.FALLBACK_REQUIRED,
                    mode=archivist_mode,
                    answer=None,
                    disposition=None,
                    paragraphs=(),
                    follow_up_questions=(),
                    used_unit_ids=(),
                    used_source_numbers=(),
                    failure_code=authored_failure_code_for_exception(exc),
                )
        timings["answer_generation"] = _elapsed_ms(generation_started_ns)
        # Question trail, step 27 of 34 resume: choose the accepted authored answer or the
        # direct answer from step 23. The response status records when fallback was needed.
        generated = (
            authored.status is AuthoredResponseStatus.GENERATED
            and authored.answer is not None
        )
        authored_content_outcome = {
            AuthoredDisposition.ANSWERED: "valid_complete",
            AuthoredDisposition.PARTIAL: "valid_partial",
            AuthoredDisposition.INSUFFICIENT: "insufficient_evidence",
        }.get(authored.disposition)
        generation = _retrieval_authored_generation_trace(
            mode=archivist_mode,
            generation_called=generation_attempted,
            generation_valid=generated,
            historiographical_lens=historiographical_lens,
            voice=voice,
            worldview=worldview,
            fallback_code=(
                authored.failure_code.value if authored.failure_code is not None else None
            ),
            content_outcome=authored_content_outcome,
            answer_length_target=answer_length_target,
            with_book_structure=dossier.book_structure is not None,
        )
        answer = authored.answer if generated else direct.answer
        status = "retrieval_authored" if generated else "retrieval_authored_fallback"
        evidence_decision = (
            {
                AuthoredDisposition.ANSWERED: "direct_answer",
                AuthoredDisposition.PARTIAL: "partial_answer",
                # These are model-authored dispositions after retrieval, not
                # evidence-gate certifications that the corpus lacks an answer.
                AuthoredDisposition.INSUFFICIENT: "indeterminate",
                AuthoredDisposition.PERSONA_REFUSAL: "indeterminate",
            }.get(authored.disposition, "indeterminate")
            if generated
            else ("direct_answer" if packet.cards else "indeterminate")
        )

    # Question trail, step 27 of 34 join: keep answer text and source ordering from the same
    # path, then return AnswerModeResult to answer_project_question_result (step 28).
    # AnswerModeResult is defined in backend/src/archivist/answering/rag_pipeline.py;
    # using that shared result type does not execute the historical pipeline in that file.
    returned_chunks = (
        dossier_chunks
        if status == "retrieval_authored"
        else list(packet.source_chunks)
    )

    # Validation for authored prose already happened at step 26. This is a progress
    # notification, not another model call or a second validation pass.
    emit_progress(progress_callback, AnswerProgressStage.VALIDATING_ANSWER)
    timings["answer_validation"] = 0.0
    timings["pipeline_total"] = _elapsed_ms(pipeline_started_ns)
    policy_version = (
        OUTLINE_ANSWER_POLICY_VERSION if dossier.book_structure else AUTHORED_RESPONSE_POLICY_VERSION
    )
    return AnswerModeResult(
        answer=answer,
        final_chunks=returned_chunks,
        status=status,
        plan=plan,
        evidence_decision=evidence_decision,
        diagnostics={
            "rag_policy_version": policy_version,
            "planner": {"status": "not_called"},
            "generation": generation,
            "evidence_compiler": compiler_diagnostics,
            "stage_timings_ms": timings,
        },
        answer_strategy_version=policy_version,
        structure_sources=(
            (dossier.book_structure,)
            if (
                status == "retrieval_authored"
                and dossier.book_structure
                and dossier.book_structure.unit_id in authored.used_unit_ids
            )
            else ()
        ),
    )
