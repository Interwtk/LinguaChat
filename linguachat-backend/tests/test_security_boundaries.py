"""Synthetic sessions and fake keys only. No provider, credentials or network."""
import time

import pytest

from app.auth import token_verify as auth
from tests.test_token_verify import (
    ISSUER, JWKS, _bearer, _chat, _clean, _status, _token, client, required,
)


@pytest.mark.parametrize("url", [
    "https://issuer.example.test/v1/.well-known/jwks.json",
    ISSUER + "/other", ISSUER + "/.well-known/jwks.json?from=config",
])
def test_mismatched_key_source_is_refused_before_fetch(required, monkeypatch, url):
    calls = []
    monkeypatch.setenv("LINGUACHAT_AUTH_JWKS_URL", url)
    monkeypatch.setattr(auth, "_fetch_jwks", lambda u: calls.append(u) or JWKS)
    assert _status(_bearer()).status_code == 401
    assert not calls


@pytest.mark.parametrize("claims", [
    {"iat": None}, {"session_id": None}, {"session_id": " "},
    {"aud": ["authenticated", "other"]}, {"exp": int(time.time()) + 7200},
    {"sub": " account-a"}, {"amr": "unexpected"},
])
def test_unusable_claims(required, claims):
    assert _status({"Authorization": "Bearer " + _token(**claims)}).status_code == 401


def test_ambiguous_authorization_is_not_identity(required):
    header = _bearer()["Authorization"]
    response = client.get("/premium/status", headers=[("Authorization", header)] * 2)
    assert response.status_code == 401


def test_closed_session_and_unavailable_checker_fail_closed(required, monkeypatch):
    monkeypatch.setenv("LINGUACHAT_AUTH_REQUIRE_LIVE_SESSION", "true")
    assert _chat(_bearer()).status_code == 401
    active = {("account-a", "session-of-account-a")}
    monkeypatch.setattr(client.app.state, "session_is_active", lambda sub, sid: (sub, sid) in active, raising=False)
    assert _chat(_bearer()).status_code == 200
    assert _status(_bearer("account-b")).status_code == 401
    active.clear()
    assert _chat(_bearer()).status_code == 401


def test_api_returns_no_request_data_on_invalid_input():
    answer = client.post("/chat", json={"message": {"text": "private-fixture"}})
    assert answer.status_code == 422
    assert "private-fixture" not in answer.text
    assert "no-store" in answer.headers["cache-control"]


def test_response_limits_and_private_errors(required):
    assert _chat().status_code == 401
    assert "no-store" in _chat().headers["cache-control"]
    assert client.post("/chat", headers=_bearer(), json={"message": "a" * 262145}).status_code == 413
