"""Verified sign-in: public keys only, off by default, fail closed. No network."""
import base64
import hashlib
import hmac
import importlib
import json
import sys
import time
from pathlib import Path

import jwt
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec, rsa
from fastapi.testclient import TestClient

from app.auth import token_verify
from app.auth.token_verify import KeyCache, TokenRejected, TokenVerifier
from app.billing.pass_token import issue_pass
from app.routes import chat as chat_route
from app.routes import premium
from app.services.memory import conversation_memory
from main import app

ISSUER = "https://auth.example.test/v1"
AUDIENCE = "authenticated"
JWKS_URL = "https://auth.example.test/v1/.well-known/jwks.json"
PASS_KEY = "test-only-signing-key-0123456789abcdef"
SESSION = "session-3f2b8c1e-9a4d-4e6b-8f10-2c7d5a9e1b34"

EC_KEY = ec.generate_private_key(ec.SECP256R1())
RSA_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
OTHER_EC_KEY = ec.generate_private_key(ec.SECP256R1())

client = TestClient(app)
REAL_FETCH = token_verify._fetch_jwks


def _jwk(private_key, kid):
    public = private_key.public_key()
    algorithm = jwt.algorithms.ECAlgorithm if isinstance(private_key, ec.EllipticCurvePrivateKey) else jwt.algorithms.RSAAlgorithm
    return {**algorithm.to_jwk(public, as_dict=True), "kid": kid}


JWKS = {"keys": [_jwk(EC_KEY, "ec-1"), _jwk(RSA_KEY, "rsa-1")]}


def _claims(**changes):
    now = int(time.time())
    # The shape of the auth provider's access token for a signed-in account.
    claims = {"iss": ISSUER, "aud": AUDIENCE, "sub": "account-a", "iat": now, "exp": now + 600,
              "role": "authenticated", "is_anonymous": False, "aal": "aal1",
              "amr": [{"method": "password", "timestamp": now}], "session_id": "session-of-account-a"}
    claims.update(changes)
    return {name: value for name, value in claims.items() if value is not None}


def _token(key=EC_KEY, algorithm="ES256", kid="ec-1", **changes):
    return jwt.encode(_claims(**changes), key, algorithm=algorithm, headers={"kid": kid})


def _b64(data):
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _by_hand(header, signature_for):
    """A token PyJWT would refuse to produce: the attacker does not use a polite library."""
    body = _b64(json.dumps(header).encode()) + "." + _b64(json.dumps(_claims()).encode())
    return body + "." + _b64(signature_for(body.encode()))


class Keys:
    """The issuer's JWKS endpoint, without the network."""

    def __init__(self, document=JWKS):
        self.document = document
        self.calls = 0

    def __call__(self):
        self.calls += 1
        if isinstance(self.document, Exception):
            raise self.document
        return self.document


class Clock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


def _verifier(document=JWKS, clock=None):
    keys = Keys(document)
    return TokenVerifier(ISSUER, AUDIENCE, keys, clock=clock or Clock()), keys


def _rejected(token, document=JWKS):
    with pytest.raises(TokenRejected):
        _verifier(document)[0].subject(token)


# --- the token itself ---------------------------------------------------------

@pytest.mark.parametrize("key,algorithm,kid", [(EC_KEY, "ES256", "ec-1"), (RSA_KEY, "RS256", "rsa-1")])
def test_a_valid_token_gives_its_subject(key, algorithm, kid):
    assert _verifier()[0].subject(_token(key, algorithm, kid)) == "account-a"


def test_expired_is_rejected_and_the_leeway_is_small():
    now = int(time.time())
    _rejected(_token(exp=now - 120))
    assert _verifier()[0].subject(_token(iat=now - 605, exp=now - 5)) == "account-a"


def test_not_yet_valid_is_rejected_and_the_leeway_is_small():
    now = int(time.time())
    _rejected(_token(nbf=now + 120))
    assert _verifier()[0].subject(_token(nbf=now + 5)) == "account-a"


def test_a_tampered_payload_is_rejected():
    header, _payload, signature = _token().split(".")
    forged = _b64(json.dumps(_claims(sub="account-b")).encode())
    _rejected(f"{header}.{forged}.{signature}")


