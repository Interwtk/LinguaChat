"""The local and API rubrics share public synthetic accept/refuse cases."""
import json
from pathlib import Path

import pytest

from ai.evaluator import evaluate_deterministic


FIXTURE = Path(__file__).resolve().parents[2] / "linguachat-frontend/scripts/fixtures/written-intents.json"
CASES = json.loads(FIXTURE.read_text(encoding="utf-8"))


@pytest.mark.parametrize("kind,reply,expected", CASES)
def test_written_decisions_match_browser(kind, reply, expected):
    verdict = evaluate_deterministic({"expected_intent": kind, "learner_response": reply})
    assert verdict["completed_objective"] is expected
    assert verdict["retry_required"] is not expected
