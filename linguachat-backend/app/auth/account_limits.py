"""A single rolling window across all four authenticated routes."""
from contextlib import ExitStack, contextmanager
import hashlib
import logging
import math
import os
from uuid import uuid4

from app.services.quota_store import transact

from fastapi import Depends, HTTPException, Request

from app.auth.token_verify import verified_subject

logger = logging.getLogger("linguachat.limits")


class RequestLimits:
    def __init__(self, store, *, per_minute=60, concurrency=4):
        if not (1 <= per_minute <= 1000 and 1 <= concurrency <= 64):
            raise ValueError("invalid account policy")
        self.store = store
        self.per_minute = per_minute
        self.concurrency = concurrency

    @contextmanager
    def reserve(self, subject):
        key = "requests:v1:" + hashlib.sha256(subject.encode()).hexdigest()
        slot = uuid4().hex

        def claim(now, records):
            retry = 0
            user = records.get(key, {})
            recent = [start for start in user.get("recent", []) if start > now - 60]
            slots = {k: end for k, end in user.get("slots", {}).items() if end > now}
            if len(recent) >= self.per_minute:
                retry = max(1, math.ceil(min(recent) + 60 - now))
            elif len(slots) >= self.concurrency:
                retry = 1
            else:
                slots[slot] = now + 120
                records[key] = {"recent": [*recent, now], "slots": slots}
            return retry

        def release(_now, records):
            records.get(key, {}).get("slots", {}).pop(slot, None)

        retry = transact(self.store, (key,), 180, claim)
        try:
            yield retry
        finally:
            if not retry:
                # A failed release must not turn a successful mutation into
                # an apparent failure and encourage resubmission. Slots expire.
                try:
                    transact(self.store, (key,), 180, release)
                except Exception:
                    logger.warning("request slot release deferred to expiry")


def admitted_subject(request: Request, subject: str | None = Depends(verified_subject)):
    if subject is None:
        yield None
        return
    policy = getattr(request.app.state, "request_limits", None)
    strict = (os.getenv("VERCEL") == "1" or
              os.getenv("LINGUACHAT_REQUIRE_ACCOUNT_LIMITS", "false").strip().lower() != "false")
    if policy is None and not strict:
        yield subject
        return
    with ExitStack() as stack:
        try:
            delay = stack.enter_context(policy.reserve(subject))
            if type(delay) is not int or delay < 0:
                raise ValueError("invalid limit decision")
        except Exception:
            raise HTTPException(503, "limits_unavailable", headers={"Retry-After": "5"}) from None
        if delay:
            raise HTTPException(429, "account_limit", headers={"Retry-After": str(delay)})
        yield subject
