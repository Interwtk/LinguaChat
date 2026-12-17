"""Synthetic sessions and fake keys only. No provider, credentials or network."""
import time

import pytest
from starlette.datastructures import State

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
    assert _chat(_bearer()).status_code == 503
    assert _chat().status_code == 401
    active = {("account-a", "session-of-account-a")}
    monkeypatch.setattr(client.app, "state", State({"session_is_active": lambda sub, sid: (sub, sid) in active}))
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


def test_deployment_requires_shared_session_check_even_without_optional_flag(required, monkeypatch):
    monkeypatch.setenv("VERCEL", "1")
    monkeypatch.setenv("LINGUACHAT_AUTH_REQUIRE_LIVE_SESSION", "false")
    assert _status(_bearer()).status_code == 503
    for value in (None, False, 1, "yes"):
        monkeypatch.setattr(client.app, "state", State({"session_is_active": lambda *_: value}))
        assert _status(_bearer()).status_code == (401 if value is False else 503)

    def unavailable(*_):
        raise RuntimeError("private-fixture")

    monkeypatch.setattr(client.app, "state", State({"session_is_active": unavailable}))
    reply = _status(_bearer())
    assert reply.status_code == 503 and "private-fixture" not in reply.text


def test_key_rotation_removes_cached_keys_and_rejects_duplicates():
    documents = iter([JWKS, {"keys": []}])
    keys = auth.KeyCache(lambda: next(documents), refetch_interval=0)
    assert keys.find("ec-1")
    assert keys.find("rotated") is None
    assert not keys._keys
    assert not auth._usable_keys({"keys": JWKS["keys"] * 2})


def test_keys_never_follow_a_redirect():
    with pytest.raises(ValueError, match="redirect"):
        auth._NoRedirect().redirect_request(None, None, 302, "", {}, "https://elsewhere.invalid")


def test_cors_and_non_sensitive_validation():
    for origin, code in [("https://example.invalid", 400), ("http://localhost:5173", 200)]:
        answer = client.options("/chat", headers={"Origin": origin, "Access-Control-Request-Method": "POST"})
        assert answer.status_code == code
        assert "access-control-allow-credentials" not in answer.headers
    assert _status().headers["x-content-type-options"] == "nosniff"
    assert _chat().headers["referrer-policy"] == "no-referrer"


@pytest.mark.parametrize("origin,site,code", [
    ("https://other.invalid", "cross-site", 403),
    ("https://other.testserver", "same-site", 403),
    ("null", "same-origin", 403),
    ("https://testserver", "same-origin", 401),
    ("http://localhost:5173", "cross-site", 401),
])
def test_browser_write_reaches_auth_only_for_trusted_origins(origin, site, code, required):
    headers = {"Origin": origin, "Sec-Fetch-Site": site}
    reply = client.post("/chat", headers=headers, json={"message": "private-fixture"})
    assert reply.status_code == code and "private-fixture" not in reply.text
    assert reply.headers["cache-control"] == "private, no-store"


def test_reject_duplicate_origins_and_simple_form_posts():
    assert client.post("/chat", headers=[("Origin", "https://testserver")] * 2, json={}).status_code == 403
    assert client.post("/chat", headers={"Origin": "https://testserver"}, data={"message": "x"}).status_code == 415
    assert client.post("/chat", headers={"Sec-Fetch-Site": "cross-site"}, json={}).status_code == 403


def test_unhandled_failure_is_also_private():
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from app.api_privacy import protect_api

    app = FastAPI()
    protect_api(app)

    @app.get("/fixture")
    def broken():
        raise RuntimeError("private-fixture")

    reply = TestClient(app, raise_server_exceptions=False).get("/fixture")
    assert reply.status_code == 500 and "private-fixture" not in reply.text
    assert "no-store" in reply.headers["cache-control"]
