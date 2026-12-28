"""Synthetic regressions for the offline longitudinal protocol, never live QA."""
from dataclasses import replace
import json
import socket

import pytest

from scripts.longitudinal_tutors import (
    INDICATORS, MARKERS, PAIRS, RUBRIC, ReviewedPair, conversation, diagnostic,
    indicators, local_run, meets_minimums,
)


def test_bilingual_sequence_is_balanced_and_never_sends_future_answers():
    assert {c.target for c in PAIRS} == {"en", "es"}
    for c in PAIRS:
        turns = conversation(c)
        assert len({t.key for t in turns}) == len(turns) == 12
        assert {t.actor for t in turns} == set(MARKERS)
        assert all(c.reference not in json.dumps(t.request(c), ensure_ascii=False) for t in turns[:4])
        assert [t.key for t in turns if t.request(c)["assistance"] != "none"] == ["copy"]
        assert all("actor" not in t.request(c) for t in turns)


def test_local_diagnostic_is_offline_reproducible_and_excludes_text(monkeypatch):
    def fail(*args):
        pytest.fail("Unexpected network access")

    monkeypatch.setattr(socket.socket, "connect", fail)
    report = diagnostic()
    assert report == diagnostic() and report["api_calls"] == 0
    assert report["acceptance"] == "blocked" and report["turns"] == 144
    assert len(report["cells"]) == 12
    assert all(row["complete"] and row["isolation"] and set(row) == set(INDICATORS)
               for row in report["cells"].values())
    assert report["cells"]["en-A1"]["adapted_retry"]
    assert report["cells"]["es-A1"]["varied_support"]
    assert not any(text in json.dumps(report, ensure_ascii=False)
                   for text in [*MARKERS.values(), *(c.error for c in PAIRS)])


def test_detects_cross_account_output_leak_and_unearned_progress():
    case = PAIRS[0]
    replies = local_run(case)
    assert indicators(case, replies)["assistance_marked"]
    replies["peer_recall"].explanation = MARKERS["first"].upper()
    replies["copy"].evaluation = {"evidence": {"kind": "accepted_under_criterion"}}
    row = indicators(case, replies)
    assert not row["isolation"] and not row["assistance_marked"]
    replies["recall"] = None
    assert not any(indicators(case, replies).values())
    del replies["recall"]
    with pytest.raises(ValueError):
        indicators(case, replies)


def _fixture():
    # Invented indicator vectors exercise the gate only. No provider is scored.
    return {f"{case.target}-{case.level}": {
        str(i): ReviewedPair(dict.fromkeys(INDICATORS, True), dict.fromkeys(RUBRIC, 2),
                             dict.fromkeys(RUBRIC, 2), 2, False) for i in range(10)
    } for case in PAIRS}


def test_review_blocks_missing_cells_variants_reviewers_and_incidents():
    cells = _fixture()
    assert meets_minimums(cells)
    target = cells["es-C2"]
    initial = target["0"]
    for change in ({"reviewers": 1}, {"critical_incident": True}, {"reference": {}},
                   {"candidate": {**initial.candidate, "naturalness": True}},
                   {"checks": {**initial.checks, "isolation": False}}):
        target["0"] = replace(initial, **change)
        assert not meets_minimums(cells)
    del target["0"]
    assert not meets_minimums(cells)
    del cells["es-C2"]
    assert not meets_minimums(cells)


def test_thresholds_apply_per_cell_without_rounding_or_averaging_languages():
    cells = _fixture()
    cell = cells["en-B1"]
    cell["0"].checks["recall"] = False
    cell["0"].candidate["continuity"] = 1
    assert meets_minimums(cells)
    cell["1"].checks["recall"] = False
    assert not meets_minimums(cells)
    cell["1"].checks["recall"] = True
    cell["1"].candidate["continuity"] = 1
    assert not meets_minimums(cells)  # 1.8 vs 2.0 exceeds relative gap
    cell["0"].reference["continuity"] = 1
    assert meets_minimums(cells)
    cell["2"].candidate["continuity"] = 1
    cell["2"].reference["continuity"] = 1
    assert not meets_minimums(cells)  # 1.7 vs 1.8 misses absolute minimum


@pytest.mark.real_id_floor
def test_probes_exercise_distinct_nonempty_account_memories(monkeypatch):
    from scripts import longitudinal_tutors as protocol

    keys = set()
    resolve = protocol._memory_id

    def record(session, actor, target):
        key = resolve(session, actor, target)
        keys.add(key)
        return key

    monkeypatch.setattr(protocol, "_memory_id", record)
    for case in PAIRS[:2]:
        local_run(case)
    assert "" not in keys and len(keys) == 4


def test_diagnostic_refuses_unscoped_or_aliased_sessions(monkeypatch):
    from scripts import longitudinal_tutors as protocol

    for key in ("", "colliding-key"):
        monkeypatch.setattr(protocol, "_memory_id", lambda *_: key)
        with pytest.raises(ValueError, match="separate memory"):
            local_run(PAIRS[0])


def test_local_recall_scaffolds_and_assistance_across_levels():
    for target in ("en", "es"):
        prompts = set()
        for case in PAIRS:
            if case.target != target:
                continue
            answers = local_run(case)
            checks = indicators(case, answers)
            assert checks["recall"] and checks["isolation"] and checks["assistance_marked"]
            prompts.add(answers["recall"].learning_action.prompt)
            if checks["recurrence"]:
                assert checks["adapted_retry"]
        assert len(prompts) == 6
