import io
import json
import sys

import pytest

from scripts import verify_signing as gate
from tests.test_token_verify import (
    ISSUER, JWKS, OTHER_EC_KEY, RSA_KEY, _clean, _token, required,
)


def test_only_trusted_signatures_pass_offline(required):
    assert gate.verify(_token(), JWKS) == "verified-ES256"
    assert gate.verify(_token(RSA_KEY, "RS256", "rsa-1"), JWKS) == "verified-RS256"
    assert gate.verify(_token(OTHER_EC_KEY), JWKS) == "rejected"
    assert gate.verify(_token(iss=ISSUER + "/other"), JWKS) == "rejected"
    assert gate.verify(_token(), {"keys": []}) == "rejected"
    assert gate.verify(_token(), {"keys": [*JWKS["keys"], {"kty": "oct"}]}) == "rejected"
    assert gate.verify(_token(is_anonymous=True), JWKS) == "rejected"
    assert gate.verify(_token(b"x" * 48, "HS256"), JWKS) == "unverified-symmetric-header"


@pytest.mark.parametrize("valid", [True, False])
def test_gate_does_not_print_claims_or_tokens(valid, required, monkeypatch, tmp_path, capsys):
    keys = tmp_path / "public.json"
    keys.write_text(json.dumps(JWKS))
    monkeypatch.setenv("LC_TRUSTED_PUBLIC_JWKS", str(keys))
    monkeypatch.setattr(sys, "argv", ["verify_signing"])
    value = _token(sub="private-fixture") if valid else _token(OTHER_EC_KEY)
    monkeypatch.setattr(sys, "stdin", io.TextIOWrapper(io.BytesIO(value.encode())))
    assert gate.main() == (0 if valid else 1)
    output = capsys.readouterr()
    assert output.out == ("verified-ES256\n" if valid else "rejected\n")
    assert not output.err
