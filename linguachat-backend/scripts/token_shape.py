"""token_shape — is a real access token one the backend would accept? Shape only.

Run on your own machine, before the switch is ever turned on:

    python linguachat-backend/scripts/token_shape.py < token.txt

The token is read from standard input (never an argument, so it stays out of
the shell history). Nothing is verified and nothing leaves the machine. The
output names the claims and shows only what decides compatibility: algorithm,
whether a key id is present, role, audience, is_anonymous, sign-in methods,
issuer host and lifetime. It never prints the subject, e-mail, phone,
metadata, session id or signature. Do not paste the token in a chat.

Exit 0: the shape matches what app/auth/token_verify.py accepts.
Exit 1: something would be refused; the reasons are listed.
"""
from __future__ import annotations

import base64
import json
import sys
from urllib.parse import urlparse

ALLOWED_ALGORITHMS = ("ES256", "RS256")


def _part(segment: str) -> dict:
    padded = segment + "=" * (-len(segment) % 4)
    value = json.loads(base64.urlsafe_b64decode(padded.encode("ascii")))
    if not isinstance(value, dict):
        raise ValueError("not an object")
    return value


def shape(token: str) -> tuple[dict, list[str]]:
    pieces = token.strip().split(".")
    if len(pieces) != 3:
        return {}, ["not a JWT (three dot-separated parts expected)"]
    try:
        header, claims = _part(pieces[0]), _part(pieces[1])
    except (ValueError, UnicodeError):
        return {}, ["header or payload is not readable JSON"]
    methods = claims.get("amr")
    report = {
        "alg": header.get("alg"),
        "kid_present": isinstance(header.get("kid"), str) and bool(header.get("kid")),
        "claims": sorted(claims),
        "role": claims.get("role"),
        "aud": claims.get("aud"),
        "is_anonymous": claims.get("is_anonymous", "<missing>"),
        "amr_methods": [m.get("method") if isinstance(m, dict) else m for m in methods] if isinstance(methods, list) else None,
        "iss_host": urlparse(claims["iss"]).hostname if isinstance(claims.get("iss"), str) else None,
        "iss_path": urlparse(claims["iss"]).path if isinstance(claims.get("iss"), str) else None,
        "session_id_present": "session_id" in claims,
        "lifetime_seconds": (claims["exp"] - claims["iat"]) if isinstance(claims.get("exp"), int) and isinstance(claims.get("iat"), int) else None,
    }
    problems = []
    if report["alg"] not in ALLOWED_ALGORITHMS:
        problems.append(f"alg {report['alg']!r}: not verifiable with public keys (JWKS). See G3: signing-key migration or verification through the auth server")
    if not report["kid_present"]:
        problems.append("no kid in the header: the key cannot be chosen from the key set")
    for claim in ("exp", "iss", "aud", "sub", "role", "is_anonymous"):
        if claim not in claims:
            problems.append(f"claim {claim!r} missing: refused")
    if claims.get("role") != "authenticated":
        problems.append(f"role {claims.get('role')!r}: only 'authenticated' is accepted")
    if "is_anonymous" in claims and claims.get("is_anonymous") is not False:
        problems.append(f"is_anonymous {claims.get('is_anonymous')!r}: only the boolean false is accepted")
    if report["amr_methods"] and "anonymous" in report["amr_methods"]:
        problems.append("an anonymous sign-in method is listed: refused")
    if report["iss_path"] is not None and report["iss_path"].rstrip("/") != "/auth/v1":
        problems.append(f"issuer path {report['iss_path']!r}: LINGUACHAT_AUTH_ISSUER must be set to this exact issuer")
    return report, problems


def main() -> int:
    token = sys.stdin.read()
    report, problems = shape(token)
    print(json.dumps(report, indent=2, ensure_ascii=False))
    if problems:
        print("\nWould be REFUSED:")
        for problem in problems:
            print(f"- {problem}")
        return 1
    print("\nShape compatible with the backend verifier (signature not checked here).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
