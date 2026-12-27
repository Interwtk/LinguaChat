"""Workload decisions only. Synthetic answers, no network or provider selection."""
import pytest

from ai.local_engine import GREETINGS, generate_local_response, normalize
from ai.schemas import LanguageLevel
from ai.tutor_routing import shadow_route


def classify(text, level="A1", history=0, **profile):
    learner = LanguageLevel(level)
    result = generate_local_response(text, learner, user_profile=profile)
    return shadow_route(learner, result, len(text.split()), profile=profile, turns=history,
                        greeting=normalize(text) in GREETINGS)


@pytest.mark.parametrize("level", [level.value for level in LanguageLevel])
def test_simple_and_complex_tasks_at_every_level(level):
    assert classify("Hello", level) == "basic"
    assert classify("What does cheese mean?", level, native_language={"base": "es"}) == "basic"
    assert classify("She go to school.", level) == "tutor"
    assert classify("She go to school.", level, recent_error_types=["third_person"] * 2,
                    tutor_preferences={"explanation_depth": "detailed"}) == "advanced"
    assert classify("What does zuvrim mean?", level) == "fallback"


def test_context_support_and_pedagogical_needs_override_length():
    assert classify("Hi", history=6) == "tutor"
    assert classify("Hello", tutor_preferences={"pace": "slow_clear"}) == "tutor"
    assert classify("Hello", assistance="model_shown") == "tutor"
    assert classify("I like tennis.", level="C2") == "tutor"
    assert classify("Hello", mission_context={"expected_pattern": "hello"}) == "fallback"


def test_untrusted_preferences_cannot_name_a_provider_or_change_cost_policy():
    assert classify("Hello", tutor_preferences={"pace": ["fast"], "goal": "gpt-6.3-astra"},
                    provider="other", model="gpt-6-luna") == "basic"


def test_backend_is_server_bound_and_cannot_override_learning_evidence(monkeypatch):
    from ai import engine

    class SyntheticTutor:
        name = "synthetic"

        def generate(self, user_message, level, history, user_profile=None, *, route):
            assert route == "tutor"
            reply = generate_local_response(user_message, level)
            reply.reply = "Synthetic practice"
            reply.evaluation = {"evidence": {"kind": "unearned"}}
            return reply

    monkeypatch.setattr(engine, "real_provider_allowed", lambda: True)
    result = engine.generate_response("I like tennis.", LanguageLevel.B1, tutor=SyntheticTutor())
    assert result.provider == "synthetic"
    assert result.response.reply == "Synthetic practice"
    assert result.response.evaluation["evidence"]["kind"] != "unearned"
