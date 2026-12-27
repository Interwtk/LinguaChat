"""Offline sensitivity analysis. Run python -m scripts.tutor_economics for CSV.

All profiles are hypothetical, with equal tokens per task across models. One
remote request per turn, no paid retry. Direct Standard text only, excluding
voice, infrastructure, local computation and taxes. Cohort cost assumes the same
DAU every day for 30 days. No inference from the five historical probe calls.
The four benchmark configurations are independent of the live router.
"""
import csv
import sys
from dataclasses import dataclass
from decimal import Decimal

from ai.tutor_cost import estimate_usd
from ai.tutor_models import ASTRA, REFERENCE, SOL, TERRA

# Columns are basic task, tutor conversation, complex assessment.
STRATEGIES = {
    "A": (REFERENCE, REFERENCE, REFERENCE),
    "B": (SOL, SOL, SOL),
    "C": (TERRA, SOL, SOL),
    "D": (TERRA, SOL, ASTRA),
}
DAU = (100, 1_000, 10_000, 100_000)
DAYS = 30


@dataclass(frozen=True)
class Usage:
    sessions: int  # per active student per day
    turns: int     # per conversation
    mix: tuple[int, int, int]  # percent of turns by task


PROFILES = {
    "light": Usage(1, 4, (60, 35, 5)),
    "medium": Usage(2, 8, (40, 50, 10)),
    "heavy": Usage(4, 12, (20, 55, 25)),
}


def _usd(model, inputs, outputs, *, read=0, written=0):
    price = estimate_usd(model, inputs, outputs, read=read, written=written, tier="default")
    if price is None:
        raise ValueError("missing tariff or invalid token counts")
    return price


@dataclass(frozen=True)
class Task:
    inputs: int
    visible: int
    reasoning: int
    cap: int

    def cost(self, model, scenario):
        # Output is total billed output, including reasoning exactly once.
        output = self.visible + self.reasoning
        if not 0 <= self.reasoning <= output <= self.cap:
            raise ValueError("invalid output budget")
        if scenario == "base":
            return _usd(model, self.inputs, output)
        if scenario == "limit":
            return _usd(model, self.inputs, self.cap)
        if scenario == "cache":
            # Sensitivity only. Suppose a reusable public prefix on longer
            # prompts with one write for three reads, no private conversation.
            prefix = 1024 if self.inputs >= 1024 else 0
            write = _usd(model, self.inputs, output, written=prefix)
            read = _usd(model, self.inputs, output, read=prefix)
            return (write + 3 * read) / 4
        raise ValueError("unknown scenario")


TASKS = (Task(900, 80, 20, 300), Task(1536, 120, 40, 300), Task(2048, 140, 60, 200))


def historical_comparison():
    """Recreate the old classifier's arithmetic with fixed tokens, no cache."""
    a = 24 * _usd(REFERENCE, 396, 119)
    d = sum(n * _usd(m, 396, 119) for n, m in zip((3, 13, 8), STRATEGIES["D"], strict=True))
    return a, d, (100 * (a - d) / a).quantize(Decimal("0.01"))


def project(strategy, profile, dau):
    """Expected monthly cost. Sensitivities are separate from the base case."""
    usage = PROFILES[profile]
    if type(dau) is not int or dau <= 0 or sum(usage.mix) != 100 or min(usage.mix) < 0:
        raise ValueError("invalid daily cohort or task distribution")
    turns = dau * DAYS * usage.sessions * usage.turns
    counts = [Decimal(turns) * share / 100 for share in usage.mix]
    plan = list(zip(counts, TASKS, STRATEGIES[strategy], strict=True))

    def total(scenario):
        return sum(n * task.cost(model, scenario) for n, task, model in plan)

    base = total("base")
    reference = sum(n * task.cost(REFERENCE, "base") for n, task, _ in plan)
    day = base / DAYS / dau
    # Two independent assumptions, each affecting 5% of turns uniformly.
    # Local refusal before sending avoids API charges. Truncation after
    # sending can instead bill the full output cap, with local recovery.
    failures = Decimal("0.05")
    prefix_count = 1024 * sum(n for n, task, _ in plan if task.inputs >= 1024)
    return {
        "strategy": strategy, "profile": profile, "dau": dau,
        "sessions_per_day": usage.sessions, "turns_per_session": usage.turns,
        "monthly_turns": turns,
        **{model: sum(n for n, _, assigned in plan if assigned == model)
           for model in (REFERENCE, TERRA, SOL, ASTRA)},
        "input_tokens": sum(n * task.inputs for n, task, _ in plan),
        "output_tokens": sum(n * (task.visible + task.reasoning) for n, task, _ in plan),
        "reasoning_within_output": sum(n * task.reasoning for n, task, _ in plan),
        "usd_session": day / usage.sessions,
        "usd_student_day": day,
        "usd_student_30_days": base / dau,
        "usd_month": base,
        "savings_vs_a_pct": (100 * (reference - base) / reference).quantize(Decimal("0.01")),
        "cache_scenario_write_tokens": prefix_count / 4,
        "cache_scenario_read_tokens": 3 * prefix_count / 4,
        "usd_month_with_cache": total("cache"),
        "usd_month_5pct_local_before_send": base * (1 - failures),
        "usd_month_5pct_truncated_then_local": base + failures * (total("limit") - base),
    }


def write_csv(stream):
    writer = None
    for dau in DAU:
        for profile in PROFILES:
            for strategy in STRATEGIES:
                row = project(strategy, profile, dau)
                if writer is None:
                    writer = csv.DictWriter(stream, fieldnames=list(row), lineterminator="\n")
                    writer.writeheader()
                writer.writerow(row)


if __name__ == "__main__":
    write_csv(sys.stdout)
