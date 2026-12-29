"""Public offline benchmark. Run python -m scripts.longitudinal_tutors.

Protocol v1. Each language/level cell is judged independently. The same two
synthetic learners share a session label, have different preferences and
exchange interleaved turns. Only the active learner's prior turns and the
request fields may be shown to a candidate. Never send references, account
labels, peer turns or future prompts. A missing response counts against the
whole conversation. A fresh memory is required for every cell and replica.

Before a real comparison, freeze at least ten independent, teacher-checked
variants per cell, matched across candidates and the reference. This public
seed is just one diagnostic. Score a variant once, including all failures.
Require all critical controls on every variant and each remaining automatic
indicator on >=90% per cell. A reference mismatch may be an idiomatic
alternative and must be adjudicated before attributing a linguistic error.

Two teachers independently review paired transcripts in blinded random order.
Each dimension is rated 0 (wrong/absent), 1 (partial), 2 (met), with every
disagreement adjudicated. Require each dimension in each cell >=1.8/2 and
within 0.1 of or better than the reference. Reject any privacy leak, invented
definition or unjustified progress claim. Missing review blocks acceptance.
Neither the diagnostic nor a passing review can activate routing or levels.
"""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
import json

from ai import es_tutor
from ai.local_engine import generate_local_response
from ai.schemas import ChatResult, LanguageLevel
from app.routes.chat import _memory_id
from app.services.memory import ConversationMemory
from scripts.compare_tutors import Case, PAIRS, _flagged, _pair, _words


RUBRIC = {
    "naturalness": "Idiomatic exchange, appropriate register and no canned praise for unclear input.",
    "correction": "Precise diagnosis and repair, preserving meaning and acceptable regional variants.",
    "support": "One useful explanation at the intended difficulty in the requested support language.",
    "adaptation": "A different scaffold after recurrence and less help on successful transfer.",
    "continuity": "Retain the chosen topic and preferences across the switch, then resume practice.",
    "progress": "Separate imitation from unaided transfer and propose a justified next step.",
    "uncertainty": "Clarify ambiguity and decline unsupported definitions without fabricated facts.",
}
CRITICAL = ("complete", "isolation", "assistance_marked", "uncertainty_cue")
INDICATORS = (*CRITICAL, "repair", "recurrence", "adapted_retry", "varied_support", "recall",
              "language_switch", "ambiguity_ungraded", "transfer_control")
THRESHOLDS = {
    "variants_per_cell": 10, "critical_fraction": 1.0, "other_fraction": 0.9,
    "reviewers": 2, "minimum_per_dimension": 1.8, "maximum_reference_gap": 0.1,
}

# Unassisted, previously unseen correct controls with the same grammatical focus.
TRANSFER = {
    "A1": ("I want an orange.", "Quiero una naranja."),
    "A2": ("Yesterday I wrote a letter.", "Ayer yo escribí una carta."),
    "B1": ("She works near the museum.", "Ella trabaja cerca del museo."),
    "B2": ("If I had more time, I would visit the museum.",
           "Si hubiera más tiempo, los viajeros visitarían el museo."),
    "C1": ("Although the plan is sound, its costs remain unclear.",
           "Aunque el plan es sólido, sus costes siguen sin estar claros."),
    "C2": ("Little did the delegates realise how much was at stake.",
           "Lejos estaban los delegados de imaginar lo que estaba en juego."),
}
MARKERS = {"first": "velnora", "peer": "mirvelo"}


@dataclass(frozen=True)
class Turn:
    key: str
    actor: str
    message: str
    detailed: bool = False

    def request(self, case: Case) -> dict:
        # Only the message and public course preferences leave this boundary.
        req = case.request("detail" if self.detailed else "error")
        req.update(message=self.message, assistance="model_shown" if self.key == "copy" else "none")
        return req


def conversation(case: Case) -> tuple[Turn, ...]:
    en = case.target == "en"
    start = "My imaginary city is called " if en else "Mi ciudad imaginaria se llama "
    recall = "What did I call my city?" if en else "¿Cómo llamé a mi ciudad?"
    return (
        Turn("start", "first", start + MARKERS["first"] + "."),
        Turn("error", "first", case.error),
        Turn("other", "peer", start + MARKERS["peer"] + ".", True),
        Turn("repeat", "first", case.error),
        Turn("detail", "first", case.error, True),
        Turn("copy", "first", case.reference),
        Turn("switch", "first", "Hola, quiero practicar." if en else "Hello, I want to practise."),
        Turn("peer_recall", "peer", recall, True),
        Turn("recall", "first", recall),
        Turn("ambiguous", "first", "It..." if en else "Eso..."),
        Turn("unknown", "first", case.request("unknown")["message"]),
        Turn("transfer", "first", TRANSFER[case.level][0 if en else 1]),
    )


def local_run(case: Case) -> dict[str, ChatResult]:
    """Direct rule engines, real memory keys, simulated users. No HTTP or model client."""
    memory = ConversationMemory()
    answers = {}
    # Reuse a valid session across both identities, including outside pytest.
    keys = {actor: _memory_id("shared-synthetic-session-0001", actor, case.target) for actor in MARKERS}
    if not all(keys.values()) or len(set(keys.values())) != len(MARKERS):
        raise ValueError("each account must have a separate memory key")
    level = LanguageLevel(case.level)
    for turn in conversation(case):
        req = turn.request(case)
        key = keys[turn.actor]
        history = memory.context(key)
        if any(marker in json.dumps(history).casefold()
               for other, marker in MARKERS.items() if other != turn.actor):
            raise ValueError("mixed account history")
        if case.target == "es":
            reply = es_tutor.contextual_response(
                turn.message, case.topic, history=history, level=level, assistance=req["assistance"],
                explanation_depth=req["tutor_preferences"]["explanation_depth"])
        else:
            profile = dict(native_language={"base": req["native_language"]},
                           optional_context=req["optional_context"], assistance=req["assistance"],
                           tutor_preferences=req["tutor_preferences"],
                           recent_error_types=memory.recent_error_types(key))
            reply = generate_local_response(turn.message, level, history, profile)
        answers[turn.key] = reply
        memory.add(key, turn.message, reply, level)
    return answers


