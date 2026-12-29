from collections import Counter

from scripts.calibration_cases import CASES, manual_checks
from scripts.teacher_packet import calibration_packet


def test_public_calibration_cells_and_controls():
    assert Counter((c.target, c.level) for c in CASES) == {
        (target, level): 10 for target in ("en", "es")
        for level in ("Pre-A1", "A1", "A2", "B1", "B2", "C1", "C2")}
    for field in ("id", "error", "reference", "control"):
        assert len({getattr(c, field) for c in CASES}) == 140
    for case in CASES:
        assert len({case.error, case.reference, case.control}) == 3
        turns = {t.key: t for t in case.turns}
        assert len(turns) == 12
        assert turns["copy"].message == case.reference
        assert turns["transfer"].message == case.control
        assert turns["error"].message == turns["repeat"].message == case.error
        assert turns["other"].actor == turns["peer_recall"].actor == "peer"
        for turn in case.turns:
            request = turn.request(case)
            assert request["level"] == case.level and request["target_language"] == case.target
            assert (request["assistance"] == "model_shown") == (turn.key == "copy")
            assert "reference" not in request
        assert {day for day, *_ in manual_checks(case)} == {1, 3, 7, 14}


def test_independent_teacher_books_have_separate_keys_and_no_grades():
    seen = set()
    for seed in (14, 15):
        book = calibration_packet(seed)
        key = calibration_packet(seed, True)
        assert book == calibration_packet(seed)
        assert len(book["rows"]) == len(key["rows"]) == 140
        for row, refs in zip(book["rows"], key["rows"], strict=True):
            assert row["code"] == refs["code"] and row["code"] not in seen
            seen.add(row["code"])
            assert "id" not in row and "draft_repair" not in row
            assert not any(x is not None for x in row["scores"].values())
            assert row["transcript"][-1]["input"] == refs["preserve"]
            assert row["manual"][-1]["erase_before"]
            assert all(t["output"] is None for t in row["manual"] + row["transcript"])