def test_a_tampered_signature_is_rejected():
    header, payload, signature = _token().split(".")
    raw = bytearray(base64.urlsafe_b64decode(signature + "=" * (-len(signature) % 4)))
    raw[0] ^= 1
    _rejected(f"{header}.{payload}.{_b64(bytes(raw))}")


def test_a_token_signed_by_another_key_under_a_known_kid_is_rejected():
    _rejected(_token(OTHER_EC_KEY))


@pytest.mark.parametrize("issuer", ["https://evil.example.test/v1", ISSUER + "/", ISSUER[:-1], ISSUER.upper()])
def test_the_issuer_must_match_exactly(issuer):
    _rejected(_token(iss=issuer))


def test_wrong_audience_is_rejected():
    _rejected(_token(aud="anon"))


@pytest.mark.parametrize("sub", [None, "", "   ", "x" * 129, 42])
def test_a_missing_or_unusable_subject_is_rejected(sub):
    _rejected(_token(sub=sub))


@pytest.mark.parametrize("claim", ["exp", "iss", "aud", "role", "is_anonymous"])
def test_required_claims_cannot_be_left_out(claim):
    _rejected(_token(**{claim: None}))


def test_alg_none_is_rejected():
    _rejected(_by_hand({"alg": "none", "kid": "ec-1", "typ": "JWT"}, lambda _body: b""))
    _rejected(_by_hand({"alg": "None", "kid": "ec-1", "typ": "JWT"}, lambda _body: b""))


@pytest.mark.parametrize("private_key,kid", [(RSA_KEY, "rsa-1"), (EC_KEY, "ec-1")])
def test_hs256_signed_with_the_public_key_is_rejected(private_key, kid):
    """Algorithm confusion: the public key is public, so it must never work as an HMAC key."""
    pem = private_key.public_key().public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo)
    token = _by_hand({"alg": "HS256", "kid": kid, "typ": "JWT"}, lambda body: hmac.new(pem, body, hashlib.sha256).digest())
    verifier, keys = _verifier()
    with pytest.raises(TokenRejected, match="algorithm"):
        verifier.subject(token)
    assert keys.calls == 0, "refused before any key is even looked up"


def test_an_allowed_algorithm_on_the_wrong_kind_of_key_is_rejected():
    _rejected(_token(RSA_KEY, "RS256", "ec-1"))


@pytest.mark.parametrize("token", [None, "", "not-a-token", "a.b.c", "x" * 9000])
def test_rubbish_is_rejected(token):
    _rejected(token)


# --- the keys -----------------------------------------------------------------

def test_an_unknown_kid_is_rejected():
    _rejected(_token(kid="nobody"))


def test_a_token_without_a_kid_is_rejected():
    _rejected(jwt.encode(_claims(), EC_KEY, algorithm="ES256"))


def test_keys_are_cached():
    verifier, keys = _verifier()
    for _ in range(5):
        verifier.subject(_token())
    assert keys.calls == 1


def test_unknown_kids_refetch_at_most_once_per_interval():
    clock = Clock()
    verifier, keys = _verifier(clock=clock)
    verifier.subject(_token())
    clock.now += token_verify.REFETCH_INTERVAL_SECONDS
    for number in range(50):
        with pytest.raises(TokenRejected):
            verifier.subject(_token(kid=f"made-up-{number}"))
    assert keys.calls == 2
    clock.now += token_verify.REFETCH_INTERVAL_SECONDS - 1
    with pytest.raises(TokenRejected):
        verifier.subject(_token(kid="made-up-again"))
    assert keys.calls == 2, "one second short of the interval still costs nothing"
    clock.now += 1
    with pytest.raises(TokenRejected):
        verifier.subject(_token(kid="made-up-again"))
    assert keys.calls == 3


def test_a_rotated_key_is_picked_up_by_the_unknown_kid_refetch():
    clock = Clock()
    verifier, keys = _verifier(clock=clock)
    verifier.subject(_token())
    keys.document = {"keys": [_jwk(OTHER_EC_KEY, "ec-2")]}
    clock.now += token_verify.REFETCH_INTERVAL_SECONDS
    assert verifier.subject(_token(OTHER_EC_KEY, kid="ec-2")) == "account-a"


def test_jwks_unreachable_fails_closed():
    _rejected(_token(), OSError("connection refused"))


