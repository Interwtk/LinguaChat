"""Sign-in tokens — who is calling, once the owner turns that on.

OFF unless LINGUACHAT_AUTH_REQUIRED=true. Off, nothing here runs: no header is
read, no key is fetched, and every route answers as it always did.

On, /chat, /chat/forget and the Premium routes need
`Authorization: Bearer <token>`, and the token's `sub` is the only identity the
server believes. Whatever a request body says about who it is stays ignored.

Verification uses PUBLIC keys only, from the JWKS document named by
LINGUACHAT_AUTH_JWKS_URL. This module holds no credential, reaches no database
and uses no SDK of the auth provider. It only answers "did the issuer sign this,
for us, and is it still good?". A token signed with a shared secret (HS*) cannot
be checked here, and that is deliberate: accepting one would put a secret able
to mint sign-ins on this server.

Failures deny access. Invalid credentials return 401. A temporary outage of
the key or session authority returns 503 without triggering a new login.

A valid signature is not enough. The token must also speak for a signed-in
account of THIS project:
- `role` must be exactly "authenticated". "anon", the server role, any other
  role, or none at all is refused.
- the auth provider gives anonymous sign-ins that same role, so `role` alone
  does not tell them apart: `is_anonymous` must be present and exactly `false`.
  Missing (an older token format), `true`, or anything that is not the boolean
  `false` is refused; an `amr` entry with the method "anonymous" is refused
  too. The safe default for an unknown format is to refuse, so the claim shape
  of a real token is checked before the switch is ever turned on
  (scripts/token_shape.py).
- issuer and audience are exact, `exp` is required, and the key comes from the
  project's own key set.
"""
from __future__ import annotations

import json
import logging
import os
import time
import urllib.request
from urllib.parse import urlsplit
from threading import Lock
from typing import Callable

import jwt
from fastapi import HTTPException, Request

logger = logging.getLogger("linguachat.auth")

# Asymmetric only. The list is fixed here, never read from a token or from the
# environment: choosing the algorithm is how `none` and HS* confusion get in.
ALLOWED_ALGORITHMS = ("ES256", "RS256")
LEEWAY_SECONDS = 30
MAX_TOKEN_LENGTH = 8192
MAX_LIFETIME_SECONDS = 3600
MAX_SUBJECT_LENGTH = 128  # what a Premium pass accepts as `sub`

# How long a fetched key may be trusted, and how often a key the set does not
# have (or a failed fetch) may cost a new request. Random `kid`s therefore reach
# the issuer at most once per interval, however many are sent.
KEY_MAX_AGE_SECONDS = 10 * 60
REFETCH_INTERVAL_SECONDS = 60
FETCH_TIMEOUT_SECONDS = 3
MAX_JWKS_BYTES = 64 * 1024
MAX_KEYS = 16


REQUIRED_CLAIMS = ("exp", "iat", "iss", "aud", "sub", "role", "is_anonymous", "session_id")
ACCOUNT_ROLE = "authenticated"


class TokenRejected(Exception):
    """The reason is for the log. The caller only ever learns "sign in"."""


class AuthorityUnavailable(TokenRejected):
    """Access is denied, but the user's session may still be valid."""


def _signed_in_account(claims: dict) -> None:
    """Refuse a verified token that does not belong to a signed-in, non-anonymous account."""
    if claims.get("role") != ACCOUNT_ROLE:
        raise TokenRejected("role")
    # `is False`, not falsy: "false", 0, None and a missing claim are all refused
    if claims.get("is_anonymous") is not False:
        raise TokenRejected("anonymous")
    methods = claims.get("amr")
    if "amr" in claims and not isinstance(methods, list):
        raise TokenRejected("methods")
    if isinstance(methods, list) and any(
            (isinstance(entry, dict) and entry.get("method") == "anonymous") or entry == "anonymous" for entry in methods):
        raise TokenRejected("anonymous")


