"""Check the bilingual diagnostic and the cost calculator without sending any requests."""
from decimal import Decimal
from hashlib import sha256

import pytest

from ai.tutor_cost import estimate_usd
from scripts.tutor_probe import ITEMS, prompt, score


def test_approved_input_and_grade_are_reproducible():
    assert sha256(prompt().encode()).hexdigest() == "b0bafd8ddb6af17eb245e2d83a17480d4a00b1f6deb0b2aea9edd3b544df39eb"
    answer = "\n".join(f"{i}. {item[-1]}" for i, item in enumerate(ITEMS, 1))
    result = score(answer + "\nX: UNKNOWN")
    assert result["answered"] == 18 and result["uncertainty"]
    for target in ("es", "en"):
        assert sum(result[target]["controls"].values()) == 3
        assert sum(result[target]["repairs"].values()) == 6
    assert not score(answer + "\n1. an")["en"]["repairs"]["A1"]
    assert not score(answer.replace("elegirían", "elegirian"))["es"]["repairs"]["B2"]
    assert score("")["answered"] == 0


@pytest.mark.parametrize("model,output,expected", [
    ("gpt-5.5", 600, "0.01998"), ("gpt-6.1-terra", 242, "0.001606"),
    ("gpt-6.2-sol", 119, "0.001982"), ("gpt-6.3-astra", 114, "0.007728"),
])
def test_short_standard_cost_of_recorded_usage(model, output, expected):
    assert estimate_usd(model, 396, output, read=0, written=0, tier="default") == Decimal(expected)


def test_cache_write_and_read_are_separate_and_invalid_estimates_are_unknown():
    args = dict(model="gpt-6-luna", inputs=1000, outputs=100, read=100, written=200, tier="default")
    assert estimate_usd(**args) == Decimal("0.000146")
    for change in ({"model": "other"}, {"inputs": 0, "read": 0, "written": 0}, {"inputs": -1}, {"inputs": 20000}, {"read": 801},
                   {"written": None}, {"outputs": True}, {"tier": "priority"}):
        assert estimate_usd(**{**args, **change}) is None