def test_a_failed_refetch_keeps_good_keys_only_until_they_are_too_old():
    clock = Clock()
    verifier, keys = _verifier(clock=clock)
    verifier.subject(_token())
    keys.document = OSError("connection refused")
    clock.now += token_verify.REFETCH_INTERVAL_SECONDS
    with pytest.raises(TokenRejected):
        verifier.subject(_token(kid="made-up"))
    assert verifier.subject(_token()) == "account-a", "the outage did not wipe keys still in date"
    clock.now += token_verify.KEY_MAX_AGE_SECONDS
    with pytest.raises(TokenRejected):
        verifier.subject(_token())


@pytest.mark.parametrize("document", [{}, [], "keys", {"keys": "x"}, {"keys": [{"kid": "ec-1"}]}, None])
def test_a_malformed_key_set_fails_closed(document):
    _rejected(_token(), document)


def test_a_symmetric_or_private_key_in_the_set_is_never_used():
    shared = {"kty": "oct", "kid": "ec-1", "k": _b64(b"public-value"), "alg": "HS256"}
    private = {**json.loads(jwt.algorithms.ECAlgorithm.to_jwk(EC_KEY)), "kid": "ec-1"}
    encryption = {**_jwk(EC_KEY, "ec-1"), "use": "enc"}
    for entry in (shared, private, encryption):
        _rejected(_token(), {"keys": [entry]})


def test_the_key_set_is_bounded():
    many = {"keys": [_jwk(EC_KEY, f"k{n}") for n in range(token_verify.MAX_KEYS + 4)]}
    cache = KeyCache(Keys(many))
    assert cache.find(f"k{token_verify.MAX_KEYS - 1}") is not None
    assert cache.find(f"k{token_verify.MAX_KEYS}") is None


def test_an_oversized_key_set_is_refused_by_the_fetch(monkeypatch):
    class Answer:
        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False

        def read(self, size):
            return b" " * size

    class Opener:
        def open(self, *_a, **_k):
            return Answer()

    monkeypatch.setattr(token_verify.urllib.request, "build_opener", lambda *_a: Opener())
    with pytest.raises(ValueError, match="too large"):
        REAL_FETCH(JWKS_URL)


# --- the routes ---------------------------------------------------------------

@pytest.fixture(autouse=True)
def _clean(monkeypatch):
    for name in ("LINGUACHAT_AUTH_REQUIRED", "LINGUACHAT_AUTH_ISSUER", "LINGUACHAT_AUTH_AUDIENCE", "LINGUACHAT_AUTH_JWKS_URL",
                 "LINGUACHAT_PREMIUM_ENABLED", "LINGUACHAT_PASS_SIGNING_KEY", "LINGUACHAT_USAGE_DB", "LINGUACHAT_PREMIUM_ALLOW_MEMORY_STORE"):
        monkeypatch.delenv(name, raising=False)
    token_verify.reset_verifiers_for_tests()
    premium.reset_usage_for_tests()
    conversation_memory.clear()

    def no_network(_url):
        raise AssertionError("a test reached for the real key endpoint")

    monkeypatch.setattr(token_verify, "_fetch_jwks", no_network)
    yield
    token_verify.reset_verifiers_for_tests()
    premium.reset_usage_for_tests()
    conversation_memory.clear()


@pytest.fixture
def required(monkeypatch):
    monkeypatch.setenv("LINGUACHAT_AUTH_REQUIRED", "true")
    monkeypatch.setenv("LINGUACHAT_AUTH_ISSUER", ISSUER)
    monkeypatch.setenv("LINGUACHAT_AUTH_AUDIENCE", AUDIENCE)
    monkeypatch.setenv("LINGUACHAT_AUTH_JWKS_URL", JWKS_URL)
    monkeypatch.setattr(token_verify, "_fetch_jwks", lambda _url: JWKS)


@pytest.fixture
def premium_on(monkeypatch, tmp_path):
    monkeypatch.setenv("LINGUACHAT_PREMIUM_ENABLED", "true")
    monkeypatch.setenv("LINGUACHAT_PASS_SIGNING_KEY", PASS_KEY)
    monkeypatch.setenv("LINGUACHAT_USAGE_DB", str(tmp_path / "usage.db"))


@pytest.fixture
def histories(monkeypatch):
    """What the tutor is handed as earlier conversation, turn by turn."""
    seen = []
    real = chat_route.generate_response

    def spy(*args, **kwargs):
        seen.append(kwargs["history"])
        return real(*args, **kwargs)

    monkeypatch.setattr(chat_route, "generate_response", spy)
    return seen