def _usable_keys(document) -> dict[str, jwt.PyJWK]:
    """The signing keys we may use, by `kid`. A symmetric or private key is not one."""
    entries = document.get("keys") if isinstance(document, dict) else None
    usable: dict[str, jwt.PyJWK] = {}
    for entry in (entries if isinstance(entries, list) else [])[:MAX_KEYS]:
        if not isinstance(entry, dict) or not isinstance(entry.get("kid"), str):
            continue
        if entry.get("use", "sig") != "sig" or "d" in entry or not entry["kid"].strip():
            continue
        if "key_ops" in entry and (not isinstance(entry["key_ops"], list) or "verify" not in entry["key_ops"]):
            continue
        try:
            key = jwt.PyJWK.from_dict(entry)
        except (jwt.PyJWTError, TypeError, ValueError, KeyError):
            continue
        if key.algorithm_name in ALLOWED_ALGORITHMS:
            if entry["kid"] in usable:
                return {}  # ambiguous key identity
            usable[entry["kid"]] = key
    return usable


class KeyCache:
    def __init__(self, fetch: Callable[[], dict], *, max_age: float = KEY_MAX_AGE_SECONDS,
                 refetch_interval: float = REFETCH_INTERVAL_SECONDS, clock=time.monotonic):
        self.max_age = max_age
        self.refetch_interval = refetch_interval
        self._fetch = fetch
        self._clock = clock
        self._keys: dict[str, jwt.PyJWK] = {}
        self._fetched_at: float | None = None
        self._tried_at: float | None = None
        self._lock = Lock()
        self._fetch_failed = False

    def find(self, kid: str) -> jwt.PyJWK | None:
        # The lock is held across the fetch on purpose: a request arriving during
        # a refresh waits for its result (a few seconds at worst) rather than
        # being refused while the keys are being renewed.
        with self._lock:
            now = self._clock()
            if self._fetched_at is not None and now - self._fetched_at >= self.max_age:
                # Too old to trust, even if the refetch below fails: a key the
                # issuer withdrew must not outlive an outage.
                self._keys, self._fetched_at = {}, None
            if kid not in self._keys and (self._tried_at is None or now - self._tried_at >= self.refetch_interval):
                self._tried_at = now
                try:
                    keys = _usable_keys(self._fetch())
                except Exception as error:  # whatever went wrong, the answer is "no key"
                    self._fetch_failed = True
                    logger.warning("sign-in keys could not be fetched: %s", type(error).__name__)
                else:
                    # A successful empty rotation withdraws previously cached keys.
                    self._keys, self._fetched_at = keys, now
                    self._fetch_failed = False
            if kid not in self._keys and self._fetch_failed:
                raise AuthorityUnavailable("key_source_unavailable")
            return self._keys.get(kid)


class TokenVerifier:
    def __init__(self, issuer: str, audience: str, fetch: Callable[[], dict], *, clock=time.monotonic):
        self.issuer = issuer
        self.audience = audience
        self.keys = KeyCache(fetch, clock=clock)

    def subject(self, token: str | None, *, active_session=None) -> str:
        """The account a valid token speaks for, or TokenRejected."""
        if not isinstance(token, str) or not token or len(token) > MAX_TOKEN_LENGTH:
            raise TokenRejected("malformed")
        try:
            header = jwt.get_unverified_header(token)
        except (jwt.PyJWTError, TypeError, ValueError, RecursionError):
            raise TokenRejected("malformed") from None
        algorithm, kid = header.get("alg"), header.get("kid")
        if algorithm not in ALLOWED_ALGORITHMS:
            raise TokenRejected("algorithm")
        if not isinstance(kid, str) or not kid.strip() or len(kid) > 256:
            raise TokenRejected("no_key_id")
        key = self.keys.find(kid)
        if key is None:
            raise TokenRejected("unknown_key")
        if key.algorithm_name != algorithm:
            raise TokenRejected("algorithm")
        try:
            claims = jwt.decode(token, key.key, algorithms=[algorithm], issuer=self.issuer, audience=self.audience,
                                leeway=LEEWAY_SECONDS, options={"require": list(REQUIRED_CLAIMS), "strict_aud": True})
        except (jwt.PyJWTError, TypeError, ValueError, OverflowError, RecursionError) as error:
            raise TokenRejected(type(error).__name__) from None
        _signed_in_account(claims)
        subject = claims.get("sub")
        sid = claims["session_id"]
        for value in (subject, sid):
            if not isinstance(value, str) or not 0 < len(value) <= MAX_SUBJECT_LENGTH or not value.isprintable() or value.strip() != value:
                raise TokenRejected("identity")
        issued, expires = claims["iat"], claims["exp"]
        if (type(issued) is not int or type(expires) is not int
                or not 0 < expires - issued <= MAX_LIFETIME_SECONDS):
            raise TokenRejected("lifetime")
        if active_session is not None:
            try:
                if getattr(active_session, "issuer", self.issuer) != self.issuer:
                    raise AuthorityUnavailable("session_source_mismatch")
                active = active_session(subject, sid)
            except Exception:
                raise AuthorityUnavailable("session_unavailable") from None
            if active is False:
                raise TokenRejected("session_closed")
            if active is not True:
                raise AuthorityUnavailable("session_unavailable")
        return subject


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        raise ValueError("key source redirect refused")


