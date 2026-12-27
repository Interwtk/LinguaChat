"""Classify teaching work without knowing a provider, price or model identifier."""
from typing import Literal, Protocol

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
