import csv
from decimal import Decimal as D
from io import StringIO

import pytest

from scripts.tutor_economics import (
    ASTRA, REFERENCE, SOL, TERRA, Task, historical_comparison, project, write_csv,
)


def test_legacy_comparison_is_reproducible_and_distinct_from_forecast():
    assert historical_comparison() == (D("0.133200"), D("0.092163"), D("30.81"))
    assert project("D", "medium", 100)["savings_vs_a_pct"] != D("30.81")


def test_standard_pricing_counts_each_token_once():
    task = Task(1536, 120, 40, 300)
    assert task.cost(SOL, "base") == (1536 * 2 + 160 * 10) / D(1_000_000)
    expected = 512 * 2 + 256 * D("2.5") + 768 * D(".1") + 160 * 10
    assert task.cost(SOL, "cache") == expected / 1_000_000
    assert task.cost(SOL, "limit") == (1536 * 2 + 300 * 10) / D(1_000_000)
    short = Task(900, 80, 20, 300)
    assert short.cost(SOL, "cache") == short.cost(SOL, "base")


def test_unpriced_or_impossible_workload_never_looks_free():
    with pytest.raises(ValueError):
        Task(1500, 120, 90, 200).cost(SOL, "base")
    with pytest.raises(ValueError):
        Task(1500, 60, 90, 200).cost("unknown", "base")
    with pytest.raises(ValueError):
        project("A", "light", 0)


def test_medium_cost_and_mix_with_separate_pre_and_post_send_fallbacks():
    result = project("D", "medium", 1000)
    assert [result[m] for m in (REFERENCE, TERRA, SOL, ASTRA)] == [0, 192000, 240000, 48000]
    assert result["monthly_turns"] == 480000
    expected = 192000 * D("0.0014") + 240000 * D("0.004672") + 48000 * D("0.024384")
    assert result["usd_month"] == expected
    assert result["usd_month_5pct_local_before_send"] == expected * D(".95")
    extra = 192000 * 200 * 5 + 240000 * 140 * 10  # Assessment at cap already.
    assert result["usd_month_5pct_truncated_then_local"] == expected + D(".05") * extra / 1_000_000


def test_complete_matrix_consistent_across_strategies_and_cohort_sizes():
    stream = StringIO()
    write_csv(stream)
    rows = list(csv.DictReader(StringIO(stream.getvalue())))
    assert len(rows) == len({(r["strategy"], r["profile"], r["dau"]) for r in rows}) == 48
    for r in rows:
        turns, monthly = D(r["monthly_turns"]), D(r["usd_month"])
        assert sum(D(r[m]) for m in (REFERENCE, TERRA, SOL, ASTRA)) == turns
        assert D(r["usd_student_day"]) * 30 == D(r["usd_student_30_days"])
        assert D(r["usd_student_30_days"]) * D(r["dau"]) == monthly
        assert D(r["usd_session"]) * D(r["sessions_per_day"]) == D(r["usd_student_day"])
        assert 0 < D(r["reasoning_within_output"]) < D(r["output_tokens"])
        assert D(r["cache_scenario_read_tokens"]) == 3 * D(r["cache_scenario_write_tokens"])
        assert 0 < D(r["usd_month_with_cache"]) < monthly
        assert (D(r["savings_vs_a_pct"]) == 0) == (r["strategy"] == "A")
