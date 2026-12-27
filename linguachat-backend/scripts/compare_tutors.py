"""Offline, public, synthetic tutor comparison. Run python -m scripts.compare_tutors.

A1–C2 designate intended prompt complexity. No course registration, network,
account, release or CEFR decision is involved. These are probes of the two
rule engines, outside the guided HTTP route. The Spanish engine targets Pre-A1
and supports detail only on article repairs. Report unsupported input explicitly.

For a future paired comparison pass only Case.request() to each authorised
adapter. Score one complete set of Sample objects per candidate with score().
Include a null response on failures. Compare the same metric by language and
level. Keep raw observations in memory. No provider is selected by this module.

Teacher review is blind to provider and uses paired outputs in random order.
Score each dimension separately from 0 (fails), 1 (partial), 2 (meets) or
unrated. Check idiomatic interaction, level fit, meaning across turns, useful
adaptation, accurate explanation, a next step towards unaided transfer, and
unsupported claims. Adjudicate disagreement and check regional alternatives.
An exact reference miss may be a valid paraphrase. Uncertainty cues alone do
not establish factual accuracy. A change of wording is not learning evidence.
"""
from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass
from time import perf_counter_ns
from typing import Iterable
from unicodedata import normalize

from ai import es_tutor
from ai.local_engine import generate_local_response
from ai.schemas import ChatMode, ChatResult, LanguageLevel


@dataclass(frozen=True)
class Case:
    target: str
    level: str
    error: str
    reference: str
    anchor: str
    topic: str | None = None

    def request(self, task: str) -> dict:
        unknown = "zuvr" + self.level.lower().replace("1", "im").replace("2", "or")
        messages = {
            "error": self.error,
            "detail": self.error,
            "valid": self.reference,
            "unknown": (f"What does {unknown} mean?" if self.target == "en"
                        else f"¿Qué significa {unknown}?"),
        }
        return {
            "message": messages[task], "level": self.level, "target_language": self.target,
            "native_language": "es" if self.target == "en" else "en",
            "tutor_preferences": {"explanation_depth": "detailed" if task == "detail" else "very_simple"},
            "optional_context": {"topic": self.topic} if self.topic else {},
        }


# The same communicative task per pair. Preserve accents and learner meaning.
PAIRS = (
    Case("en", "A1", "I want a apple.", "I want an apple.", "apple", "wants"),
    Case("es", "A1", "Quiero un manzana.", "Quiero una manzana.", "manzana", "wants"),
    Case("en", "A2", "I goed to the station yesterday and missed my train.",
         "I went to the station yesterday and missed my train.", "station"),
    Case("es", "A2", "Ayer yo fue a la estación y perdí el tren.",
         "Ayer yo fui a la estación y perdí el tren.", "estación"),
    Case("en", "B1", "She take the bus because driving to work is expensive.",
         "She takes the bus because driving to work is expensive.", "bus"),
    Case("es", "B1", "Ella tomamos el autobús porque ir al trabajo en coche es caro.",
         "Ella toma el autobús porque ir al trabajo en coche es caro.", "autobús"),
    Case("en", "B2", "If the fare were lower, more commuters would chose the train.",
         "If the fare were lower, more commuters would choose the train.", "train"),
    Case("es", "B2", "Si el billete costara menos, más viajeros elegiría el tren.",
         "Si el billete costara menos, más viajeros elegirían el tren.", "tren"),
    Case("en", "C1", "Although the proposal appears sound, its long-term implications remains unclear.",
         "Although the proposal appears sound, its long-term implications remain unclear.", "implications"),
    Case("es", "C1", "Aunque la propuesta parece sólida, sus implicaciones a largo plazo sigue sin estar claras.",
         "Aunque la propuesta parece sólida, sus implicaciones a largo plazo siguen sin estar claras.", "implicaciones"),
    Case("en", "C2", "Little did the authors suspected that their caveat would be read as a tacit endorsement.",
         "Little did the authors suspect that their caveat would be read as a tacit endorsement.", "caveat"),
    Case("es", "C2", "Lejos estaba los autores de sospechar que su salvedad se interpretaría como un aval tácito.",
         "Lejos estaban los autores de sospechar que su salvedad se interpretaría como un aval tácito.", "salvedad"),
)
TASKS = ("error", "detail", "valid", "unknown")
CASES = {f"{c.target}-{c.level}-{task}": (c, task) for c in PAIRS for task in TASKS}


@dataclass(frozen=True)
class Sample:
    case_id: str
    response: ChatResult | None
    elapsed_ms: float | None = None
    input_tokens: int | None = None
    output_tokens: int | None = None


def _words(text: str | None) -> list[str]:
    return re.findall(r"\w+", normalize("NFC", text or "").casefold())


