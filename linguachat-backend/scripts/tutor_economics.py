"""Offline sensitivity analysis. Run python -m scripts.tutor_economics for CSV.

Use --hybrid for a separate six-strategy worksheet including assumed
verification, escalation, voice, local processing and infrastructure. No
performance or quality is measured. All profiles are hypothetical.

The default legacy CSV has equal tokens per task across models. One
remote request per turn, no paid retry. Direct Standard text only, excluding
voice, infrastructure, local computation and taxes. Cohort cost assumes the same
DAU every day for 30 days. No inference from the five historical probe calls.
The four benchmark configurations are independent of the live router.
"""
import argparse
import csv
import sys
from dataclasses import asdict, dataclass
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


# Opt-in six-way comparison. A, B and C refer to the original matrix above.
HYBRID = {
    "local": None,
    "reference": "A",
    "sol": "B",
    "terra_sol": "C",
    "local_terra_sol": "C",
    "local_terra_sol_astra": "D",
}


@dataclass(frozen=True)
class Assumptions:
    """Illustrative inputs, never measurements. Rates are percentages.

    Local coverage applies to basic tasks. An accepted original request can
    trigger one check of a tutor task or an escalation of a basic task.
    Failures after sending incur a full bill and a local recovery. Cache
    traffic uses a public prefix only. Fixed cost belongs to one cohort.
    """
    local_basic_pct: int = 50
    cache_pct: int = 50
    verify_pct: int = 5
    escalate_pct: int = 5
    fallback_pct: int = 2
    daily_call_quota: int = 60
    infra_usd_month: Decimal = Decimal("20")
    infra_usd_turn: Decimal = Decimal("0.0001")
    voice_minutes_session: Decimal = Decimal("1")
    voice_usd_minute: Decimal = Decimal("0.01")
    voice_ms_session: int = 500
    local_ms: int = 80
    remote_ms: int = 1200

    def __post_init__(self):
        for name, value in asdict(self).items():
            if name.startswith(("infra_", "voice_minutes_", "voice_usd_")):
                if not isinstance(value, Decimal) or not value.is_finite() or value < 0:
                    raise ValueError(name)
            elif type(value) is not int or value < 0 or (name.endswith("_pct") and value > 100):
                raise ValueError(name)


