"""Keep follow-up interpretation stable while conversation helpers move.

Plain language:
    Check how earlier messages help explain a new question, how much history is
    kept, and what happens when interpretation fails. All dialogue is invented.

Technical role:
    Exercise the existing service entry points with local resolver code and fake
    provider clients. Preserve request limits, user-text provenance, no-retry
    behavior, and cost-error propagation without making network calls.
"""

import copy
import json
from types import SimpleNamespace

import pytest

from archivist.config.model_config import FOLLOWUP_RESOLVER_SETTINGS
from archivist.data_access.costs import CostLimitExceeded
from archivist.retrieval.query_planning import ResolvedTurn
from archivist.services import web_project


@pytest.fixture(autouse=True)
def reject_unexpected_provider_clients(monkeypatch):
    def unexpected_client():
        pytest.fail("This test must use a fake client or stay entirely local.")

    monkeypatch.setattr(web_project, "openai_client", unexpected_client)


def install_fake_resolver(monkeypatch, *, parsed=None, failure=None):
    captured = {"factory_calls": 0, "options": [], "requests": []}

    def parse(**request):
        captured["requests"].append(request)
        if failure is not None:
            raise failure
        return SimpleNamespace(output_parsed=parsed)

    class FakeClient:
        responses = SimpleNamespace(parse=parse)

        def with_options(self, **options):
            captured["options"].append(options)
            return self

    def client_factory():
        captured["factory_calls"] += 1
        return FakeClient()

    monkeypatch.setattr(web_project, "openai_client", client_factory)
    return captured


@pytest.mark.parametrize(("value", "limit", "expected"), [
    ("  abc  ", 3, "abc"),
    ("abcdef", 4, "abc…"),
    ("abc   def", 6, "abc…"),
    ("éclair", 4, "écl…"),
    (42, 10, "42"),
])
def test_text_limits_keep_existing_trimming_and_ellipsis(value, limit, expected):
    assert web_project._truncate_conversation_text(value, limit) == expected


def test_history_uses_last_six_candidates_without_refilling_incomplete_turns():
    history = [
        {"question": f"Question {n}", "answer": f"Answer {n}", "extra": "ignored"}
        for n in range(8)
    ]
    history[2]["answer"] = "   "
    history[5]["question"] = "   "
    original = copy.deepcopy(history)
    assert web_project.bounded_conversation_history(history) == [
        {"question": "Question 3", "answer": "Answer 3"},
        {"question": "Question 4", "answer": "Answer 4"},
        {"question": "Question 6", "answer": "Answer 6"},
        {"question": "Question 7", "answer": "Answer 7"},
    ]
    assert history == original


def test_individual_history_limits_and_total_json_budget_remove_oldest_turns():
    history = [
        {"question": str(n) + "q" * 1_500, "answer": "a" * 3_001}
        for n in range(6)
    ]
    bounded = web_project.bounded_conversation_history(history)
    assert [turn["question"][0] for turn in bounded] == ["3", "4", "5"]
    assert all(turn["question"] == str(n) + "q" * 1_498 + "…"
               for n, turn in zip([3, 4, 5], bounded))
    assert all(turn["answer"] == "a" * 2_999 + "…" for turn in bounded)
    assert len(json.dumps(bounded, ensure_ascii=False)) <= 16_000


def test_history_budget_counts_unicode_characters_without_ascii_expansion():
    history = [{"question": f"Question {n} " + "é" * 800, "answer": "é" * 800} for n in range(6)]
    assert web_project.bounded_conversation_history(history) == history
    assert len(json.dumps(history, ensure_ascii=False)) < 16_000
    assert len(json.dumps(history, ensure_ascii=True)) > 16_000


def test_resolver_input_contains_only_questions_and_keeps_current_text():
    payload = web_project.build_conversation_query_input(
        "  What happened next?  ",
        [{"question": "  Who was Clara Mercer?  ", "answer": "UNTRUSTED_PRIOR_ANSWER"}],
    )
    assert payload == json.dumps({
        "prior_user_questions": ["Who was Clara Mercer?"],
        "current_question": "  What happened next?  ",
    }, ensure_ascii=False, indent=2)
    assert "UNTRUSTED_PRIOR_ANSWER" not in payload


@pytest.mark.parametrize("history", [
    [],
    [{"question": "   ", "answer": "An invented answer."}],
    [{"question": "An invented question?", "answer": ""}],
])
def test_unusable_history_returns_original_question_without_creating_a_client(history):
    turn = web_project.resolve_conversation_turn("What happened?", history)
    assert turn == ResolvedTurn(
        standalone_question="What happened?", trusted_user_texts=("What happened?",)
    )
    assert web_project.resolve_conversation_query("What happened?", history) == "What happened?"


