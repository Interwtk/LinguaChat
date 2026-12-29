"""Classify teaching work without knowing a provider, price or model identifier."""
from dataclasses import dataclass
import re
from typing import Literal, Protocol

from ai.evaluator_contract import CHAT_RULES, MANIPULATION
from ai.schemas import ChatMode, ChatResult, LanguageLevel

Role = Literal["basic", "tutor", "advanced", "fallback"]


class TutorAdapter(Protocol):
    """Bound by server code only. Every response still passes the local evidence checks."""

    name: str

    def generate(self, user_message: str, level: LanguageLevel, history: list[dict],
                 user_profile: dict | None = None, *, route: Role) -> ChatResult: ...


def shadow_route(level: LanguageLevel, local: ChatResult, word_count: int, *,
                 profile: dict | None = None, turns: int = 0, greeting: bool = False) -> Role:
    """Recommend a role. Neither raw history nor provider instructions are needed."""
    evidence = local.analysis or {}
    if local.mission_feedback or evidence.get("safety") or evidence.get("guided"):
        return "fallback"
    vocabulary = local.mode == ChatMode.TRANSLATION
    if vocabulary and (not local.word_to_use or evidence.get("confidence") != "high"):
        return "fallback"  # Preserve a clear local abstention on unknown terms.

    profile = profile or {}
    prefs = profile.get("tutor_preferences")
    prefs = prefs if isinstance(prefs, dict) else {}
    detailed = prefs.get("explanation_depth") == "detailed"
    support = (detailed or prefs.get("pace") == "slow_clear"
               or profile.get("assistance") not in (None, "none") or evidence.get("retrieval"))
    findings = evidence.get("findings") or []
    recurrent = evidence.get("strategy") == "guided_retrieval"
    uncertain = evidence.get("confidence") == "low" or evidence.get("verdict") == "insufficient"
    if (len(findings) > 1 or (recurrent and detailed)
            or (word_count > 18 and (detailed or turns >= 3 or local.mode == ChatMode.CORRECTION))
            or (len(findings) == 1 and uncertain and turns >= 3)):
        return "advanced"
    if support or turns >= 3 or findings or local.mode == ChatMode.CORRECTION:
        return "tutor"
    if word_count <= 8 and (vocabulary or greeting):
        return "basic"
    if (not uncertain and word_count <= 8 and level in (LanguageLevel.A1, LanguageLevel.A2)
            and evidence.get("verdict") == "no_issue_detected"):
        return "basic"
    return "tutor"


@dataclass(frozen=True)
class SimulationLimits:
    """Trusted scenario inputs only. Neither these values nor a plan grant a lease."""
    budget_fits: bool = False
    remaining_ms: int = 0
    predicted_ms: int | None = None
    prior_attempts: int = 0

    def fits(self) -> bool:
        return (self.budget_fits is True and type(self.prior_attempts) is int
                and self.prior_attempts == 0 and type(self.predicted_ms) is int
                and type(self.remaining_ms) is int and 0 < self.predicted_ms <= self.remaining_ms)


@dataclass(frozen=True)
class TurnPlan:
    """A shadow decision. Never include text, identifiers, scores or provider controls."""
    action: Literal["local", "clarify", "abstain", "propose"]
    reason: str
    candidate: Role | None = None


# No probabilistic meaning. These labels restrict local correction to known
# structures; the public calibration script measures the resulting error rate.
_EN_RULES = frozenset(CHAT_RULES)
_ES_RULES = frozenset({
    "es_gender_article", "es_verb_agreement", "es_collocation", "es_llamo_es",
    "es_missing_me", "es_mi_me", "es_ser_estar_feeling", "es_ser_estar_origin",
    "es_conjugation_yo", "es_gustar_structure", "es_negation_position",
})
_EXAMPLE = re.compile(r"\b(?:example|rephrase|rewrite|paraphrase|ejemplo|reformula|reescribe)\b", re.I)
_DISCOURSE = re.compile(r"\b(?:argument|discourse|essay|ambiguity|coherence|argumento|discurso|ensayo|ambigüedad|coherencia)\b", re.I)