def _bearer(sub="account-a"):
    return {"Authorization": f"Bearer {_token(sub=sub)}"}


def _pass(sub="account-a"):
    return issue_pass(PASS_KEY, sub, lifetime_seconds=600)


def _chat(headers=None, **body):
    return client.post("/chat", json={"message": "I like music", "session_id": SESSION, **body}, headers=headers or {})


def _authorize(headers=None, **body):
    return client.post("/practice/extra/authorize", json={"course": "es", **body}, headers=headers or {})


def _status(headers=None):
    return client.get("/premium/status", headers=headers or {})


def _forget(headers=None):
    return client.post("/chat/forget", json={"session_ids": [SESSION]}, headers=headers or {})


ROUTES = [_chat, _authorize, _status, _forget]


@pytest.mark.parametrize("call", ROUTES)
@pytest.mark.parametrize("headers", [
    None,
    {"Authorization": "Bearer "},
    {"Authorization": "Bearer not-a-token"},
    {"Authorization": "Basic YWJjOmRlZg=="},
])
def test_required_routes_answer_401_without_a_valid_token(required, call, headers):
    answer = call(headers)
    assert answer.status_code == 401
    assert answer.json() == {"detail": "sign_in_required"}, "the reason stays in the log"
    assert answer.headers["WWW-Authenticate"] == "Bearer"


@pytest.mark.parametrize("call", ROUTES)
def test_required_routes_answer_a_valid_token(required, call):
    assert call(_bearer()).status_code == 200


@pytest.mark.parametrize("call", ROUTES)
def test_an_expired_token_is_a_401_on_every_route(required, call):
    assert call({"Authorization": f"Bearer {_token(exp=int(time.time()) - 120)}"}).status_code == 401


@pytest.mark.parametrize("missing", ["LINGUACHAT_AUTH_ISSUER", "LINGUACHAT_AUTH_AUDIENCE", "LINGUACHAT_AUTH_JWKS_URL"])
def test_required_with_missing_configuration_fails_closed(required, monkeypatch, missing):
    monkeypatch.delenv(missing)
    assert _chat(_bearer()).status_code == 401


def test_keys_over_plain_http_are_refused(required, monkeypatch):
    monkeypatch.setenv("LINGUACHAT_AUTH_JWKS_URL", "http://auth.example.test/jwks.json")
    assert _chat(_bearer()).status_code == 401


def test_jwks_unreachable_returns_503_even_during_cooldown(required, monkeypatch):
    def down(_url):
        raise OSError("connection refused")

    monkeypatch.setattr(token_verify, "_fetch_jwks", down)
    for _ in range(2):
        reply = _chat(_bearer())
        assert reply.status_code == 503 and reply.headers["retry-after"] == "5"
        assert "www-authenticate" not in reply.headers
    assert _chat().status_code == 401


def test_the_preview_adapter_is_covered_too(required, monkeypatch):
    # api/index.py writes these on import; setting them here restores them afterwards.
    for name in ("LINGUACHAT_PROVIDER", "OPENAI_ENABLED", "LINGUACHAT_PREMIUM_ENABLED"):
        monkeypatch.setenv(name, "local")
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "api"))
    try:
        preview = TestClient(importlib.import_module("index").app)
        assert preview.post("/api/chat", json={"message": "hi"}).status_code == 401
        assert preview.get("/api/premium/status").status_code == 401
        assert preview.post("/api/chat", json={"message": "hi"}, headers=_bearer()).status_code == 200
    finally:
        sys.path.pop(0)
        sys.modules.pop("index", None)


def test_account_a_cannot_use_the_pass_of_account_b(required, premium_on):
    answer = _authorize(_bearer("account-a"), pass_token=_pass("account-b"))
    assert answer.status_code == 403
    # nothing was spent: account B still has its first block
    assert _authorize(_bearer("account-b"), pass_token=_pass("account-b")).json()["block"] == 0


def test_an_expired_pass_of_another_account_is_still_a_403(required, premium_on):
    old = issue_pass(PASS_KEY, "account-b", lifetime_seconds=60, now=1_000_000)
    assert _authorize(_bearer("account-a"), pass_token=old).status_code == 403


