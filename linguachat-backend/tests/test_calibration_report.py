from scripts import calibration_report as report


def test_normalisation_and_interval_preserve_diacritics_and_uncertainty():
    assert report.canonical("  AÚN  más! ") == report.canonical("au\u0301n más")
    assert report.canonical("té") != report.canonical("te")
    assert report.wilson_lower(0, 0) is None
    assert 0.72 < report.wilson_lower(10, 10) < 0.73


def test_guided_report_retains_failures_and_blinds_transcripts(monkeypatch):
    from scripts import calibration_cases

    def fail(*args, **kwargs):
        raise AssertionError("unexpected transport")

    cases = report.CASES[:2]
    monkeypatch.setattr(report, "CASES", cases)
    monkeypatch.setattr(calibration_cases, "CASES", cases)
    monkeypatch.setattr("ai.openai_tutor.structured_response", fail)
    data = report.evaluate()
    assert data["acceptance"] == "blocked" and data["review"] == "pending"
    assert data["total"]["n"] == 2
    assert sum(data["total"]["decisions"].values()) == 24
    assert data["total"]["checks"]["isolation"] == 2
    blank = report.measure(cases[0], dict.fromkeys(t.key for t in cases[0].turns), {})
    missing = report.summary([blank])
    assert missing["missing"] == 12 and missing["discrepancy"] is None
    assert not any(missing["checks"].values())
    for row in report.evaluate(seed=901)["rows"]:
        assert not {"id", "draft_repair", "checks", "provider"} & row.keys()
        assert all(turn["output"] for turn in row["transcript"])
        assert not any(score is not None for score in row["scores"].values())


def test_extended_comparison_cannot_omit_either_pre_a1_cell():
    from scripts.longitudinal_tutors import ReviewedPair, meets_minimums, RUBRIC, INDICATORS

    cells = {}
    for case in report.CASES:
        cell = f"{case.target}-{case.level}"
        cells.setdefault(cell, {})[case.id] = ReviewedPair(
            dict.fromkeys(INDICATORS, True), dict.fromkeys(RUBRIC, 2),
            dict.fromkeys(RUBRIC, 2), 2, False)
    assert meets_minimums(cells, include_pre_a1=True)
    for target in ["en", "es"]:
        incomplete = {k: v for k, v in cells.items() if k != target + "-Pre-A1"}
        assert not meets_minimums(incomplete, include_pre_a1=True)
