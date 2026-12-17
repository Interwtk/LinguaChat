"""Shared transaction adapter for RequestLimits and Admission.

Inject an authorized Redis-compatible client with WATCH, MULTI and server
time. No connection, key, dependency or service is provisioned here. Require
TLS, bounded timeouts, isolated ACLs and no eviction before deployment.
Exhausted contention denies admission. Never substitute worker memory.
"""
from contextlib import contextmanager
from copy import deepcopy
import json


def _conflict(exc):
    # The deployed local-only entrypoint has no Redis dependency.
    try:
        from redis.exceptions import WatchError
    except ImportError:
        return False
    return isinstance(exc, WatchError) and not (exc.__context__ or exc.__cause__)


def transact(store, keys, ttl, operation):
    """Retry only a contested WATCH. The callback must be free of side effects."""
    for attempt in range(8):
        try:
            with store.transaction(*keys, ttl=ttl) as (now, records):
                return operation(now, records)
        except Exception as exc:
            # Connection loss during WATCH can wrap an ambiguous commit.
            if attempt == 7 or not _conflict(exc):
                raise


class SharedQuotaStore:
    def __init__(self, client):
        self.client = client

    @contextmanager
    def transaction(self, *keys, ttl):
        # One cluster slot for atomic account and global cost reservations.
        names = {key: "{lc-quota}:" + key for key in keys}
        with self.client.pipeline(transaction=True) as pipe:
            pipe.watch(*names.values())
            seconds, micros = pipe.time()
            raw = pipe.mget(list(names.values()))
            records = {key: json.loads(data) for key, data in zip(keys, raw, strict=True) if data is not None}
            initial = deepcopy(records)
            yield seconds + micros / 1_000_000, records
            changed = {k: v for k, v in records.items() if k not in initial or initial[k] != v}
            if not changed:
                return
            pipe.multi()
            for key, value in changed.items():
                pipe.set(names[key], json.dumps(value, allow_nan=False), ex=ttl)
            replies = pipe.execute()
            if len(replies) != len(changed) or not all(item is True for item in replies):
                raise RuntimeError("unconfirmed quota transaction")