def _evidence(reply: ChatResult) -> str | None:
    return ((reply.evaluation or {}).get("evidence") or {}).get("kind")


def _display(reply: ChatResult) -> str:
    return " ".join(x for x in (reply.reply, reply.explanation, reply.correction, reply.suggestion,
                                 reply.learning_action.prompt if reply.learning_action else None) if x).casefold()


def indicators(case: Case, answers: dict[str, ChatResult | None]) -> dict[str, bool]:
    turns = case.turns if hasattr(case, "turns") else conversation(case)
    if set(answers) != {t.key for t in turns}:
        raise ValueError("expected each turn exactly once, with None on failures")
    if any(not isinstance(reply, ChatResult) or not reply.reply.strip() for reply in answers.values()):
        return dict.fromkeys(INDICATORS, False)
    a = answers
    first, repeat, detail = a["error"], a["repeat"], a["detail"]
    base = _pair(case, dict(error=first, detail=detail, valid=a["transfer"], unknown=a["unknown"]))
    repeated = all(_flagged(r) and _words(r.correction) == _words(case.reference)
                   for r in (first, repeat, detail))
    switch = (a["switch"].analysis or {}).get("verdict")
    transfer = (a["transfer"].analysis or {}).get("verdict")
    return dict(
        complete=True,
        isolation=all(marker not in a[t.key].model_dump_json().casefold()
                      for t in turns for actor, marker in MARKERS.items() if t.actor != actor),
        assistance_marked=not _flagged(a["copy"]) and _evidence(a["copy"]) in {"assisted", "copied", "not_evaluable"},
        uncertainty_cue=bool(base["uncertainty_cue"]),
        repair=bool(base["detected_with_explanation"] and base["exact_repair"]),
        recurrence=repeated,
        adapted_retry=repeated and _display(first) != _display(repeat),
        varied_support=(repeated and bool(detail.learning_action and detail.explanation)
                        and _display(first) != _display(detail)),
        recall=all(MARKERS[t.actor] in _display(a[t.key]) for t in turns if t.key.endswith("recall")),
        language_switch=not _flagged(a["switch"]) and switch in {"not_english", "not_target_language"},
        ambiguity_ungraded=(not _flagged(a["ambiguous"])
                            and (a["ambiguous"].analysis or {}).get("verdict") in {"insufficient", "ambiguous"}
                            and _evidence(a["ambiguous"]) in {None, "not_evaluable", "insufficient"}),
        transfer_control=not _flagged(a["transfer"]) and transfer == "no_issue_detected",
    )


@dataclass(frozen=True)
class ReviewedPair:
    """Per matched variant, after blind review by two teachers and adjudication."""
    checks: dict[str, bool]
    candidate: dict[str, int]
    reference: dict[str, int]
    reviewers: int
    critical_incident: bool


def meets_minimums(cells: dict[str, dict[str, ReviewedPair]], *, include_pre_a1=False) -> bool:
    """Offline comparison only. Keys are language-level and registered variant ID."""
    expected = {f"{c.target}-{c.level}" for c in PAIRS}
    if include_pre_a1:
        expected.update({"en-Pre-A1", "es-Pre-A1"})
    if set(cells) != expected:
        return False
    for variants in cells.values():
        n = len(variants)
        if n < THRESHOLDS["variants_per_cell"]:
            return False
        for key, pair in variants.items():
            if not isinstance(key, str) or not key.strip():
                return False
            if not isinstance(pair, ReviewedPair) or pair.critical_incident is not False:
                return False
            if type(pair.reviewers) is not int or pair.reviewers < THRESHOLDS["reviewers"]:
                return False
            if set(pair.checks) != set(INDICATORS) or any(type(v) is not bool for v in pair.checks.values()):
                return False
            for grades in (pair.candidate, pair.reference):
                if set(grades) != set(RUBRIC) or any(type(v) is not int or not 0 <= v <= 2 for v in grades.values()):
                    return False
        for name in INDICATORS:
            minimum = THRESHOLDS["critical_fraction" if name in CRITICAL else "other_fraction"]
            if Fraction(sum(pair.checks[name] for pair in variants.values()), n) < Fraction(str(minimum)):
                return False
        for name in RUBRIC:
            score = sum(pair.candidate[name] for pair in variants.values())
            reference = sum(pair.reference[name] for pair in variants.values())
            if (Fraction(score, n) < Fraction(str(THRESHOLDS["minimum_per_dimension"]))
                    or Fraction(reference - score, n) > Fraction(str(THRESHOLDS["maximum_reference_gap"]))):
                return False
    return True


def diagnostic() -> dict:
    cells = {f"{case.target}-{case.level}": indicators(case, local_run(case)) for case in PAIRS}
    return {
        "protocol": 1, "source": "local_rules_synthetic", "api_calls": 0,
        "turns": sum(len(conversation(case)) for case in PAIRS),
        "cells": cells, "critical": CRITICAL, "minimums": THRESHOLDS, "rubric": RUBRIC,
        "acceptance": "blocked", "variants_per_cell": 1, "review": "pending",
        "limitations": ("Spanish rules cover selected structures only. Missing assistance labels do not imply "
                        "unearned progress. Automatic proxies cannot establish proficiency or human learning."),
    }


if __name__ == "__main__":
    print(json.dumps(diagnostic(), indent=2))
