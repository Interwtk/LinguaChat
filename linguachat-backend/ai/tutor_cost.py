"""Direct Standard, short-context text estimates. Never used to grant a lease.

OpenAI reference, including cache reads and writes, in nanodollars per token:
https://github.com/openai/codex-security/blob/e46fc53091fabec9a7e0486e20a125e686908f0e/sdk/typescript/src/cost-model.ts
"""
from dataclasses import dataclass
from decimal import Decimal

from ai.tutor_models import ASTRA, REFERENCE, SOL, TERRA


@dataclass(frozen=True)
class Rate:
    ordinary: int
    read: int
    write: int
    output: int
    as_of: str


RATES = {
    "gpt-6-luna": Rate(100, 10, 125, 500, "2026-12-04"),
    TERRA: Rate(1000, 50, 1250, 5000, "2026-12-24"),
    SOL: Rate(2000, 100, 2500, 10000, "2026-12-06"),
    REFERENCE: Rate(5000, 500, 5000, 30000, "2026-12-04"),
    ASTRA: Rate(8000, 400, 10000, 40000, "2026-12-24"),
}


def estimate_usd(model, inputs, outputs, *, read, written, tier):
    """None means that an exact short-context estimate isn't available."""
    rate = RATES.get(model)
    if not rate or tier != "default":
        return None
    if any(type(n) is not int or n < 0 for n in (inputs, outputs, read, written)):
        return None
    if not inputs or read + written > inputs or inputs > 16384:
        return None
    amount = ((inputs - read - written) * rate.ordinary
              + read * rate.read + written * rate.write + outputs * rate.output)
    return Decimal(amount) / 1_000_000_000
