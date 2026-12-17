"""Linux QA uses disposable real Redis clients and a private Unix socket only."""
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from threading import Barrier
import time
from uuid import uuid4

import pytest
import redis
from starlette.datastructures import State

from ai.admission import Admission
from app.auth.account_limits import RequestLimits
from app.auth.shared_sessions import SessionAuthority, bind_shared_security
from app.services.quota_store import SharedQuotaStore
from tests.test_token_verify import ISSUER, _bearer, _clean, _status, client, required

# docker-library/repo-info, repos/redis/remote/7.4-alpine.md
IMAGE = "redis@sha256:7f7d30b7fdd09467bac58198a1f166dd69789d348d4fe859cccb20e0cf287fbe"


@pytest.fixture(scope="module")
def redis_socket():
    ci = os.environ.get("GITHUB_ACTIONS") == "true"
    if not ci and os.environ.get("LC_QA_REDIS") != "1":
        pytest.skip("explicitly enable the isolated Unix socket fixture on Linux")
    with tempfile.TemporaryDirectory(prefix="lc-redis-", dir="/tmp") as folder:
        sock = str(Path(folder) / "qa.sock")
        args = ["redis-server", "--port", "0", "--bind", "127.0.0.1", "--unixsocket", sock,
                "--unixsocketperm", "700", "--save", "", "--appendonly", "no", "--dir", folder]
        process = None
        container = None
        try:
            if shutil.which("redis-server"):
                process = subprocess.Popen(args, cwd=folder, stdout=subprocess.DEVNULL)
            else:
                name = "lc-qa-" + uuid4().hex
                subprocess.run(["docker", "run", "--rm", "-d", "--name", name, "--network=none",
                                "--security-opt=no-new-privileges", "--cap-drop=ALL", "--read-only",
                                "--user", f"{os.getuid()}:{os.getgid()}", "--volume", f"{folder}:{folder}",
                                "--workdir", folder, "--entrypoint", "redis-server", IMAGE, *args[1:]],
                               timeout=120, check=True, stdout=subprocess.DEVNULL)
                container = name
            for _ in range(100):
                if Path(sock).is_socket():
                    break
                time.sleep(0.05)
            with connection(sock) as probe:
                assert probe.ping()
                assert probe.config_get("port") == {"port": "0"}
            yield sock
        finally:
            if container:
                subprocess.run(["docker", "stop", "--time", "3", container], check=True, timeout=15)
            if process:
                process.terminate()
                process.wait(timeout=10)


def connection(sock, db=0):
    return redis.Redis(unix_socket_path=sock, db=db, socket_timeout=2, socket_connect_timeout=2)


def test_real_store_process_isolation_and_expiry(redis_socket):
    with connection(redis_socket) as first, connection(redis_socket) as second:
        one, two = SharedQuotaStore(first), SharedQuotaStore(second)
        with one.transaction("short", ttl=2) as (_, data):
            data["short"] = {"value": 1}
        with two.transaction("short", ttl=180) as (_, data):
            assert data["short"]["value"] == 1
        # A read must not extend the validity of a reservation or session.
        assert 0 < second.pttl("{lc-quota}:short") <= 2000
        time.sleep(2.1)
        assert second.get("{lc-quota}:short") is None


@pytest.mark.parametrize("kind", ["requests", "ai"])
def test_real_store_reserves_one_last_slot_across_independent_clients(redis_socket, kind):
    barrier = Barrier(6)

    def race(index):
        with connection(redis_socket) as instance:
            store = SharedQuotaStore(instance)
            barrier.wait(timeout=10)
            if kind == "requests":
                with RequestLimits(store, per_minute=1).reserve("shared-a") as delay:
                    return delay == 0
            policy = Admission(store, {("test", "chat"): 1}, daily_budget=1, account_budget=1)
            with policy("shared-a", "chat", "test", 100, 300) as allowed:
                return allowed

    with ThreadPoolExecutor(max_workers=6) as pool:
        assert sum(pool.map(race, range(6))) == 1


def test_authority_outage_must_not_prompt_a_new_login(required, monkeypatch):
    def unavailable(*_):
        raise TimeoutError("private-fixture")

    monkeypatch.setenv("LINGUACHAT_AUTH_REQUIRE_LIVE_SESSION", "true")
    monkeypatch.setattr(client.app, "state", State({"session_is_active": unavailable}))
    response = _status(_bearer())
    assert response.status_code == 503
    assert "www-authenticate" not in response.headers
    assert "private-fixture" not in response.text


