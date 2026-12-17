"""token_shape — is a real access token one the backend would accept? Shape only.

Use only in an authorized, private validation environment:

    python linguachat-backend/scripts/token_shape.py  # stdin from a trusted private pipe

The token is read from standard input (never an argument, so it stays out of
the shell history). Nothing is verified and nothing leaves the machine. The
output shows selected compatibility indicators: algorithm,
whether a key id is present, role, audience, is_anonymous, sign-in methods,
issuer path and lifetime. It never prints the subject, e-mail, phone,
metadata, session id or signature. Do not paste the token in a chat.

Exit 0: the shape matches what app/auth/token_verify.py accepts.
Exit 1: something would be refused; the reasons are listed.
"""
from __future__ import annotations

import base64
import json
import re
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
    if len(token.strip()) > 8192:
        return {}, ["oversized token"]
    pieces = token.strip().split(".")
    if len(pieces) != 3:
        return {}, ["not a JWT (three dot-separated parts expected)"]
    try:
        header, claims = _part(pieces[0]), _part(pieces[1])
    except (ValueError, UnicodeError, RecursionError):
        return {}, ["header or payload is not readable JSON"]
    methods = claims.get("amr")
    try:
        issuer = urlparse(claims.get("iss") if isinstance(claims.get("iss"), str) else "")
    except ValueError:
        return {}, ["invalid issuer"]
    host = issuer.hostname or ""
    method_list = [m.get("method") if isinstance(m, dict) else m for m in methods] if isinstance(methods, list) else []
    report = {
        "alg": header.get("alg") if header.get("alg") in (*ALLOWED_ALGORITHMS, "HS256") else "other",
        "kid_present": isinstance(header.get("kid"), str) and 0 < len(header["kid"].strip()) <= 256,
        "role": claims.get("role") if claims.get("role") in ("authenticated", "anon") else "other",
        "aud": "authenticated" if claims.get("aud") == "authenticated" else "other",
        "is_anonymous": claims.get("is_anonymous") if type(claims.get("is_anonymous")) is bool else "unknown",
        "amr_methods": [m if m in ("anonymous", "password", "oauth", "otp") else "other" for m in method_list],
        "iss_host": host if re.fullmatch(r"[a-z0-9-]+\.example\.test", host) else "<redacted>",
        "iss_path": "/auth/v1" if issuer.path == "/auth/v1" else "other",
        "session_id_present": bool(claims.get("session_id")),
        "lifetime_seconds": (claims["exp"] - claims["iat"]) if type(claims.get("exp")) is int and type(claims.get("iat")) is int else None,
    }
    problems = []
    if report["alg"] not in ALLOWED_ALGORITHMS:
        problems.append(f"alg {report['alg']!r}: not verifiable with public keys (JWKS). See G3: signing-key migration or verification through the auth server")
    if not report["kid_present"]:
        problems.append("no kid in the header: the key cannot be chosen from the key set")
    for claim in ("exp", "iat", "iss", "aud", "sub", "role", "is_anonymous", "session_id"):
        if claim not in claims:
            problems.append(f"claim {claim!r} missing: refused")
    if claims.get("role") != "authenticated":
        problems.append(f"role {report['role']!r}: only 'authenticated' is accepted")
    if report["aud"] != "authenticated":
        problems.append("invalid audience")
    if not 0 < (report["lifetime_seconds"] or 0) <= 3600:
        problems.append("invalid token lifetime")
    if "amr" in claims and not isinstance(methods, list):
        problems.append("invalid amr")
    for field in ("sub", "session_id"):
        value = claims.get(field)
        if not isinstance(value, str) or not 0 < len(value) <= 128 or not value.isprintable() or value.strip() != value:
            problems.append("invalid " + field)
    if issuer.scheme != "https" or not host or issuer.netloc != host or issuer.query or issuer.fragment:
        problems.append("invalid issuer")
    if "is_anonymous" in claims and claims.get("is_anonymous") is not False:
        problems.append("is_anonymous must be the boolean false")
    if report["amr_methods"] and "anonymous" in report["amr_methods"]:
        problems.append("an anonymous sign-in method is listed: refused")
    if report["iss_path"] is not None and report["iss_path"].rstrip("/") != "/auth/v1":
        problems.append(f"issuer path {report['iss_path']!r}: LINGUACHAT_AUTH_ISSUER must be set to this exact issuer")
    return report, problems


def main() -> int:
    token = sys.stdin.read(8194)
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