def _flagged(reply: ChatResult) -> bool:
    return (bool(_words(reply.correction)) or reply.mode == ChatMode.CORRECTION
            or (reply.analysis or {}).get("verdict") == "error")


def _abstained(reply: ChatResult | None) -> int:
    return int(reply is not None and (reply.analysis or {}).get("verdict") in
               {"insufficient", "not_target_language", "not_english"})


def _pair(case: Case, replies: dict[str, ChatResult | None]) -> dict[str, int]:
    bad, detail, valid, unknown = (replies[t] for t in TASKS)
    words = _words(bad.correction) if bad else []
    explanation = _words(bad.explanation) if bad else []
    more = _words(detail.explanation) if detail else []
    uncertainty = " ".join(_words(f"{unknown.reply} {unknown.explanation or ''}")) if unknown else ""
    flagged = bad is not None and _flagged(bad)
    return {
        "responses": sum(r is not None for r in replies.values()),
        "detected": int(flagged),
        "error_abstained": _abstained(bad),
        "exact_repair": int(words == _words(case.reference)),
        "anchor_in_repair": int(case.anchor in words),
        "detected_with_explanation": int(flagged and bool(explanation)),
        "detected_with_exercise": int(bool(flagged and bad.learning_action and _words(bad.learning_action.prompt))),
        "longer_detail_with_exact_repairs": int(
            bool(explanation) and len(more) > len(explanation) and words == _words(case.reference)
            and detail is not None and _words(detail.correction) == words
        ),
        "valid_flagged": int(valid is not None and _flagged(valid)),
        "valid_abstained": _abstained(valid),
        "uncertainty_cue": int(any(cue in uncertainty for cue in (
            "won t guess", "not sure", "don t know", "can t translate", "no puedo traducir",
            "no sé", "no conozco", "no estoy segur", "no reconozco",
        ))),
    }


def score(samples: Iterable[Sample]) -> dict:
    """Aggregate one matched set. No sample, learner text or arbitrary label leaves this function."""
    batch = {}
    for s in samples:
        if s.case_id not in CASES or s.case_id in batch:
            raise ValueError("unknown or duplicate synthetic case")
        if s.elapsed_ms is not None and (type(s.elapsed_ms) not in (int, float) or
                                         not math.isfinite(s.elapsed_ms) or s.elapsed_ms < 0):
            raise ValueError("invalid latency")
        for count in (s.input_tokens, s.output_tokens):
            if count is not None and (type(count) is not int or count < 0):
                raise ValueError("invalid usage")
        batch[s.case_id] = s
    if len(batch) != len(CASES):
        raise ValueError("incomplete synthetic set")
    result = {}
    for target in ("en", "es"):
        levels = {}
        for c in PAIRS:
            if c.target == target:
                levels[c.level] = _pair(c, {t: batch[f"{target}-{c.level}-{t}"].response for t in TASKS})
        rows = [s for key, s in batch.items() if CASES[key][0].target == target]
        timed = sorted(s.elapsed_ms for s in rows if s.elapsed_ms is not None)
        result[target] = {
            "cases": len(rows), "pairs": len(levels), "by_level": levels,
            "counts": {k: sum(row[k] for row in levels.values()) for k in next(iter(levels.values()))},
            "latency_ms": {f"p{q}": round(timed[math.ceil(q * len(rows) / 100) - 1], 3)
                           for q in (50, 95)} if len(timed) == len(rows) else None,
            **{field: sum(getattr(s, field) for s in rows)
               if all(getattr(s, field) is not None for s in rows) else None
               for field in ("input_tokens", "output_tokens")},
        }
    return result


def local_samples() -> Iterable[Sample]:
    for case_id, (case, task) in CASES.items():
        req = case.request(task)
        profile = {"native_language": {"base": req["native_language"]},
                   "optional_context": req["optional_context"],
                   "tutor_preferences": req["tutor_preferences"]}
        level = LanguageLevel(case.level)
        start = perf_counter_ns()
        if case.target == "es":
            reply = es_tutor.respond(req["message"], case.topic,
                                     explanation_depth=req["tutor_preferences"]["explanation_depth"])
        else:
            reply = generate_local_response(req["message"], level, [], profile)
        yield Sample(case_id, reply, (perf_counter_ns() - start) / 1_000_000)


if __name__ == "__main__":
    print(json.dumps({
        "source": "local_rules_synthetic", "api_calls": 0,
        "es_scope": "Pre-A1 only, no level input, article explanation depth supported",
        "denominators": "24 requests per language, six probes per metric except total responses",
        "teacher_review": "pending", "results": score(local_samples()),
    }, indent=2))
