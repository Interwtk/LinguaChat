"""The public rubric is tested with doubles and the actual offline engines."""
from dataclasses import replace
import json
import socket

import pytest

from ai.schemas import ChatResult
from scripts.compare_tutors import CASES, Sample, local_samples, score


def test_pairs_are_balanced_and_detail_changes_only_one_input():
    assert len(CASES) == 48
    for target in ("en", "es"):
        for level in ("A1", "A2", "B1", "B2", "C1", "C2"):
            case, _ = CASES[f"{target}-{level}-error"]
            brief, detail = case.request("error"), case.request("detail")
            assert {key for key in brief if brief[key] != detail[key]} == {"tutor_preferences"}
            assert brief["target_language"] == target != brief["native_language"]
            assert case.request("valid")["message"] != brief["message"]
            assert case.reference not in json.dumps(brief, ensure_ascii=False)


def test_real_rules_are_offline_and_usage_is_not_invented(monkeypatch):
    def refuse(*args, **kwargs):
        pytest.fail("network connection attempted")

    monkeypatch.setattr(socket.socket, "connect", refuse)
    results = score(local_samples())
    assert set(results) == {"en", "es"}
    for lang in results.values():
        assert lang["counts"]["responses"] == lang["cases"] == 24
        assert lang["input_tokens"] is lang["output_tokens"] is None
        assert lang["latency_ms"]["p95"] >= lang["latency_ms"]["p50"] >= 0
        assert lang["pairs"] == len(lang["by_level"]) == 6


def test_scoring_separates_detection_meaning_assistance_and_abstention():
    def reply(fix=None, explanation=None, verdict=None):
        return ChatResult(reply="private-fixture", correction=fix, explanation=explanation,
                          mode="correction" if fix else "chat", suggestion=None,
                          analysis={"verdict": verdict})

    answers = {
        "en-A1-error": reply("I want an apple!", "Use an."),
        "en-A1-detail": reply("I want an apple.", "Use an before a vowel sound."),
        "en-A1-valid": reply("I want a apple."),
        "es-A1-error": reply("Un café, por favor.", "Use una."),
        "es-A1-valid": reply(verdict="insufficient"),
        "es-A1-unknown": reply(explanation="I won’t guess."),
        "es-A2-error": reply("Ayer yo fui a la estacion y perdí el tren."),
    }
    results = score(Sample(i, answers.get(i), 1, 10, 4) for i in CASES)
    assert "private-fixture" not in json.dumps(results)
    en = results["en"]["counts"]
    assert en["responses"] == 3 and en["exact_repair"] == en["valid_flagged"] == 1
    assert en["longer_detail_with_exact_repairs"] == 1
    es = results["es"]["counts"]
    assert es["detected"] == 2 and es["exact_repair"] == es["anchor_in_repair"] == 0
    assert es["valid_abstained"] == es["uncertainty_cue"] == 1
    assert results["es"]["input_tokens"] == 240 and results["en"]["output_tokens"] == 96


def test_batches_fail_closed_and_partial_telemetry_stays_unknown():
    samples = [Sample(i, None, 1, 10, 4) for i in CASES]
    samples[0] = Sample("en-A1-error", None)
    assert score(samples)["en"]["input_tokens"] is None
    assert score(samples)["en"]["latency_ms"] is None
    with pytest.raises(ValueError):
        score(samples[:-1])
    with pytest.raises(ValueError):
        score(samples + samples[:1])
    for override in ({"case_id": "untrusted"}, {"elapsed_ms": float("nan")}, {"input_tokens": -1}):
        with pytest.raises(ValueError):
            score([replace(samples[0], **override), *samples[1:]])
