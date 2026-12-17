"""Exercise both provider adapters without allowing any network client."""
from contextlib import contextmanager
import json
from types import SimpleNamespace

import pytest

from ai import engine, evaluator
from ai.openai_tutor import openai_tutor
from ai.remote_budget import RemoteUnavailable, remote_scope
from ai.schemas import ChatMode, ChatResult, LanguageLevel


@pytest.fixture
def transport(monkeypatch):
    import openai
    monkeypatch.setenv("LINGUACHAT_PROVIDER", "openai")
    monkeypatch.setenv("OPENAI_ENABLED", "true")
    monkeypatch.setenv("OPENAI_API_KEY", "inert-fixture")
    calls = []

    class Fake:
        def __init__(self, **options):
            assert options["max_retries"] == 0 and 1 <= options["timeout"] <= 20
            self.responses = self

        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False

        def parse(self, **options):
            calls.append(options)
            answer = ChatResult(reply="stub", mode=ChatMode.CHAT, correction=None,
                                explanation=None, suggestion=None)
            return SimpleNamespace(output_parsed=answer)

    monkeypatch.setattr(openai, "OpenAI", Fake)
    return calls


def tutor(message="hello", **profile):
    history = [{"user": f"turn{i}", "assistant": "practice"} for i in range(8)]
    return openai_tutor.generate(message, LanguageLevel.A1, history, profile)


def test_untrusted_profile_never_reaches_instructions_and_lease_is_released(transport):
    seen = []

    @contextmanager
    def reserve(account, kind, model, size, cap):
        seen.append((account, kind, cap))
        try:
            yield True
        finally:
            seen.append("released")

    with remote_scope("account-a", reserve):
        assert tutor("hello", preferences={"instruction": "private-fixture"}, name="private-fixture").reply == "stub"
    with pytest.raises(RemoteUnavailable):
        tutor()
    assert seen == [("account-a", "chat", 300), "released"]
    assert len(transport) == 1 and transport[0]["store"] is False
    messages = transport[0]["input"]
    assert [m["role"] for m in messages] == ["system", "user"]
    assert "private-fixture" not in str(messages) and "account-a" not in str(messages)
    assert len(json.loads(messages[1]["content"])["recent_turns"]) == 3


def test_anonymous_missing_quota_exhaustion_and_private_content_never_spend(transport):
    reservations = []

    @contextmanager
    def refuse(*args):
        reservations.append(args[0])
        yield False

    for account, lease in [(None, refuse), ("account-a", None), ("account-b", refuse)]:
        with remote_scope(account, lease), pytest.raises(RemoteUnavailable):
            tutor()
    with remote_scope("account-a", refuse):
        for message in ("a" * 17000, "person@example.test", "Bearer synthetic-fixture",
                        "refresh_token=private-fixture", "github_pat_private-fixture"):
            with pytest.raises(RemoteUnavailable):
                tutor(message)
    with pytest.raises(RemoteUnavailable):
        evaluator.evaluate_with_openai({"learner_response": "hello"})
    assert reservations == ["account-b"]
    assert not transport


def test_failed_provider_cannot_log_private_payload(transport, monkeypatch, caplog):
    def broken(**_):
        raise RuntimeError("private-fixture")

    monkeypatch.setattr(openai_tutor, "generate", broken)
    assert engine.generate_response("hello", LanguageLevel.A1).provider == "local"
    assert "private-fixture" not in caplog.text
    assert not transport


def test_http_chat_uses_only_verified_identity_for_budget(transport, monkeypatch):
    from fastapi.testclient import TestClient
    from starlette.datastructures import State
    from main import app
    from app.auth.token_verify import verified_subject

    seen = []

    @contextmanager
    def deny(subject, *rest):
        seen.append(subject)
        yield False

    monkeypatch.setattr(app, "state", State({"reserve_ai": deny}))
    with TestClient(app) as client:
        for subject in (None, "account-a"):
            monkeypatch.setitem(app.dependency_overrides, verified_subject, lambda: subject)
            result = client.post("/chat", json={"message": "hello", "user_id": "account-b", "role": "admin"})
            assert result.status_code == 200
            assert result.headers["X-LinguaChat-Provider"] == "local"
    assert seen == ["account-a"]
    assert not transport
