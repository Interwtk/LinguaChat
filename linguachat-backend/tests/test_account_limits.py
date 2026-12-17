"""G5. Real separate processes, temporary file, synthetic identities and no network."""
from contextlib import contextmanager
from multiprocessing import get_context
import os
import sqlite3

import pytest
from starlette.datastructures import State

from ai.admission import Admission
from app.auth.account_limits import RequestLimits
from app.services.quota_store import SharedQuotaStore
from tests.test_token_verify import (
    ROUTES, _bearer, _chat, _clean, _status, client, required,
)


class TestConflict(Exception):
    __test__ = False


class StoreDouble:
    """Small optimistic transaction double. SQLite is only used by this test."""
    def __init__(self, path):
        self.path = path
        self.seconds = 1000
        self.reject = False

    @contextmanager
    def pipeline(self, transaction):
        assert transaction is True
        db = sqlite3.connect(self.path, timeout=8, isolation_level=None)
        try:
            yield Pipeline(db, self)
        finally:
            db.close()


class Pipeline:
    def __init__(self, db, store):
        self.db, self.store = db, store
        self.pending = []

    def time(self):
        return self.store.seconds, 0

    def read(self, name):
        return self.db.execute("SELECT revision, value FROM records WHERE key=?", (name,)).fetchone()

    def watch(self, *names):
        self.snapshot = {key: self.read(key) for key in names}

    def mget(self, names):
        return [self.snapshot[k][1] if self.snapshot[k] else None for k in names]

    def multi(self):
        self.pending = []

    def set(self, name, value, ex):
        assert name.startswith("{lc-quota}:") and ex in (180, 172800)
        self.pending.append((name, value))

    def execute(self):
        self.db.execute("BEGIN IMMEDIATE")
        if self.store.reject or any(self.read(k) != v for k, v in self.snapshot.items()):
            raise TestConflict("fixture conflict")
        for name, value in self.pending:
            row = self.snapshot[name]
            self.db.execute("INSERT OR REPLACE INTO records VALUES(?,?,?)", (name, row[0] + 1 if row else 1, value))
        self.db.commit()
        return [True] * len(self.pending)


@pytest.fixture
def db_path(tmp_path):
    path = tmp_path / "quotas.db"
    db = sqlite3.connect(path)
    db.execute("CREATE TABLE records (key TEXT PRIMARY KEY, revision INTEGER, value TEXT)")
    db.close()
    return path


def _race(path, barrier, result, kind):
    store = SharedQuotaStore(StoreDouble(path))
    barrier.wait(timeout=20)
    try:
        if kind == "requests":
            with RequestLimits(store, per_minute=1).reserve("student-a") as delay:
                admitted = delay == 0
        else:
            policy = Admission(store, {("model", "chat"): 1}, daily_budget=1, account_budget=1)
            with policy("student-a", "chat", "model", 100, 300) as allowed:
                admitted = allowed
    except TestConflict:
        admitted = False
    result.put((os.getpid(), admitted))


@pytest.mark.parametrize("kind", ["requests", "ai"])
def test_only_one_worker_consumes_the_last_slot(db_path, kind):
    ctx = get_context("spawn")
    barrier, result = ctx.Barrier(2), ctx.Queue()
    workers = [ctx.Process(target=_race, args=(db_path, barrier, result, kind)) for _ in range(2)]
    for worker in workers:
        worker.start()
    try:
        outcomes = [result.get(timeout=40) for _ in workers]
        assert len({pid for pid, _ in outcomes}) == 2
        assert sum(granted for _, granted in outcomes) == 1
        for worker in workers:
            worker.join(10)
            assert worker.exitcode == 0
    finally:
        for worker in workers:
            if worker.is_alive():
                worker.terminate()
                worker.join(5)
        result.close()


@pytest.mark.parametrize("call", ROUTES)
def test_all_protected_routes_share_the_verified_accounts_window(required, monkeypatch, db_path, call):
    redis = StoreDouble(db_path)
    policy = RequestLimits(SharedQuotaStore(redis), per_minute=1)
    monkeypatch.setattr(client.app, "state", State({"request_limits": policy}))
    assert _chat(_bearer(), user_id="someone-else", role="admin").status_code == 200
    response = call(_bearer())
    assert response.status_code == 429 and response.headers["retry-after"] == "60"
    assert _chat(_bearer("account-b"), user_id="account-a").status_code == 200
    redis.seconds += 59
    assert _status(_bearer()).status_code == 429
    redis.seconds += 1
    assert call(_bearer()).status_code == 200
    assert b"account-a" not in db_path.read_bytes()


def test_two_instances_block_overlap_and_release_after_error(db_path):
    first, second = [RequestLimits(SharedQuotaStore(StoreDouble(db_path)), concurrency=1) for _ in range(2)]
    with pytest.raises(ValueError):
        with first.reserve("a") as delay:
            assert delay == 0
            with second.reserve("a") as blocked:
                assert blocked == 1
            with second.reserve("b") as independent:
                assert independent == 0
            raise ValueError("application failure")
    with second.reserve("a") as retry:
        assert retry == 0


def test_unavailable_or_conflicting_store_cannot_grant_access(required, monkeypatch, db_path):
    monkeypatch.setenv("LINGUACHAT_REQUIRE_ACCOUNT_LIMITS", "true")
    assert _status().status_code == 401
    assert _status(_bearer()).status_code == 503
    redis = StoreDouble(db_path)
    redis.reject = True
    policy = RequestLimits(SharedQuotaStore(redis))
    monkeypatch.setattr(client.app, "state", State({"request_limits": policy}))
    response = _status(_bearer())
    assert response.status_code == 503 and response.headers["retry-after"] == "5"
    assert "conflict" not in response.text
    redis.reject = False
    assert _status(_bearer()).status_code == 200