def _fetch_jwks(url: str) -> dict:
    request = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": "linguachat-backend"})
    with urllib.request.build_opener(_NoRedirect()).open(request, timeout=FETCH_TIMEOUT_SECONDS) as answer:
        body = answer.read(MAX_JWKS_BYTES + 1)
    if len(body) > MAX_JWKS_BYTES:
        raise ValueError("key set too large")
    return json.loads(body)


_verifiers: dict[tuple[str, str, str], TokenVerifier] = {}


def auth_required() -> bool:
    return os.getenv("LINGUACHAT_AUTH_REQUIRED", "").strip().lower() == "true"


def _verifier() -> TokenVerifier:
    issuer = os.getenv("LINGUACHAT_AUTH_ISSUER", "").strip()
    audience = os.getenv("LINGUACHAT_AUTH_AUDIENCE", "").strip()
    url = os.getenv("LINGUACHAT_AUTH_JWKS_URL", "").strip()
    try:
        source = urlsplit(issuer)
        host = source.hostname
    except ValueError:
        raise TokenRejected("not_configured") from None
    if (source.scheme != "https" or not host or source.netloc != host or "." not in host
            or source.query or source.fragment or "\\" in issuer or not issuer.isprintable()
            or issuer != f"https://{host}{source.path}" or source.path.endswith("/")
            or audience != ACCOUNT_ROLE or url != issuer + "/.well-known/jwks.json"):
        raise TokenRejected("not_configured")
    settings = (issuer, audience, url)
    if settings not in _verifiers:
        _verifiers[settings] = TokenVerifier(issuer, audience, lambda: _fetch_jwks(url))
    return _verifiers[settings]


def reset_verifiers_for_tests() -> None:
    _verifiers.clear()


def _bearer(request: Request) -> str | None:
    values = request.headers.getlist("authorization")
    if len(values) != 1:
        return None
    scheme, _, token = values[0].partition(" ")
    return token.strip() if scheme.lower() == "bearer" else None


def verified_subject(request: Request) -> str | None:
    """FastAPI dependency: the verified account, or None while the switch is off."""
    if not auth_required():
        return None
    try:
        # A deployed verifier may never silently fall back to signature-only.
        # The future trusted adapter must consult shared state on every request.
        check = None
        policy = os.getenv("LINGUACHAT_AUTH_REQUIRE_LIVE_SESSION", "false").strip().lower()
        if os.getenv("VERCEL") == "1" or policy != "false":
            check = getattr(request.app.state, "session_is_active", None)
            if not callable(check):
                def check(*_):
                    raise AuthorityUnavailable("session_unavailable")
        return _verifier().subject(_bearer(request), active_session=check)
    except AuthorityUnavailable:
        raise HTTPException(503, "verification_unavailable", headers={"Retry-After": "5"}) from None
    except TokenRejected as rejected:
        logger.info("sign-in token rejected: %s", rejected)
        raise HTTPException(status_code=401, detail="sign_in_required", headers={"WWW-Authenticate": "Bearer"}) from None
