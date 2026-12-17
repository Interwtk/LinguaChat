"""token_shape: reports compatibility and never prints identity or the signature."""
import importlib.util
import io
import json
import sys
from pathlib import Path

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import ec

SPEC = importlib.util.spec_from_file_location("token_shape", Path(__file__).resolve().parents[1] / "scripts" / "token_shape.py")
token_shape = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(token_shape)

KEY = ec.generate_private_key(ec.SECP256R1())
GOOD = {"iss": "https://project-ref.example.test/auth/v1", "aud": "authenticated", "sub": "9f0c-private-subject",
        "email": "someone+private@example.test", "phone": "", "user_metadata": {"name": "Private Name"},
        "session_id": "private-session", "iat": 1000, "exp": 4600, "role": "authenticated", "is_anonymous": False,
        "amr": [{"method": "password", "timestamp": 1000}], "aal": "aal1"}


def _token(alg="ES256", headers=None, **changes):
    claims = {k: v for k, v in {**GOOD, **changes}.items() if v is not None}
    if alg == "HS256":
        return jwt.encode(claims, "legacy-shared-secret-0123456789abcdef", algorithm="HS256")
    return jwt.encode(claims, KEY, algorithm=alg, headers={"kid": "key-1", **(headers or {})})


def _run(monkeypatch, capsys, token):
    monkeypatch.setattr(sys, "stdin", io.StringIO(token))
    code = token_shape.main()
    return code, capsys.readouterr().out


def test_a_provider_style_account_token_is_compatible(monkeypatch, capsys):
    code, out = _run(monkeypatch, capsys, _token())
    assert code == 0
    report = json.loads(out.split("\n\n")[0])
    assert report["alg"] == "ES256" and report["role"] == "authenticated" and report["is_anonymous"] is False
    assert report["lifetime_seconds"] == 3600 and report["iss_host"] == "project-ref.example.test"


def test_nothing_private_is_printed(monkeypatch, capsys):
    token = _token()
    _, out = _run(monkeypatch, capsys, token)
    for private in ("9f0c-private-subject", "someone+private", "Private Name", "private-session", token.split(".")[2]):
        assert private not in out


@pytest.mark.parametrize("changes,reason", [
    ({"alg": "HS256"}, "not verifiable with public keys"),
    ({"is_anonymous": True}, "is_anonymous"),
    ({"is_anonymous": None}, "'is_anonymous' missing"),
    ({"role": "anon"}, "role 'anon'"),
    ({"amr": [{"method": "anonymous"}]}, "anonymous sign-in method"),
    ({"iss": "https://project-ref.example.test/other"}, "issuer path"),
])
def test_what_the_backend_would_refuse_is_named(monkeypatch, capsys, changes, reason):
    alg = changes.pop("alg", "ES256")
    code, out = _run(monkeypatch, capsys, _token(alg=alg, **changes))
    assert code == 1 and reason in out


def test_rubbish_is_not_a_token(monkeypatch, capsys):
    code, out = _run(monkeypatch, capsys, "not-a-token")
    assert code == 1 and "not a JWT" in out


@pytest.mark.parametrize("changes", [
    {"role": "private-marker"}, {"aud": "private-marker"}, {"session_id": ""},
    {"iat": None}, {"exp": 8200}, {"iss": "https://private-marker.example.invalid/private-marker"},
    {"amr": "private-marker"}, {"is_anonymous": "private-marker"},
])
def test_diagnostic_redacts_untrusted_claims(monkeypatch, capsys, changes):
    code, out = _run(monkeypatch, capsys, _token(**changes))
    assert code == 1
    assert "private-marker" not in out
