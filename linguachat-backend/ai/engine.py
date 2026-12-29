from __future__ import annotations

import logging
from copy import deepcopy
from dataclasses import dataclass, replace

from ai import es_tutor
from ai.guided_scope import activity_reply, guided_mode, in_scope
from ai.local_engine import GREETINGS, generate_local_response, normalize
from ai.openai_tutor import SimulatedBilingualTutor, openai_tutor
from ai.provider_policy import real_provider_allowed
from ai.remote_budget import RemoteUnavailable
from ai.schemas import ChatMode, ChatResult, LanguageLevel
from ai.tutor_routing import SimulationLimits, TutorAdapter, TurnPlan, plan_turn, shadow_route


logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class EngineResult:
    response: ChatResult
    provider: str
    plan: TurnPlan
    # Only the offline harness consumes this field. It is not in the HTTP model.
    proposal: ChatResult | None = None


def prepare_turn(message: str, level: LanguageLevel, profile: dict, history: list[dict],
                 *, limits: SimulationLimits = SimulationLimits()) -> EngineResult:
    """Use the resolved course, not a session suffix, to select local expertise."""
    language = profile.get("target_language", "en")
    if isinstance(language, dict):
        language = language.get("base")
    target = getattr(language, "base", language)
    if target not in ("en", "es"):
        raise ValueError("Unsupported target course")
    if target == "es":
        local = es_tutor.contextual_response(
            message, (profile.get("optional_context") or {}).get("topic"),
            level=level, history=history, assistance=profile.get("assistance"),
            explanation_depth=(profile.get("tutor_preferences") or {}).get("explanation_depth"),
        )
    else:
        local = generate_local_response(message, level, history, profile)
    plan = plan_turn(message, level, local, target=target, profile=profile,
                     turns=len(history), limits=limits)
    return EngineResult(local, "local-es" if target == "es" else "local", plan)


def simulate_turn(message: str, level: LanguageLevel, profile: dict, history: list[dict], *,
                  limits: SimulationLimits, tutor: SimulatedBilingualTutor) -> EngineResult:
    """One optional blind fixture comparison. No SDK, lease, retries or writes."""
    if type(tutor) is not SimulatedBilingualTutor:
        raise TypeError("Only offline bilingual fixtures are supported")
    window = history[-8:]
    result = prepare_turn(message, level, profile, window, limits=limits)
    plan = result.plan
    if plan.action != "propose":
        return result
    try:
        proposal = tutor.generate(message, level, window, profile, route=plan.candidate)
    except RemoteUnavailable:
        return replace(result, plan=TurnPlan("abstain", "unverified", plan.candidate))
    # A separate, reviewed alternative can diverge from an incomplete local
    # rule. Neither its wording nor its activity becomes learning evidence.
    return replace(result, proposal=proposal)


def generate_response(
    user_message: str,
    level: LanguageLevel,
    user_profile: dict | None = None,
    history: list[dict] | None = None,
    *, tutor: TutorAdapter = openai_tutor,
) -> EngineResult:
    short_history = (history or [])[-8:]
    fallback = prepare_turn(user_message, level, user_profile or {}, short_history)
    local = fallback.response
    # The explicit legacy GPT reference arm is separate from the shadow
    # experiment. A candidate role or request field can never opt into it.
    if fallback.provider == "local-es" or not real_provider_allowed():
        return fallback
    if (user_profile or {}).get("mission_context") or fallback.plan.reason in {
        "protected", "usage", "meaning", "register", "ambiguity", "variant", "unsupported_usage",
        "unknown_term", "known_term", "unclear", "language_support",
    } or (local.analysis or {}).get("story"):
        return fallback
    if guided_mode() and (activity_reply(user_message) or not in_scope(user_message, local.correction)):
        return fallback

    route = shadow_route(level, local, len(user_message.split()), profile=user_profile,
                         turns=len(short_history), greeting=normalize(user_message) in GREETINGS)
    if route == "fallback":
        return fallback
    try:
        remote = tutor.generate(
            user_message=user_message, level=level, history=deepcopy(short_history),
            user_profile=deepcopy(user_profile), route=route,
        )
    except Exception:
        logger.warning("Remote tutor unavailable, using local fallback")
        return fallback

    # Only conversational wording is replaceable in this reference arm.
    # Preserve the local prompt, explanation, languages, assessment and keys.
    if not isinstance(remote, ChatResult) or remote.mode != local.mode:
        return fallback
    if local.mode == ChatMode.CORRECTION:
        if (remote.correction or "").strip() != (local.correction or "").strip():
            return fallback
    elif local.mode != ChatMode.CHAT or remote.correction is not None:
        return fallback
    return replace(fallback, response=local.model_copy(update={"reply": remote.reply}), provider=tutor.name)
