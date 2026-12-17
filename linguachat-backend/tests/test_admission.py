"""Two independent policy objects share this test-only transactional store."""
from contextlib import contextmanager
from copy import deepcopy
from threading import Lock

import pytest

from ai.admission import Admission


class FakeStore:
    def __init__(self):
        self.data = {}
        self.now = 1000
        self.lock = Lock()

    @contextmanager
    def transaction(self, *keys, ttl):
        assert ttl == 172800
        with self.lock:
            values = {k: deepcopy(self.data[k]) for k in keys if k in self.data}
            yield self.now, values
            self.data.update(values)


PRICES = {("test", "chat"): 2}
ARGS = ("chat", "test", 1000, 300)


def test_concurrency_and_budget_across_instances_and_account_switches():
    store = FakeStore()
    a, b = [Admission(store, PRICES, daily_budget=6, account_budget=4) for _ in range(2)]
    with a("student-a", *ARGS) as first:
        assert first
        with b("student-a", *ARGS) as concurrent:
            assert not concurrent
        with b("student-b", *ARGS) as independent:
            assert independent
    with b("student-a", *ARGS) as next_call:
        assert next_call
    for user in ("student-a", "student-b", "student-c"):
        with a(user, *ARGS) as over:
            assert not over
    assert "student-" not in repr(store.data)
    store.now += 86400
    with b("student-a", *ARGS) as reset:
        assert reset


def test_timeout_releases_slot_without_refund_and_rate_rolls_forward():
    store = FakeStore()
    policy = Admission(store, PRICES, daily_budget=20, account_budget=4, per_minute=1)
    with pytest.raises(TimeoutError):
        with policy("a", *ARGS) as ok:
            assert ok
            raise TimeoutError()
    with policy("a", *ARGS) as limited:
        assert not limited
    store.now += 60
    with policy("a", *ARGS) as ok:
        assert ok
    store.now += 61
    with policy("a", *ARGS) as over:
        assert not over
    with policy("b", *ARGS) as independent:
        assert independent


def test_default_cost_ceiling_is_zero_and_unknown_models_do_not_get_a_slot():
    store = FakeStore()
    with Admission(store, PRICES)("a", *ARGS) as denied:
        assert not denied
    with Admission(store, {}, daily_budget=10, account_budget=10)("a", *ARGS) as unknown:
        assert not unknown
    assert not store.data


@pytest.mark.parametrize("options", [
    {"daily_budget": float("inf")}, {"account_budget": True},
    {"per_minute": 0}, {"concurrency": 65},
])
def test_invalid_numeric_limits_cannot_open_the_gate(options):
    with pytest.raises(ValueError):
        Admission(FakeStore(), PRICES, **options)
