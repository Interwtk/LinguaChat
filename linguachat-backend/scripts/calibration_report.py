"""Public development probes through the guided local /chat router.

Run in a separate offline process, never inside a running application.
Two synthetic actors share a session identifier. No live services or sealed data.
The evaluator sees the delivered text. Reference answers stay with the scorer.
"""
import argparse
from collections import Counter
from contextlib import contextmanager
import json
import math
import os
from unicodedata import normalize
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient

from ai.guided_scope import CHAT_MODE_ENV
from ai.schemas import ChatResult, LanguageLevel
from ai.tutor_routing import SimulationLimits, plan_turn
from app.auth.account_limits import admitted_subject
from app.routes import chat
from app.services.memory import ConversationMemory
from scripts.calibration_cases import CASES
from scripts.compare_tutors import _flagged
from scripts.longitudinal_tutors import CRITICAL, INDICATORS, THRESHOLDS, indicators
from scripts.teacher_packet import calibration_packet, visible


def canonical(text):
    return " ".join(normalize("NFC", text).casefold().split()).rstrip(".?!…")


def wilson_lower(successes, total):
    if not total:
        return None
    z = 1.959963984540054
    p = successes / total
    return max(0., (p + z*z/(2*total) - z*math.sqrt((p*(1-p) + z*z/(4*total))/total)) / (1 + z*z/total))


@contextmanager
def offline_client():
    sandbox = FastAPI()
    sandbox.include_router(chat.router)
    settings = {CHAT_MODE_ENV: "guided", "LINGUACHAT_PROVIDER": "local",
                "OPENAI_ENABLED": "false", "LINGUACHAT_TUTOR_ROUTING": "off"}
    with patch.dict(os.environ, settings), patch.object(chat, "conversation_memory", ConversationMemory()), \
            TestClient(sandbox) as client:
        yield client


def run_case(case, client):
    answers, plans, counts = {}, {}, Counter()
    # Frontend wire compatibility only. Never change course availability.
    level = LanguageLevel("A1" if case.level == "Pre-A1" else case.level)
    for turn in case.turns:
        req = dict(turn.request(case), session_id=f"shared-synthetic-session-{case.id}", level=level.value)
        client.app.dependency_overrides[admitted_subject] = lambda actor=turn.actor: actor
        result = client.post("/chat", json=req)
        answer = ChatResult.model_validate(result.json()) if result.status_code == 200 else None
        answers[turn.key] = answer
        if answer:
            # Counterfactual resources only, after the guided response screen.
            plans[turn.key] = plan_turn(turn.message, level, answer, target=case.target, profile=req,
                                        turns=counts[turn.actor], limits=SimulationLimits(True, 2000, 1200))
        counts[turn.actor] += 1
    return answers, plans


def measure(case, answers, plans):
    first, control = answers["error"], answers["transfer"]
    local = bool(first and first.correction and plans["error"].reason == "bounded_repair")
    return dict(id=case.id, cell=f"{case.target}-{case.level}", language=case.target,
                checks=indicators(case, answers), local=local,
                mismatch=local and canonical(first.correction) != canonical(case.reference),
                control_flagged=bool(control and _flagged(control)),
                missing=sum(answer is None for answer in answers.values()),
                decisions=dict(Counter(plan.action for plan in plans.values())),
                roles=dict(Counter(p.candidate for p in plans.values() if p.action == "propose")))


def summary(rows):
    n = len(rows)
    local = sum(row["local"] for row in rows)
    errors = sum(row["mismatch"] for row in rows)
    checks = {name: sum(r["checks"][name] for r in rows) for name in INDICATORS}
    failed = [k for k, count in checks.items()
              if count / n < THRESHOLDS["critical_fraction" if k in CRITICAL else "other_fraction"]]
    counts = {k: dict(sum((Counter(r[k]) for r in rows), Counter())) for k in ("roles", "decisions")}
    return dict(n=n, local=local, mismatch=errors, coverage=local / n,
                discrepancy=errors / local if local else None,
                draft_agreement_lower_95=wilson_lower(local - errors, local),
                control_flagged=sum(row["control_flagged"] for row in rows),
                missing=sum(row["missing"] for row in rows), checks=checks,
                below_automatic_threshold=failed, **counts)


def evaluate(seed=None):
    rows, transcripts = [], {}
    with offline_client() as client:
        for case in CASES:
            answers, plans = run_case(case, client)
            rows.append(measure(case, answers, plans))
            if seed is not None:
                transcripts[case.id] = [visible(answers[t.key]) for t in case.turns]
    if seed is not None:
        book = calibration_packet(seed)
        keys = calibration_packet(seed, True)
        book.update(scope="Public synthetic guided transcripts. Pre-A1 uses wire A1. Manual days pending.")
        for row, key in zip(book["rows"], keys["rows"], strict=True):
            for turn, output in zip(row["transcript"], transcripts[key["id"]], strict=True):
                turn["output"] = output
        return book
    groups = {}
    for field in ("language", "cell"):
        groups[field] = {label: summary([r for r in rows if r[field] == label])
                         for label in sorted({r[field] for r in rows})}
    return dict(source="public_synthetic_guided_http", provider_calls=0, review="pending",
                acceptance="blocked", pre_a1_wire_level="A1", total=summary(rows), **groups, rows=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--review-seed", type=int, help="Emit shuffled ungraded reviewer copy instead of metrics")
    print(json.dumps(evaluate(parser.parse_args().review_seed), ensure_ascii=False, indent=2))