def test_shared_session_revocation_wins_during_lookup(redis_socket):
    with connection(redis_socket) as a, connection(redis_socket) as b:
        other = SessionAuthority(b, ISSUER, lambda *_: True)

        def concurrent(sub, sid):
            other.revoke(sub, sid)
            return True

        first = SessionAuthority(a, ISSUER, concurrent)
        assert first("u", "s") is False
        assert other("u", "s") is False
        assert other("v", "s") and other("u", "second")
        assert SessionAuthority(a, "other", lambda *_: True)("u", "s")


def test_store_failure_recovers_without_a_new_login(redis_socket, required, monkeypatch):
    monkeypatch.setenv("LINGUACHAT_AUTH_REQUIRE_LIVE_SESSION", "true")
    monkeypatch.setattr(client.app, "state", State())
    headers = _bearer()
    with connection(redis_socket) as live, connection(redis_socket + ".missing") as missing:
        authority = bind_shared_security(client.app, live, ISSUER, lambda *_: True)
        assert _status(headers).status_code == 200
        authority.client = missing
        assert _status(headers).status_code == 503
        authority.client = live
        assert _status(headers).status_code == 200
        authority.revoke("account-a", "session-of-account-a")
        assert _status(headers).status_code == 401
        assert _status(_bearer("account-b")).status_code == 200
        with client.app.state.reserve_ai("account-b", "chat", "test", 100, 300) as ok:
            assert not ok


def test_crashed_worker_slot_is_reclaimed(redis_socket):
    from hashlib import sha256
    subject = "abandoned"
    key = "requests:v1:" + sha256(subject.encode()).hexdigest()
    with connection(redis_socket) as instance:
        store = SharedQuotaStore(instance)
        with store.transaction(key, ttl=180) as (now, records):
            records[key] = {"slots": {"abandoned": now + 0.5}, "recent": [now]}
        policy = RequestLimits(store, concurrency=1, per_minute=2)
        with policy.reserve(subject) as delay:
            assert delay == 1
        time.sleep(0.6)
        with policy.reserve(subject) as delay:
            assert delay == 0
        with policy.reserve(subject) as delay:
            assert delay > 1


def test_ai_debit_survives_provider_timeout_and_lease_expiry(redis_socket):
    from hashlib import sha256

    args = ("chat", "test", 1000, 300)
    with connection(redis_socket, db=2) as a, connection(redis_socket, db=2) as b:
        options = dict(account_budget=2, daily_budget=3)
        one, two = [Admission(SharedQuotaStore(c), {("test", "chat"): 1}, **options) for c in (a, b)]
        key = "ai:v1:" + sha256(b"timeout").hexdigest()
        with pytest.raises(TimeoutError):
            with one("timeout", *args) as allowed:
                assert allowed
                with two("timeout", *args) as overlap:
                    assert not overlap
                with two("parallel", *args) as other:
                    assert other
                raise TimeoutError()
        with SharedQuotaStore(a).transaction(key, ttl=172800) as (now, records):
            assert records[key]["used"] == 1 and not records[key]["leases"]
            records[key]["leases"]["crashed"] = now - 1
        with two("timeout", *args) as last:
            assert last
        for account in ("timeout", "new"):
            with one(account, *args) as exhausted:
                assert not exhausted


def test_wrong_authority_cannot_grant_a_session(required, redis_socket, monkeypatch):
    monkeypatch.setenv("LINGUACHAT_AUTH_REQUIRE_LIVE_SESSION", "true")
    monkeypatch.setattr(client.app, "state", State())
    calls = []
    with connection(redis_socket) as live:
        bind_shared_security(client.app, live, ISSUER + "/other", lambda *_: calls.append(1) or True)
        assert _status(_bearer()).status_code == 503
        assert not calls


@pytest.mark.parametrize("ambiguous,attempts", [(True, 1), (False, 8)])
def test_ambiguous_commit_is_never_replayed_and_contention_is_bounded(ambiguous, attempts):
    from contextlib import contextmanager

    class Conflict:
        calls = 0

        @contextmanager
        def transaction(self, *keys, ttl):
            self.calls += 1
            yield 100, {}
            if ambiguous:
                raise redis.WatchError("uncertain") from TimeoutError()
            raise redis.WatchError("contended")

    store = Conflict()
    with pytest.raises(redis.WatchError):
        with RequestLimits(store).reserve("u"):
            pytest.fail("no unconfirmed grant may reach a route")
    assert store.calls == attempts
