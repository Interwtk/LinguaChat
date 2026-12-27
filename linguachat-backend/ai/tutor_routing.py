"""Offline recommendations only. No candidate id selects a live transport."""
from ai.schemas import ChatMode, ChatResult, LanguageLevel

CANDIDATES = {
    "basic": "gpt-6.1-terra",
    "tutor": "gpt-6.2-sol",
    "advanced": "gpt-6.3-astra",
    "fallback": "local",
}


def shadow_route(level: LanguageLevel, local: ChatResult, word_count: int) -> str:
    """Explore a workload split without adding another call or changing a grade."""
    evidence = local.analysis or {}
    if local.mission_feedback or evidence.get("safety") or evidence.get("guided"):
        return "fallback"
    if (level in {LanguageLevel.C1, LanguageLevel.C2} or word_count > 18
            or len(evidence.get("findings") or []) > 1):
        return "advanced"
    if (level in {LanguageLevel.A1, LanguageLevel.A2} and word_count <= 8
            and local.mode != ChatMode.CORRECTION and not evidence.get("retrieval")):
        return "basic"
    return "tutor"