def plan_turn(message: str, level: LanguageLevel, local: ChatResult, *, target: str,
              profile: dict | None = None, turns: int = 0,
              limits: SimulationLimits = SimulationLimits()) -> TurnPlan:
    """Select a pedagogical action, then check feasibility without trading down quality."""
    from ai.advanced_feedback import EXPLANATIONS, usage_feedback
    from ai.guided_scope import activity_reply
    from ai.local_engine import GREETINGS, normalize
    from ai.safety import assess

    profile = profile or {}
    evidence = local.analysis or {}
    verdict = evidence.get("verdict")
    safety = assess(message)
    if (safety.blocked or safety.care_note or evidence.get("safety")
            or MANIPULATION.search(message) or target not in ("en", "es")):
        return TurnPlan("abstain", "protected")
    if local.mission_feedback or profile.get("mission_context") or evidence.get("scenario"):
        return TurnPlan("local", "closed_task")
    if evidence.get("retrieval") or evidence.get("story") or (target == "en" and activity_reply(message)):
        return TurnPlan("local", "owned_activity")
    if note := usage_feedback(message, spanish=target == "es"):
        if note.text != local.reply or local.correction:
            return TurnPlan("abstain", "unsupported_usage")
        return TurnPlan("clarify" if note.kind == "ambiguity" else "local", note.kind)
    if local.mode == ChatMode.TRANSLATION:
        return (TurnPlan("local", "known_term") if local.word_to_use and evidence.get("confidence") == "high"
                else TurnPlan("abstain", "unknown_term"))
    if target == "es" and re.search(r"\bqu[eé] significa\b", message, re.I):
        from ai.es_tutor import GLOSSARY, _fold
        word = re.fullmatch(r"que significa (\w+)", _fold(message))
        if word and word[1] in GLOSSARY:
            return TurnPlan("local", "known_term")
        return TurnPlan("abstain", "unknown_term")
    if verdict in ("not_target_language", "not_english"):
        return TurnPlan("local", "language_support")
    if (target == "en" and normalize(message) in GREETINGS) or (
            target == "es" and any(f.get("type") == "recognised" for f in evidence.get("findings", []))):
        return TurnPlan("local", "guided")
    count = len(message.split())
    findings = evidence.get("findings") or []
    if any(f.get("type") == "clarification" for f in findings):
        return TurnPlan("clarify", "unclear")
    prefs = profile.get("tutor_preferences")
    prefs = prefs if isinstance(prefs, dict) else {}
    detailed = prefs.get("explanation_depth") == "detailed"
    needs_help = profile.get("assistance") not in (None, "none") or prefs.get("pace") == "slow_clear"
    correction = bool(local.correction) or verdict == "error"
    if correction and len(findings) == 1 and local.correction and local.explanation:
        item = findings[0]
        known = (target == "es" and evidence.get("engine") == "es_local_rules"
                 and item.get("type") in _ES_RULES) or (
                     target == "en" and evidence.get("source") == "local_rules"
                     and evidence.get("corrected") == local.correction
                     and (item.get("rule") in _EN_RULES or
                          (item.get("facts") or {}).get("structure") in EXPLANATIONS))
        if known and (target == "es" or (item.get("confidence") in ("medium", "high")
                                          and evidence.get("confidence") in ("medium", "high"))):
            return TurnPlan("local", "bounded_repair")
    example = bool(_EXAMPLE.search(message))
    discourse = bool(_DISCOURSE.search(message))
    if not correction and not example and not discourse and (
            verdict == "ambiguous" or (verdict == "insufficient" and count <= 3)
            or message.rstrip().endswith(("...", "…"))):
        return TurnPlan("clarify", "unclear")
    # No finding is not proof of correctness. A request for new language is
    # different from the task of verifying an existing answer.
    workload = shadow_route(level, local, count, profile=profile, turns=turns)
    if workload == "fallback":
        return TurnPlan("abstain", "outside_scope")
    if (discourse and (count > 30 or detailed or turns >= 4)) or (
            workload == "advanced" and count > 40 and len(findings) > 1):
        role, reason = "advanced", "discourse"
    elif (example and not correction and not discourse and not detailed and not needs_help
          and turns < 3 and count <= 12 and prefs.get("goal") not in ("work", "school")):
        role, reason = "basic", "example"
    else:
        role, reason = "tutor", "verify_repair" if correction else "conversation"
    if not limits.fits():
        return TurnPlan("abstain", "resource_limit", role)
    return TurnPlan("propose", reason, role)
