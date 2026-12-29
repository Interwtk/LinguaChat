"""Offline economics only. No live tariffs, latency probes or tutor calls."""
import csv
from decimal import Decimal as D
from io import StringIO

import pytest

from scripts.tutor_economics import (
    ASTRA, REFERENCE, SOL, TERRA, Assumptions, hybrid_project, project, write_hybrid_csv,
)


def test_all_profiles_balance_without_network(monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail("network used")

    monkeypatch.setattr("socket.socket.connect", forbidden)
    stream = StringIO()
    write_hybrid_csv(stream)
    rows = list(csv.DictReader(StringIO(stream.getvalue())))
    assert len(rows) == len({(x["strategy"], x["profile"], x["dau"]) for x in rows}) == 72
    for x in rows:
        assert not x["usd_demonstrated_objective"]
        assert sum(D(x[m]) for m in [REFERENCE, TERRA, SOL, ASTRA]) == D(x["admitted_calls"])
        assert D(x["checks"]) + D(x["escalations"]) + D(x["remote_turns"]) == D(x["admitted_calls"])
        assert D(x["local_before_quota"]) + D(x["quota_local_turns"]) + D(x["remote_turns"]) == D(x["monthly_turns"])
        assert D(x["usd_primary"]) + D(x["usd_checks"]) + D(x["usd_escalations"]) == D(x["usd_text"])
        assert D(x["usd_text"]) + D(x["usd_infrastructure"]) + D(x["usd_voice"]) == D(x["usd_month"])
        assert D(x["usd_month"]) == D(x["usd_student_30_days"]) * D(x["dau"])
        assert D(x["cache_read_tokens"]) == 3 * D(x["cache_write_tokens"])
        assert D(x["input_tokens"]) >= D(x["cache_read_tokens"]) + D(x["cache_write_tokens"])
        assert D(x["output_tokens"]) >= D(x["reasoning_within_output"])


@pytest.mark.parametrize("strategy,legacy", [
    ("reference", "A"), ("sol", "B"), ("terra_sol", "C"),
    ("local_terra_sol", "C"), ("local_terra_sol_astra", "D"),
])
def test_all_legacy_baselines_recovered_under_matching_assumptions(strategy, legacy):
    a = Assumptions(verify_pct=0, escalate_pct=0, local_basic_pct=0, cache_pct=100)
    expected = project(legacy, "medium", 1000)
    actual = hybrid_project(strategy, "medium", 1000, a)
    assert actual["usd_text_no_cache"] == expected["usd_month"]
    assert actual["usd_text"] == expected["usd_month_with_cache"]
    for field in ["input_tokens", "output_tokens", "reasoning_within_output"]:
        assert actual[field] == expected[field]


def test_local_still_has_infrastructure_and_voice_and_quota_denials_are_local():
    a = Assumptions(daily_call_quota=0)
    for strategy in ["local", "local_terra_sol_astra"]:
        x = hybrid_project(strategy, "medium", 1000, a)
        assert x["admitted_calls"] == x["input_tokens"] == x["usd_text"] == 0
        assert x["local_runs"] == 480000
        assert x["usd_month"] == 20 + 48 + 600
        assert x["mean_serial_ms_turn"] == D("142.5")


def test_partial_quota_and_after_send_recovery():
    a = Assumptions(daily_call_quota=1, voice_minutes_session=D(0), fallback_pct=100)
    x = hybrid_project("local_terra_sol", "heavy", 100, a)
    assert x["calls_student_day"] == 1
    assert x["usd_voice"] == 0
    assert x["local_runs"] == x["monthly_turns"]
    assert x["fallback_after_send"] > 0
    assert x["usd_text"] > 0
    assert x["local_coverage_pct"] == 10
    assert x["mean_serial_ms_turn"] == 80 + 1200 / 48


@pytest.mark.parametrize("invalid", [
    {"verify_pct": 101}, {"daily_call_quota": -1}, {"voice_usd_minute": D("NaN")},
    {"infra_usd_month": D("-1")}, {"remote_ms": True},
])
def test_invalid_inputs(invalid):
    with pytest.raises(ValueError):
        Assumptions(**invalid)


def test_latency_includes_hybrid_preparation_exactly_once():
    row = hybrid_project("local_terra_sol", "medium", 1000,
                         Assumptions(voice_minutes_session=D(0), fallback_pct=0))
    assert row["local_evaluations"] == row["monthly_turns"] > row["local_runs"]
    assert row["mean_serial_ms_turn"] == 80 + row["admitted_calls"] * 1200 / row["monthly_turns"]
