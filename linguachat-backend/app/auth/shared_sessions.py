"""Trusted server composition. No automatic activation, credentials or grants."""
from hashlib import sha256
import json

from ai.admission import Admission
from app.auth.account_limits import RequestLimits
from app.auth.token_verify import MAX_LIFETIME_SECONDS, LEEWAY_SECONDS
from app.services.quota_store import SharedQuotaStore

DENY_SECONDS = MAX_LIFETIME_SECONDS + 2 * LEEWAY_SECONDS + 60


class SessionAuthority:
    """The authoritative source must bind both account and session to this issuer.

    True means active, False means definitively revoked. Raise or return None
    on uncertainty. Never cache a grant. The durable source also owns logout.
    """
    def __init__(self, client, issuer, lookup):
        if not issuer or not callable(lookup):
            raise ValueError("missing trusted source")
        self.client, self.issuer, self.lookup = client, issuer, lookup

    def _key(self, subject, sid):
        raw = json.dumps([self.issuer, subject, sid]).encode()
        return "{lc-session}:closed:" + sha256(raw).hexdigest()

    def revoke(self, subject, sid):
        if self.client.set(self._key(subject, sid), "1", ex=DENY_SECONDS) is not True:
            raise RuntimeError("revocation not confirmed")

    def __call__(self, subject, sid):
        key = self._key(subject, sid)
        if self.client.get(key) is not None:
            return False
        status = self.lookup(subject, sid)
        if status is False:
            self.revoke(subject, sid)
            return False
        if status is not True:
            raise RuntimeError("session source unavailable")
        # A revocation committed during lookup wins over a stale response.
        return self.client.get(key) is None


def bind_shared_security(app, client, issuer, lookup):
    """Supply a trusted source and one primary with timeouts. No paid policy."""
    authority = SessionAuthority(client, issuer, lookup)
    store = SharedQuotaStore(client)
    app.state.request_limits = RequestLimits(store)
    app.state.reserve_ai = Admission(store, {})
    app.state.session_is_active = authority
    return authority