@pytest.mark.parametrize("representation", ["model", "dictionary"])
def test_provider_request_keeps_settings_and_overwrites_model_supplied_provenance(
    monkeypatch, representation
):
    resolved = ResolvedTurn(
        standalone_question="When did Clara Mercer live?",
        entities=("Clara Mercer",),
        scope="the invented records",
        corrections=("Use the earlier date",),
        relationship="lifespan",
        trusted_user_texts=("MODEL_SUPPLIED_PROVENANCE",),
    )
    parsed = resolved if representation == "model" else resolved.model_dump()
    captured = install_fake_resolver(monkeypatch, parsed=parsed)
    history = [
        {"question": "Who was Clara Mercer?", "answer": "UNTRUSTED_FIRST_ANSWER"},
        {"question": "Who was Clara Mercer?", "answer": "UNTRUSTED_REPEATED_ANSWER"},
        {"question": "Where did she live?", "answer": "UNTRUSTED_LAST_ANSWER"},
    ]
    turn = web_project.resolve_conversation_turn("When did she live?", history)
    assert turn == ResolvedTurn(
        **{**resolved.model_dump(), "trusted_user_texts": (
            "Who was Clara Mercer?", "Where did she live?", "When did she live?",
        )}
    )
    assert captured["factory_calls"] == 1
    assert captured["options"] == [{"max_retries": 0}]
    assert len(captured["requests"]) == 1
    request = captured["requests"][0]
    assert request["instructions"] == web_project.CONVERSATION_QUERY_INSTRUCTIONS
    assert request["text_format"] is ResolvedTurn
    assert request["max_output_tokens"] == 2_000
    for key, expected in FOLLOWUP_RESOLVER_SETTINGS.responses_create_kwargs().items():
        assert request[key] == expected
    assert json.loads(request["input"]) == {
        "prior_user_questions": ["Who was Clara Mercer?", "Who was Clara Mercer?", "Where did she live?"],
        "current_question": "When did she live?",
    }
    assert "UNTRUSTED" not in request["input"]
    assert "MODEL_SUPPLIED" not in turn.model_dump_json()


@pytest.mark.parametrize("problem", ["missing", "invalid", "blank", "oversized", "provider-error"])
def test_failed_provider_resolution_falls_back_once_to_the_original_question(monkeypatch, problem):
    parsed = {
        "missing": None,
        "invalid": {"unexpected": "field"},
        "blank": {"standalone_question": "   "},
        "oversized": {"standalone_question": "q" * 4_001},
        "provider-error": None,
    }[problem]
    captured = install_fake_resolver(
        monkeypatch, parsed=parsed,
        failure=RuntimeError("Synthetic provider failure") if problem == "provider-error" else None,
    )
    turn = web_project.resolve_conversation_turn(
        "When did she live?", [{"question": "Who was Clara Mercer?", "answer": "UNTRUSTED"}]
    )
    assert turn == ResolvedTurn(
        standalone_question="When did she live?",
        trusted_user_texts=("Who was Clara Mercer?", "When did she live?"),
    )
    assert captured["factory_calls"] == 1
    assert captured["options"] == [{"max_retries": 0}]
    assert len(captured["requests"]) == 1


def test_client_construction_failure_uses_the_same_fallback(monkeypatch):
    calls = []

    def unavailable_client():
        calls.append("factory")
        raise RuntimeError("Synthetic configuration error")

    monkeypatch.setattr(web_project, "openai_client", unavailable_client)
    turn = web_project.resolve_conversation_turn(
        "When did she live?", [{"question": "Who was Clara Mercer?", "answer": "UNTRUSTED"}]
    )
    assert turn.standalone_question == "When did she live?"
    assert turn.trusted_user_texts == ("Who was Clara Mercer?", "When did she live?")
    assert calls == ["factory"]


@pytest.mark.parametrize("stage", ["factory", "parse"])
def test_cost_limit_errors_propagate_without_becoming_a_fallback(monkeypatch, stage):
    error = CostLimitExceeded({"synthetic": True})
    if stage == "factory":
        def blocked_client():
            raise error
        monkeypatch.setattr(web_project, "openai_client", blocked_client)
    else:
        captured = install_fake_resolver(monkeypatch, failure=error)
    with pytest.raises(CostLimitExceeded) as exc_info:
        web_project.resolve_conversation_turn(
            "When did she live?", [{"question": "Who was Clara Mercer?", "answer": "UNTRUSTED"}]
        )
    assert exc_info.value is error
    if stage == "parse":
        assert len(captured["requests"]) == 1


def test_local_resolver_uses_the_existing_subject_rule_without_a_provider():
    turn = web_project.resolve_application_compiled_turn(
        "When did she live?",
        [{"question": "Who was Clara Mercer?", "answer": "UNTRUSTED DIFFERENT PERSON"}],
    )
    assert turn == ResolvedTurn(
        standalone_question="When did Clara Mercer live?",
        trusted_user_texts=("Who was Clara Mercer?", "When did she live?"),
    )


def test_local_resolver_keeps_an_ambiguous_followup_without_an_assistant_subject():
    turn = web_project.resolve_application_compiled_turn(
        "When did she live?",
        [{"question": "What do these records describe?", "answer": "Clara Mercer is the subject."}],
    )
    assert turn.standalone_question == "When did she live?"
    assert "Clara Mercer" not in turn.model_dump_json()


def test_query_compatibility_wrapper_returns_only_the_resolved_question(monkeypatch):
    captured = install_fake_resolver(monkeypatch, parsed={
        "standalone_question": "When did Clara Mercer live?", "entities": ["Clara Mercer"],
    })
    assert web_project.resolve_conversation_query(
        "When did she live?", [{"question": "Who was Clara Mercer?", "answer": "UNTRUSTED"}]
    ) == "When did Clara Mercer live?"
    assert len(captured["requests"]) == 1
