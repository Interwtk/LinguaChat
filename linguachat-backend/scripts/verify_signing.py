"""Offline G3 gate. Only a trusted operator can supply the independent public keys."""
import json
import os
import sys

import jwt

from app.auth.token_verify import (
    ACCOUNT_ROLE, MAX_JWKS_BYTES, MAX_TOKEN_LENGTH, TokenVerifier, _verifier,
)


def verify(token, public_keys):
    """Return a fixed verdict only. No network, output of claims or session grant."""
    if not isinstance(token, str) or not 0 < len(token) <= MAX_TOKEN_LENGTH:
        return "rejected"
    try:
        alg = jwt.get_unverified_header(token).get("alg")
        if alg == "HS256":
            return "unverified-symmetric-header"
        configured = _verifier()  # validate the independently pinned issuer and key URL
        if not isinstance(public_keys, dict) or not isinstance(public_keys.get("keys"), list):
            return "rejected"
        for key in public_keys["keys"]:
            if not isinstance(key, dict) or key.get("kty") not in {"EC", "RSA"} or any(
                p in key for p in ("k", "d", "p", "q", "dp", "dq", "qi", "oth")
            ):
                return "rejected"
        offline = TokenVerifier(configured.issuer, ACCOUNT_ROLE, lambda: public_keys)
        offline.subject(token)
        return "verified-" + alg
    except Exception:
        return "rejected"


def main():
    verdict = "rejected"
    try:
        # No token argument, browser, interactive terminal or redirect to a live endpoint.
        if not sys.stdin.isatty() and len(sys.argv) == 1:
            with open(os.environ["LC_TRUSTED_PUBLIC_JWKS"], "rb") as stream:
                data = stream.read(MAX_JWKS_BYTES + 1)
            if len(data) <= MAX_JWKS_BYTES:
                line = sys.stdin.buffer.readline(MAX_TOKEN_LENGTH + 2)
                verdict = verify(line.rstrip(b"\n").decode("ascii"), json.loads(data))
    except Exception:
        pass
    print(verdict)
    return 0 if verdict in {"verified-ES256", "verified-RS256"} else 1


if __name__ == "__main__":
    raise SystemExit(main())