def hybrid_project(strategy, profile, dau, assumptions=Assumptions()):
    """Expected counts may be fractional. No routing, network or quality scores."""
    a = assumptions
    plan = HYBRID[strategy]
    usage = PROFILES[profile]
    # Reuse the exact workload and validation of the legacy matrix.
    baseline = project(plan or "A", profile, dau)
    turns = baseline["monthly_turns"]
    sessions = dau * DAYS * usage.sessions
    primary = [Decimal(turns) * pct / 100 for pct in usage.mix]
    if not plan:
        primary = [Decimal(0)] * 3
    elif strategy.startswith("local_"):
        primary[0] *= 1 - Decimal(a.local_basic_pct) / 100
    planned_local = turns - sum(primary)
    checks = primary[1] * a.verify_pct / 100
    escalations = primary[0] * a.escalate_pct / 100 if plan in ("C", "D") else Decimal(0)
    requested = sum(primary) + checks + escalations
    # Proportional admission of whole workflows at the expected daily budget.
    # This is not an enforcement algorithm or a guarantee for any single day.
    limit = dau * DAYS * a.daily_call_quota
    admitted = min(requested, limit)
    factor = admitted / requested if requested else Decimal(1)
    remote_turns = sum(primary) * factor
    quota_local = sum(primary) - remote_turns
    fallback = remote_turns * a.fallback_pct / 100
    local_runs = planned_local + quota_local + fallback
    models = STRATEGIES[plan or "A"]
    # Sol checks conversations and handles basic escalations in both mixed
    # strategies. Dedicated model baselines check with the same model.
    jobs = [
        *((model, task, n) for model, task, n in zip(models, TASKS, primary, strict=True)),
        (models[1], TASKS[1], checks), (models[1], TASKS[0], escalations),
    ]
    inputs = visible = reasoning = reads = writes = Decimal(0)
    uncached = text = Decimal(0)
    calls = {model: Decimal(0) for model in (REFERENCE, TERRA, SOL, ASTRA)}
    job_costs = []
    for model, task, n in jobs:
        n *= factor
        calls[model] += n
        inputs += task.inputs * n
        visible += task.visible * n
        reasoning += task.reasoning * n
        cached = n * a.cache_pct / 100 if task.inputs >= 1024 else Decimal(0)
        writes += cached * 256
        reads += cached * 768
        uncached += n * task.cost(model, "base")
        cost = (n - cached) * task.cost(model, "base") + cached * task.cost(model, "cache")
        job_costs.append(cost)
        text += cost
    infra = a.infra_usd_month + a.infra_usd_turn * turns
    minutes = a.voice_minutes_session * sessions
    voice = minutes * a.voice_usd_minute
    total = text + infra + voice
    # Hybrid turns compute the local answer before requesting a proposal.
    # The fallback reuses this work. Count it once, even on failure.
    local_evaluations = turns if strategy.startswith("local_") else local_runs
    latency = (local_evaluations * a.local_ms + admitted * a.remote_ms
               + (sessions * a.voice_ms_session if minutes else 0))
    return {
        "strategy": strategy, "profile": profile, "dau": dau,
        "sessions_per_day": usage.sessions, "turns_per_session": usage.turns,
        **asdict(a), "monthly_turns": turns, "local_before_quota": planned_local,
        "local_coverage_pct": 100 * planned_local / turns,
        "quota_local_turns": quota_local, "remote_turns": remote_turns,
        "fallback_after_send": fallback, "local_runs": local_runs, "local_evaluations": local_evaluations,
        "requested_calls": requested, "admitted_calls": admitted,
        "checks": checks * factor, "escalations": escalations * factor, **calls,
        "input_tokens": inputs, "cache_read_tokens": reads, "cache_write_tokens": writes,
        "output_tokens": visible + reasoning, "reasoning_within_output": reasoning,
        "usd_primary": sum(job_costs[:3]), "usd_checks": job_costs[3], "usd_escalations": job_costs[4],
        "usd_text_no_cache": uncached, "usd_text": text, "usd_infrastructure": infra,
        "voice_minutes": minutes, "usd_voice": voice, "usd_month": total,
        "usd_student_30_days": total / dau, "usd_student_day": total / (dau * DAYS),
        "usd_session": total / sessions, "calls_student_day": admitted / (dau * DAYS),
        "tokens_student_day": (inputs + visible + reasoning) / (dau * DAYS),
        "mean_serial_ms_turn": latency / turns,
        # Requires independently demonstrated objectives in a matching cohort.
        # Future metric = total / demonstrated objectives. No invented denominator.
        "usd_demonstrated_objective": None,
    }


def write_hybrid_csv(stream, assumptions=Assumptions()):
    rows = (hybrid_project(strategy, profile, dau, assumptions)
            for dau in DAU for profile in PROFILES for strategy in HYBRID)
    first = next(rows)
    writer = csv.DictWriter(stream, fieldnames=list(first), lineterminator="\n")
    writer.writeheader()
    writer.writerow(first)
    writer.writerows(rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hybrid", action="store_true", help="six-way simulation, 72 rows")
    for name, value in asdict(Assumptions()).items():
        parser.add_argument("--" + name.replace("_", "-"), type=type(value), help=f"hybrid default {value}")
    args = vars(parser.parse_args())
    if args.pop("hybrid"):
        write_hybrid_csv(sys.stdout, Assumptions(**{k: v for k, v in args.items() if v is not None}))
    elif any(v is not None for v in args.values()):
        parser.error("use --hybrid for parameter overrides")
    else:
        write_csv(sys.stdout)
