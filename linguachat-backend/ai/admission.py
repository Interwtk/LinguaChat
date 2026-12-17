"""Optional server admission policy. Nothing here provisions or activates a store.

A store transaction loads and atomically commits all named records or raises,
with a shared clock and expiry. Readers on every instance must serialize on the
same keys. Never install the test double as an application store.
"""
from contextlib import contextmanager
import logging
from hashlib import sha256
from uuid import uuid4

from app.services.quota_store import transact

from ai.remote_budget import MAX_INPUT_BYTES, OUTPUT_LIMITS


class Admission:
    """Costs are integer upper bounds per call supplied by a reviewed price policy.

    A reservation charges the whole bound, even on timeout. No positive default.
    Slots are released on exit or expire after a crashed worker. Historical
    counters expire independently from leases. The store supplies server UTC.
    """
    def __init__(self, store, prices, *, daily_budget=0, account_budget=0,
                 per_minute=6, concurrency=1):
        if (any(type(n) is not int or n < 0 for n in (daily_budget, account_budget))
                or type(per_minute) is not int or not 1 <= per_minute <= 1000
                or type(concurrency) is not int or not 1 <= concurrency <= 64):
            raise ValueError("invalid AI policy")
        self.store = store
        self.prices = dict(prices)
        self.daily = daily_budget
        self.account = account_budget
        self.rate = per_minute
        self.slots = concurrency

    @contextmanager
    def __call__(self, subject, kind, model, size, cap):
        cost = self.prices.get((model, kind))
        if (not subject or type(cost) is not int or cost <= 0 or not 0 < size <= MAX_INPUT_BYTES
                or kind not in OUTPUT_LIMITS or cap != OUTPUT_LIMITS[kind]):
            yield False
            return
        key = "ai:v1:" + sha256(subject.encode()).hexdigest()
        global_key = "ai:v1:total"
        lease = uuid4().hex

        def claim(now, records):
            # Keep only the current day, the sliding minute and active leases.
            day = int(now // 86400)
            total = records.get(global_key, {})
            user = records.get(key, {})
            total_used = total.get("used", 0) if total.get("day") == day else 0
            user_used = user.get("used", 0) if user.get("day") == day else 0
            recent = [at for at in user.get("recent", []) if at > now - 60]
            leases = {k: end for k, end in user.get("leases", {}).items() if end > now}
            if (total_used + cost <= self.daily and user_used + cost <= self.account
                    and len(recent) < self.rate and len(leases) < self.slots):
                leases[lease] = now + 120
                records[global_key] = {"day": day, "used": total_used + cost}
                records[key] = {"day": day, "used": user_used + cost,
                                "recent": [*recent, now], "leases": leases}
                return True
            return False

        def release(_now, records):
            records.get(key, {}).get("leases", {}).pop(lease, None)

        allowed = transact(self.store, (global_key, key), 172800, claim)
        try:
            yield allowed
        finally:
            if allowed:
                try:
                    transact(self.store, (key,), 172800, release)
                except Exception:
                    # The debit already committed. Expiry reclaims this slot.
                    logging.getLogger(__name__).warning("AI slot release deferred to expiry")