def test_an_account_uses_its_own_pass(required, premium_on):
    assert _authorize(_bearer("account-a"), pass_token=_pass("account-a")).json()["granted"] is True


def test_a_body_user_id_is_not_identity_for_premium(required, premium_on):
    bearer = _bearer("account-a")
    # claiming to be B does not unlock B's pass...
    assert _authorize(bearer, pass_token=_pass("account-b"), user_id="account-b").status_code == 403
    # ...and does not move A's spending onto B
    assert _authorize(bearer, pass_token=_pass("account-a"), user_id="account-b").json()["block"] == 0
    assert _authorize(_bearer("account-b"), pass_token=_pass("account-b")).json()["block"] == 0


def test_a_body_user_id_is_not_identity_for_chat(required, histories):
    assert _chat(_bearer("account-a"), user_id="account-b").status_code == 200
    assert _chat(_bearer("account-b"), message="I like tea").status_code == 200
    assert histories[1] == [], "B reads nothing A wrote, whatever A's body claimed"
    assert _chat(_bearer("account-a"), user_id="account-b", message="I like tea").status_code == 200
    assert len(histories[2]) == 1, "A's turn was kept under A, not under the body's user_id"


def test_a_body_user_id_never_replaces_a_missing_token(required):
    assert _chat(user_id="account-a").status_code == 401


def test_a_switch_of_user_between_two_requests_shares_nothing(required, premium_on, histories):
    # one client, one conversation id, the account changes under it
    assert _chat(_bearer("account-a")).status_code == 200
    assert _chat(_bearer("account-b"), message="I like tea").status_code == 200
    assert histories == [[], []], "B must not continue A's conversation"
    assert _chat(_bearer("account-a"), message="I like books").status_code == 200
    assert len(histories[2]) == 1 and "tea" not in str(histories[2])
    # Premium: each request is the account of its own token
    assert _authorize(_bearer("account-a"), pass_token=_pass("account-a")).json()["block"] == 0
    assert _authorize(_bearer("account-b"), pass_token=_pass("account-b")).json()["block"] == 0
    assert _authorize(_bearer("account-a"), pass_token=_pass("account-a")).json()["block"] == 1
    # and a request after them all is nobody: nothing was remembered from the last token
    assert _chat().status_code == 401


def test_forget_reaches_only_the_callers_own_conversation(required, histories):
    _chat(_bearer("account-a"))
    assert _forget(_bearer("account-b")).json() == {"forgotten": 0}
    assert _forget(_bearer("account-a")).json() == {"forgotten": 1}
    _chat(_bearer("account-a"), message="I like tea")
    assert histories[-1] == []


def test_memory_holds_no_account_data(required):
    _chat(_bearer("account-a"))
    assert "account-a" not in str(conversation_memory._store)
    assert conversation_memory.get(SESSION) == [], "a bare conversation id no longer reaches it"


def test_not_required_leaves_every_route_as_it_was(premium_on, histories):
    # no token, a broken token, a token from nowhere: all the same, and no key is
    # ever fetched (the autouse fixture fails any test that reaches for one)
    for headers in (None, {"Authorization": "Bearer not-a-token"}, _bearer("account-z")):
        assert _chat(headers).status_code == 200
        assert _status(headers).json() == {"available": True, "extra_blocks_per_day": 3}
    assert len(histories[1]) == 1 and len(histories[2]) == 2, "one conversation, keyed by its id alone"
    assert conversation_memory.get(SESSION)
    assert _authorize(pass_token=_pass("account-a")).json()["block"] == 0
    # the pass stays a bearer pass: a token for another account changes nothing
    assert _authorize(_bearer("account-b"), pass_token=_pass("account-a")).json()["block"] == 1
    assert _forget().json() == {"forgotten": 1}


def test_only_the_word_true_turns_it_on(monkeypatch):
    for value in ("", "false", "0", "yes", "1"):
        monkeypatch.setenv("LINGUACHAT_AUTH_REQUIRED", value)
        assert token_verify.auth_required() is False
    monkeypatch.setenv("LINGUACHAT_AUTH_REQUIRED", " TRUE ")
    assert token_verify.auth_required() is True


def test_the_openapi_contract_is_untouched_by_the_dependency():
    parameters = app.openapi()["paths"]["/chat"]["post"].get("parameters", [])
    assert parameters == []
