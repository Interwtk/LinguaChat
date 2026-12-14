"""Shared transaction adapter for RequestLimits and Admission.

Inject an authorized Redis-compatible client with WATCH, MULTI and server
time. No connection, key, dependency or service is provisioned here. Require
TLS, bounded timeouts, isolated ACLs and no eviction before deployment.
A transaction conflict denies admission. Never substitute worker memory.
"""
from contextlib import contextmanager
import json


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
            yield seconds + micros / 1_000_000, records
            pipe.multi()
            for key, value in records.items():
                pipe.set(names[key], json.dumps(value, allow_nan=False), ex=ttl)
            replies = pipe.execute()
            if len(replies) != len(records) or not all(item is True for item in replies):
                raise RuntimeError("unconfirmed quota transaction")
