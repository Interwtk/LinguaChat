from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Literal

from ai.guided_scope import activity_reply, guided_mode, in_scope
from ai.local_engine import generate_local_response, normalize
from ai.openai_tutor import openai_tutor
from ai.provider_policy import describe_providers, real_provider_allowed
from ai.tutor_routing import shadow_route
from ai.schemas import ChatMode, ChatResult, LanguageLevel


logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class EngineResult:
    response: ChatResult
    provider: Literal["openai", "local"]


def generate_response(
    user_message: str,
    level: LanguageLevel,
    user_profile: dict | None = None,
    history: list[dict] | None = None,
) -> EngineResult:
    short_history = (history or [])[-8:]
    local = generate_local_response(
        user_message=user_message, level=level, history=short_history, user_profile=user_profile,
    )
    fallback = EngineResult(response=local, provider="local")
    if not real_provider_allowed():
        logger.info("%s; chat answered locally", describe_providers())
        return fallback
    if (user_profile or {}).get("mission_context"):
        return fallback
    if guided_mode() and (activity_reply(user_message) or not in_scope(user_message, local.correction)):
        return fallback

    try:
        remote = openai_tutor.generate(
            user_message=user_message, level=level, history=short_history, user_profile=user_profile,
            route=shadow_route(level, local, len(user_message.split())),
        )
    except Exception:
        logger.warning("Remote tutor unavailable, using local fallback")
        return fallback

    # Preserve the same evidence, strategy and review schedule across providers.
    # A conflicting correction must never overwrite the learner's exercise.
    if remote.mode != local.mode:
        return fallback
    if local.mode == ChatMode.CORRECTION:
        if normalize(remote.correction or "") != normalize(local.correction):
            return fallback
        local.reply = remote.reply
        return EngineResult(response=local, provider="openai")
    if local.mode == ChatMode.CHAT:
        remote.analysis, remote.evaluation = local.analysis, local.evaluation
        if (local.analysis or {}).get("retrieval"):
            remote.learning_action = local.learning_action
            remote.focus, remote.suggestion = local.focus, local.suggestion
    return EngineResult(response=remote, provider="openai")
