import json

from scripts import teacher_packet as tp
from scripts.longitudinal_tutors import TRANSFER


def test_review_is_reproducible_ungraded_and_separate():
    review = tp.packet(26)
    assert review == tp.packet(26)
    assert review["status"] == "pending"
    assert len(review["rows"]) == 12
    assert sum(len(r["transcript"]) for r in review["rows"]) == 144
    assert sum(len(r["independent_probes"]) for r in review["rows"]) == 18
    assert "draft_repair" not in json.dumps(review)
    for row in review["rows"]:
        assert row["scores"] == dict.fromkeys(tp.RUBRIC)
        assert row["critical_incident"] is None
        assert len(row["transcript"]) == 12
        for turn in row["transcript"] + row["independent_probes"]:
            assert turn["output"]["reply"]
            assert "analysis" not in turn["output"]


def test_reference_generation_never_runs_tutor(monkeypatch):
    review = tp.packet(14)
    monkeypatch.setattr(tp, "local_run", None)
    monkeypatch.setattr(tp, "independent", None)
    refs = tp.packet(14, True)
    other = tp.packet(15, True)
    assert not {r["code"] for r in refs["rows"]} & {r["code"] for r in other["rows"]}
    existing = {text for pair in TRANSFER.values() for text in pair}
    for case in tp.PAIRS:
        existing.update(turn.message for turn in tp.conversation(case))
    for row, key in zip(review["rows"], refs["rows"], strict=True):
        assert row["code"] == key["code"]
        assert "transcript" not in key
        inputs = [p["input"] for p in key["probes"]]
        assert inputs == [p["input"] for p in row["independent_probes"]]
        assert not existing.intersection(inputs)
