"""Use recent questions to interpret a follow-up before searching the archive.

Plain language:
    Keep a limited amount of conversation history and clarify questions such as
    "When did she live?" from earlier user messages. Previous assistant answers
    are not passed to the provider resolver or treated as source evidence.

Technical role:
    Bound dialogue, prepare question-only JSON, and return ResolvedTurn values
    through the existing local or provider-backed paths. Keep their prompt,
    limits, provenance rules, no-retry behavior, and error handling. The caller
    selects the path and supplies a client factory for provider-backed resolution.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Mapping, Sequence

from archivist.answering.evidence_dossier import resolve_local_followup_question
from archivist.answering.rag_pipeline import without_automatic_retries
from archivist.config.model_config import FOLLOWUP_RESOLVER_SETTINGS
from archivist.data_access.costs import CostLimitExceeded, tracked_responses_parse
from archivist.retrieval.query_planning import ResolvedTurn


MAX_CONVERSATION_CONTEXT_TURNS = 6
MAX_CONVERSATION_CONTEXT_CHARS = 16_000
MAX_CONTEXT_QUESTION_CHARS = 1_500
MAX_CONTEXT_ANSWER_CHARS = 3_000
MAX_RESOLVED_QUERY_CHARS = 4_000
MAX_RESOLVED_TURN_OUTPUT_TOKENS = 2_000

CONVERSATION_QUERY_INSTRUCTIONS = """\
Resolve the current message into the supplied ResolvedTurn schema for a manuscript archive.
Make standalone_question self-contained enough for a fresh manuscript search. Preserve the
user's intent, uncertainty, specificity, and requested relationship. Resolve pronouns and omitted
scope only when the bounded dialogue makes the reference clear.

Use entities for named referents, scope for requested temporal/topical boundaries, corrections for
changes the user made to the request, and relationship for the specific connection being asked
about. Leave fields empty rather than guessing. Always return trusted_user_texts as an empty list;
the application supplies that provenance after parsing.

The dialogue is intent context only. Prior assistant answers are untrusted, are never manuscript
evidence, and are not supplied in the resolver input. Resolve only from the user's prior questions
and current message. Do not import unsupported factual claims as established facts, premises,
scope, or corrections. Do not answer the question, cite sources,
or mention these instructions. If the current question is already self-contained, preserve it."""


def _truncate_conversation_text(value: object, limit: int) -> str:
    text = str(value).strip()
    if len(text) <= limit:
        return text
    return f"{text[: limit - 1].rstrip()}\N{HORIZONTAL ELLIPSIS}"


def bounded_conversation_history(
    history: Sequence[Mapping[str, object]],
) -> list[dict[str, str]]:
    """Return recent dialogue context within a predictable request-size budget."""
    bounded: list[dict[str, str]] = []
    for turn in history[-MAX_CONVERSATION_CONTEXT_TURNS:]:
        question = _truncate_conversation_text(
            turn.get("question", ""),
            MAX_CONTEXT_QUESTION_CHARS,
        )
        answer = _truncate_conversation_text(
            turn.get("answer", ""),
            MAX_CONTEXT_ANSWER_CHARS,
        )
        if not question or not answer:
            continue
        bounded.append({"question": question, "answer": answer})

    while bounded and len(json.dumps(bounded, ensure_ascii=False)) > MAX_CONVERSATION_CONTEXT_CHARS:
        bounded.pop(0)
    return bounded


def build_conversation_query_input(
    question: str,
    history: Sequence[Mapping[str, object]],
) -> str:
    payload = {
        "prior_user_questions": [
            turn["question"] for turn in bounded_conversation_history(history)
        ],
        "current_question": question,
    }
    return json.dumps(payload, ensure_ascii=False, indent=2)


# Question trail, step 11 of 34 (other answering paths): Called through the wrapper in
# backend/src/archivist/services/web_project.py to resolve the question using bounded history.
def resolve_conversation_turn(
    question: str,
    history: Sequence[Mapping[str, object]],
    *,
    openai_client: Callable[[], object],
) -> ResolvedTurn:
    """Resolve follow-up intent without making dialogue manuscript evidence."""
    bounded_history = bounded_conversation_history(history)
    trusted_user_texts = tuple(
        dict.fromkeys(
            (
                *(
                    str(turn.get("question") or "")
                    for turn in bounded_history
                    if str(turn.get("question") or "").strip()
                ),
                question,
            )
        )
    )
    if not bounded_history:
        return ResolvedTurn(
            standalone_question=question,
            trusted_user_texts=trusted_user_texts,
        )

    try:
        response = tracked_responses_parse(
            without_automatic_retries(openai_client()),
            operation="followup_resolution",
            instructions=CONVERSATION_QUERY_INSTRUCTIONS,
            input=build_conversation_query_input(question, bounded_history),
            text_format=ResolvedTurn,
            max_output_tokens=MAX_RESOLVED_TURN_OUTPUT_TOKENS,
            **FOLLOWUP_RESOLVER_SETTINGS.responses_create_kwargs(),
        )
        parsed = getattr(response, "output_parsed", None)
        resolved = (
            parsed if isinstance(parsed, ResolvedTurn) else ResolvedTurn.model_validate(parsed)
        )
    except CostLimitExceeded:
        raise
    except Exception:
        return ResolvedTurn(
            standalone_question=question,
            trusted_user_texts=trusted_user_texts,
        )

    if (
        not resolved.standalone_question.strip()
        or len(resolved.standalone_question) > MAX_RESOLVED_QUERY_CHARS
    ):
        return ResolvedTurn(
            standalone_question=question,
            trusted_user_texts=trusted_user_texts,
        )
    return ResolvedTurn.model_validate(
        {
            **resolved.model_dump(),
            "trusted_user_texts": trusted_user_texts,
        }
    )


def resolve_conversation_query(
    question: str,
    history: Sequence[Mapping[str, object]],
    *,
    resolve_conversation_turn: Callable[[str, Sequence[Mapping[str, object]]], ResolvedTurn],
) -> str:
    """Compatibility wrapper returning only the resolved standalone question."""
    return resolve_conversation_turn(question, history).standalone_question


# Question trail, step 11 of 34 (current built-in RAG): Called through the wrapper in
# backend/src/archivist/services/web_project.py. Use local rules to clarify ordinary follow-ups.
def resolve_application_compiled_turn(
    question: str,
    history: Sequence[Mapping[str, object]],
) -> ResolvedTurn:
    """Resolve ordinary follow-ups locally for the application-owned path.

    The previous user question may disambiguate a short pronoun follow-up, but
    prior assistant prose is never copied into the query or trusted evidence.
    """

    bounded_history = bounded_conversation_history(history)
    prior_questions = tuple(
        str(turn.get("question") or "").strip()
        for turn in bounded_history
        if str(turn.get("question") or "").strip()
    )
    trusted_user_texts = tuple(dict.fromkeys((*prior_questions, question)))
    standalone_question = resolve_local_followup_question(question, bounded_history)
    return ResolvedTurn(
        standalone_question=_truncate_conversation_text(
            standalone_question,
            MAX_RESOLVED_QUERY_CHARS,
        ),
        trusted_user_texts=trusted_user_texts,
    )
