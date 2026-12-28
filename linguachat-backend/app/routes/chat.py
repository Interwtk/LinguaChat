import hashlib
import json
import os
import re

from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from ai.chat_evaluation import safe_assistance
from ai.engine import generate_response
from ai import es_tutor, guided_tutor
from ai.guided_scope import activity_reply, guided_feedback, guided_mode, in_scope, neutral_reply
from ai.local_engine import RETRIEVAL_ITEMS
from ai.remote_budget import remote_scope
from ai.scenarios import scenario_list
from ai.safety import ALLOW, assess, assess_turn, log_verdict, safety_reply, screen_reply
from ai.schemas import ChatMode, ChatResult, LanguageInfo, LanguageLevel, LearningAction, MissionContext
from ai.tutor_i18n import say
from app.auth.account_limits import admitted_subject
from app.services.memory import EMAIL_PATTERN, LONG_NUMBER_PATTERN, SECRET_PATTERN, conversation_memory


router = APIRouter()

ALLOWED_PREFERENCES = {
    "goal",
    "style",
    "tutor_personality",
    "topics",
    "interests",
    "native_language",
    "practice_intent",
    "detected_level",
    "correction_style",
}

ALLOWED_TUTOR_PREFERENCES = {
    "correction_style",
    "tone",
    "pace",
    "explanation_depth",
    "interests",
    "goal",
    "learner_style",
}

# Lingua is the only tutor. "lingo" (legacy) and "chatto" (the mascot) are not
# tutors: whatever a client sends, Lingua answers.
ALLOWED_COMPANIONS = {"lingua"}

LANGUAGE_NAMES = {
    "ar": "Arabic",
    "de": "German",
    "en": "English",
    "es": "Spanish",
    "fr": "French",
    "hi": "Hindi",
    "it": "Italian",
    "ja": "Japanese",
    "ko": "Korean",
    "pt": "Portuguese",
    "ru": "Russian",
    "tr": "Turkish",
    "zh": "Chinese",
}


def _safe_preferences(preferences: dict) -> dict:
    safe = {}
    for key in ALLOWED_PREFERENCES:
        value = preferences.get(key)
        if isinstance(value, str):
            safe[key] = value.strip()[:80]
        elif isinstance(value, list):
            safe[key] = [item.strip()[:80] for item in value[:10] if isinstance(item, str)]
    return safe


def _safe_tutor_preferences(preferences: dict) -> dict:
    safe = {}
    for key in ALLOWED_TUTOR_PREFERENCES:
        value = preferences.get(key)
        if isinstance(value, str):
            safe[key] = value.strip()[:80]
        elif isinstance(value, list):
            safe[key] = [item.strip()[:80] for item in value[:10] if isinstance(item, str)]
    return safe


# A request without its own session id shares this one. Nothing is remembered
# under it: one client's turns must never reach another client's context.
SHARED_SESSION = "local-session"
# A conversation id is the only key to its memory, so it must be unguessable:
# the app sends "session-<uuid>". Anything shorter is served, never remembered.
MIN_MEMORY_ID_LENGTH = 24


def _stateless(request: Request, subject: str | None) -> bool:
    """Only local development supports conversation IDs without verified identity."""
    return subject is None and (
        getattr(request.app.state, "stateless_public", False) or os.getenv("VERCEL") == "1"
    )


def _memory_id(session_id: str, subject: str | None, course: str) -> str:
    """Bind the server session to its owner and the resolved course.

    Preserve the app's existing local development keys. A reused or mismatched
    client suffix cannot select a different course or a verified key.
    """
    if len(session_id) < MIN_MEMORY_ID_LENGTH:
        return ""
    prefix = "lc:v2:"
    if (subject is None and not session_id.startswith(prefix)
            and session_id.endswith(":es") == (course == "es")):
        return session_id
    key = json.dumps([subject, course, session_id], ensure_ascii=True)
    return prefix + hashlib.sha256(key.encode("ascii")).hexdigest()


class ScenarioTurn(BaseModel):
    id: str = Field(min_length=1, max_length=40)
    step: int = Field(default=0, ge=0, le=20)
    attempt: int = Field(default=0, ge=0, le=20)


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    level: LanguageLevel = LanguageLevel.A1
    mode: str | None = None
    history: list[dict] = Field(default_factory=list)
    session_id: str = Field(default=SHARED_SESSION, min_length=1, max_length=128)
    preferences: dict = Field(default_factory=dict)
    native_language: str | LanguageInfo | dict | None = None
    interface_language: str | LanguageInfo | dict | None = None
    target_language: str | LanguageInfo | dict | None = None
    mission_context: MissionContext | dict | None = None
    missionContext: MissionContext | dict | None = None
    tutor_preferences: dict | None = None
    active_companion: str | None = None
    user_id: str | None = None
    # The one small thing Lingua may be told to remember for this turn, e.g.
    # {"remembered_like": "music"}. Deliberately narrow: no history, no scores,
    # no mastery, no activity events — anything else is ignored, not stored.
    optional_context: dict | None = None
    # P3: what the learner's own device remembers across days about rules
    # Lingua corrected before — rule ids, a status, which verbs were already
    # practised. Never sentences. Validated below; anything else is dropped.
    learning_memory: list | None = None
    # P5: how this message was produced, as the device knows it ("none",
    # "suggestion_sent" when the learner sent a suggestion Lingua offered, …).
    # A closed set; anything else is treated as "none". It can only LOWER what
    # the turn is worth (assisted is never independent), never raise it.
    assistance: str | None = None
    # P-guided: which scenario step this message answers. The server's catalogue
    # decides what that means; an unknown or closed id is treated as no scenario.
    scenario: ScenarioTurn | None = None


def _language_name(base: str) -> str:
    return LANGUAGE_NAMES.get(base.lower(), base.upper() if base else "English")


def _model_to_dict(model, **kwargs) -> dict:
    if hasattr(model, "model_dump"):
        return model.model_dump(**kwargs)
    return model.dict(**kwargs)


def _normalize_language(value, fallback_code: str = "en") -> LanguageInfo:
    if isinstance(value, LanguageInfo):
        raw = _model_to_dict(value)
    elif isinstance(value, dict):
        raw = value
    elif isinstance(value, str):
        raw = {"code": value}
    else:
        raw = {"code": fallback_code}

    code = str(raw.get("code") or fallback_code).strip() or fallback_code
    code = code.replace("_", "-")
    base = str(raw.get("base") or code.split("-", 1)[0] or fallback_code).strip().lower()
    name = str(raw.get("name") or _language_name(base)).strip()
    return LanguageInfo(code=code, base=base, name=name)


SUPPORTED_TARGETS = {"en": LanguageInfo(code="en", base="en", name="English"), "es": es_tutor.TARGET}


def _normalize_target_language(value, native_base: str = "en") -> LanguageInfo:
    """English unless the client asks for a course this server teaches.

    Spanish is the only other target (the Spanish course); it is never accepted
    for a learner whose own language is Spanish. Anything else is English, as it
    always was.
    """
    raw = value.get("base") or value.get("code") if isinstance(value, dict) else getattr(value, "base", None) or value
    base = str(raw or "en").split("-")[0].strip().lower()
    if base == "es" and native_base != "es":
        return SUPPORTED_TARGETS["es"]
    return SUPPORTED_TARGETS["en"]


ALLOWED_OPTIONAL_CONTEXT = {"remembered_like"}

# A topic is a catalogue id chosen by the client, never prose: one lowercase word,
# optionally with underscores. A facet is the short phrase that describes it
# ("game worlds"), so it may contain spaces — and nothing else.
TOPIC_ID_PATTERN = re.compile(r"^[a-z][a-z0-9_]{0,31}$")
TOPIC_FACET_PATTERN = re.compile(r"^[a-z][a-z ]{0,39}$")


def _safe_topic(value) -> str | None:
    """A topic we can pass on, or nothing at all.

    Deliberately a SHAPE check rather than a copy of the catalogue: the server has
    no business owning a product taxonomy, and an id it has never heard of is
    harmless as conversational context. What it must refuse is anything that is
    not an id — a sentence, an instruction, a URL, a name — because that is how a
    hint becomes an injection.
    """
    if not isinstance(value, str):
        return None
    text = value.strip().lower()
    return text if TOPIC_ID_PATTERN.match(text) else None


def _safe_topic_facet(value) -> str | None:
    if not isinstance(value, str):
        return None
    text = " ".join(value.strip().lower().split())
    return text if TOPIC_FACET_PATTERN.match(text) else None


MEMORY_RULES = {"past_irregular", "past_marker", "third_person", "article"}
MEMORY_STATUSES = {"observed", "recurring", "improving", "holding"}
MEMORY_STRATEGIES = {"brief_explanation", "contrast_example", "guided_retrieval"}
_MEMORY_BASES = {rule: {base for base, _ in items} for rule, items in RETRIEVAL_ITEMS.items()}


def _safe_learning_memory(value) -> list[dict]:
    """At most eight known rules, each with a few closed-set fields."""
    if not isinstance(value, list):
        return []
    safe, seen = [], set()
    for item in value[:8]:
        if not isinstance(item, dict) or not isinstance(item.get("rule"), str):
            continue
        if item["rule"] not in MEMORY_RULES or item["rule"] in seen:
            continue
        seen.add(item["rule"])
        entry = {"rule": item["rule"], "due": item.get("due") is True}
        if isinstance(item.get("status"), str) and item["status"] in MEMORY_STATUSES:
            entry["status"] = item["status"]
        if isinstance(item.get("preferred_strategy"), str) and item["preferred_strategy"] in MEMORY_STRATEGIES:
            entry["preferred_strategy"] = item["preferred_strategy"]
        choices = _MEMORY_BASES.get(item["rule"], set())
        words = item.get("bases")
        bases = list(dict.fromkeys(
            word for word in words[:12] if isinstance(word, str) and word in choices
        )) if isinstance(words, list) else []
        if bases:
            entry["bases"] = bases[:12]
        safe.append(entry)
    return safe


def _safe_optional_context(value) -> dict:
    """Keep only the handful of short, harmless hints we actually understand.

    Anything else a client sends — a profile, a score, a list of past answers —
    is dropped here rather than reaching the tutor or the logs.
    """
    if not isinstance(value, dict):
        return {}
    safe = {}
    for key in ALLOWED_OPTIONAL_CONTEXT:
        raw = value.get(key)
        if isinstance(raw, str):
            text = raw.strip()
            if text and not any(pattern.search(text[:360]) for pattern in (
                EMAIL_PATTERN, SECRET_PATTERN, LONG_NUMBER_PATTERN
            )):
                safe[key] = text[:40]
    topic = _safe_topic(value.get("topic"))
    if topic:
        safe["topic"] = topic
        facet = _safe_topic_facet(value.get("topic_facet"))
        if facet:
            safe["topic_facet"] = facet
    return safe


def _normalize_mission_context(value) -> dict | None:
    if value is None:
        return None
    if isinstance(value, MissionContext):
        return _model_to_dict(value, exclude_none=True)
    if isinstance(value, dict):
        return _model_to_dict(MissionContext(**value), exclude_none=True)
    return None


def _safety_result(verdict, native_language: LanguageInfo, target_language: LanguageInfo) -> ChatResult:
    """A safe, localized reply. Nothing about the message is evaluated or kept."""
    return ChatResult(
        reply=safety_reply(verdict.category, native_language.base),
        correction=None,
        explanation=None,
        suggestion=None,
        mode=ChatMode.CHAT,
        detected_language=native_language,
        target_language=target_language,
        analysis={"verdict": "not_evaluated", "findings": [], "safety": {"category": verdict.category, "action": verdict.action}},
    )


def _guided_result(native_language: LanguageInfo, target_language: LanguageInfo, engine_verdict: str | None = None) -> ChatResult:
    """The honest turn for what the tutor cannot read: no praise, no correction, no quote.

    It is never evidence: the learner's record reads it as text in another
    language or as too little to judge, whatever the rules thought they saw.
    """
    lang = native_language.base
    return ChatResult(
        reply=say("guided_reply", lang),
        correction=None,
        explanation=None,
        suggestion=say("guided_suggestion", lang),
        mode=ChatMode.CHAT,
        learning_action=LearningAction(type="complete_sentence", prompt=say("guided_activity", lang), options=None),
        focus=say("focus_practice", lang),
        detected_language=native_language,
        target_language=target_language,
        analysis={"verdict": "not_english" if engine_verdict == "not_english" else "insufficient",
                  "confidence": "low", "findings": [], "source": "local_rules", "guided": True},
    )


def _safe_history(items: list[dict]) -> list[dict]:
    """Validate complete pairs so filtering cannot attach an orphan to a prior turn."""
    pairs = []
    pending = None
    for item in items[-16:]:
        role = item.get("role")
        text = item.get("text") or item.get("content")
        correction = item.get("correction")
        if (not isinstance(role, str) or not isinstance(text, str) or not text.strip()
                or len(text) > 4000 or assess(text).blocked):
            pending = None
            continue
        role = role.strip().lower()
        if role == "user":
            pending = {"role": "user", "text": text}
            continue
        if (role in {"assistant", "lingua"} and pending
                and (correction is None or (isinstance(correction, str)
                     and len(correction) <= 4000 and not assess(correction).blocked))):
            pairs.extend([pending, {"role": role, "text": text, "correction": correction}])
        pending = None
    return pairs


@router.post("/chat", response_model=ChatResult)
def chat(req: ChatRequest, response: Response, request: Request, subject: str | None = Depends(admitted_subject)):
    session_id = req.session_id.strip()
    message = req.message.strip()

    try:
        preferences = _safe_preferences(req.preferences)
        native_language = _normalize_language(
            req.native_language or preferences.get("native_language") or "en"
        )
        target_language = _normalize_target_language(req.target_language, native_language.base)
        memory_id = "" if _stateless(request, subject) else _memory_id(session_id, subject, target_language.base)
        # Safety first: nothing below (engine, provider, memory) sees a blocked
        # message, and earlier blocked turns a client replays are dropped too.
        earlier = conversation_memory.recent_user_turns(memory_id) if memory_id else []
        if not earlier:
            earlier = [str(item.get("text") or item.get("content") or "") for item in (req.history or [])
                       if isinstance(item, dict) and item.get("role") == "user"][-3:]
        verdict = assess_turn(message, earlier)
        log_verdict(verdict, "input")
        if verdict.blocked:
            ui = _normalize_language(req.native_language or "en")
            response.headers["X-LinguaChat-Provider"] = "safety"
            blocked = _safety_result(verdict, ui, _normalize_target_language(req.target_language, ui.base))
            if req.scenario:
                # the exercise waits where it was; the safety reply does not advance it
                blocked.analysis["scenario"] = {"id": req.scenario.id, "step": req.scenario.step, "attempt": req.scenario.attempt, "turn_class": "safety", "done": False}
            return blocked
        if memory_id:
            conversation_memory.note_user_turn(memory_id, message)
        if req.scenario:
            scenario_language = _normalize_language(req.native_language or "en")
            guided_turn = guided_tutor.respond(req.scenario.id, req.scenario.step, req.scenario.attempt, message, scenario_language,
                                               safe_assistance(req.assistance) != "none")
            if guided_turn:
                response.headers["X-LinguaChat-Provider"] = "scenario"
                if verdict.care_note:
                    guided_turn.reply = f"{guided_turn.reply}\n\n{safety_reply('care_note', scenario_language.base)}"
                return guided_turn
        client_history = _safe_history(req.history)
        history = conversation_memory.context(memory_id, client_history)
        tutor_preferences = _safe_tutor_preferences(req.tutor_preferences or {})
        active_companion = (req.active_companion or "lingua").strip().lower()
        if active_companion not in ALLOWED_COMPANIONS:
            active_companion = "lingua"
        if target_language.base == "es":
            # The Spanish course's local practice partner: its own rules, its own
            # course-scoped memory and the same safety policy.
            topic = _safe_topic(req.optional_context.get("topic")) if isinstance(req.optional_context, dict) else None
            result = es_tutor.contextual_response(
                message, topic, level=req.level, history=history, assistance=req.assistance,
                explanation_depth=tutor_preferences.get("explanation_depth"))
            result.detected_language = native_language
            out = screen_reply(result.reply, result.correction, result.explanation, result.suggestion)
            if out.action != ALLOW:
                log_verdict(out, "output")
                response.headers["X-LinguaChat-Provider"] = "safety"
                return _safety_result(out, native_language, target_language)
            if verdict.care_note:
                result.reply = f"{result.reply}\n\n{safety_reply('care_note', native_language.base)}"
            not_understood = (result.analysis or {}).get("verdict") == "insufficient"
            response.headers["X-LinguaChat-Provider"] = "guided" if not_understood else "local-es"
            if memory_id and not not_understood:
                conversation_memory.add(memory_id, message, result, req.level)
            return result
        mission_context = _normalize_mission_context(req.mission_context or req.missionContext)
        user_profile = {
            "level": req.level.value,
            "native_language": native_language,
            "target_language": target_language,
            "interests": preferences.get("interests") or preferences.get("topics") or [],
            "preferences": preferences,
            "tutor_preferences": tutor_preferences,
            "active_companion": active_companion,
            "recent_errors": conversation_memory.recent_errors(memory_id),
            # Which error rules fired recently, so the tutor can change strategy
            # when an explanation did not work (ai/local_engine.choose_strategy).
            "recent_error_types": conversation_memory.recent_error_types(memory_id),
            "mission_context": mission_context,
            "optional_context": _safe_optional_context(req.optional_context),
            "learning_memory": _safe_learning_memory(req.learning_memory),
            "assistance": safe_assistance(req.assistance),
        }

        with remote_scope(subject, getattr(request.app.state, "reserve_ai", None)):
            generated = generate_response(
                user_message=message,
                level=req.level,
                user_profile=user_profile,
                history=history,
            )
        result = generated.response
        result.detected_language = result.detected_language or native_language
        result.target_language = result.target_language or target_language
        # The same policy on what Lingua is about to say (a correction can echo).
        out = screen_reply(result.reply, result.correction, result.explanation, result.suggestion)
        if out.action != ALLOW:
            log_verdict(out, "output")
            response.headers["X-LinguaChat-Provider"] = "safety"
            return _safety_result(out, native_language, target_language)
        guided = guided_mode() and generated.provider == "local" and not mission_context
        activity = activity_reply(message) if guided else None
        if activity:
            result.reply, result.correction, result.explanation = activity, None, None
        elif guided and result.mode != ChatMode.TRANSLATION and not verdict.care_note:
            # Only the local English story parser can mark a fully matched
            # exercise with a name from its guided vocabulary.
            story = (result.analysis or {}).get("story") is True
            if not story and not in_scope(message, result.correction) and not guided_feedback(message, result):
                response.headers["X-LinguaChat-Provider"] = "guided"
                return _guided_result(native_language, target_language, (result.analysis or {}).get("verdict"))
            result.reply = neutral_reply(result.reply)
        if verdict.care_note:
            result.reply = f"{result.reply}\n\n{safety_reply('care_note', native_language.base)}"
        response.headers["X-LinguaChat-Provider"] = generated.provider
        if memory_id:
            conversation_memory.add(memory_id, message, result, req.level)
        return result
    except Exception:
        return JSONResponse(
            status_code=500,
            content={
                "reply": "Sorry, something went wrong. Please try again.",
                "correction": None,
                "explanation": None,
                "suggestion": "Send a shorter message or restart the backend.",
                "mode": ChatMode.CHAT.value,
                "learning_action": None,
                "focus": None,
                "word_to_use": None,
            },
            headers={"X-LinguaChat-Provider": "local"},
        )


@router.get("/chat/scenarios")
def scenarios(target: str = "en", aux: str = "en"):
    """The open guided scenarios of a course, titled in the learner's language."""
    base = aux.split("-")[0].strip().lower()[:8]
    return {"scenarios": scenario_list("es" if target.split("-")[0].strip().lower() == "es" else "en", base)}


class ForgetRequest(BaseModel):
    # the learner's own conversation ids (English and course-scoped), nothing else
    session_ids: list[str] = Field(min_length=1, max_length=4)


@router.post("/chat/forget")
def forget(req: ForgetRequest, request: Request, subject: str | None = Depends(admitted_subject)):
    """Erase what the server remembers of these conversations, now.

    Holding a conversation id is what lets a client continue it, so the same id
    is enough to end it (with verified sign-in, the same id and the same account).
    Answers only how many were held: no content, ever.
    """
    if _stateless(request, subject):
        return {"forgotten": 0}
    ids = [sid.strip() for sid in req.session_ids if isinstance(sid, str) and 0 < len(sid.strip()) <= 128]
    keys = [_memory_id(sid, subject, course) for sid in ids for course in SUPPORTED_TARGETS]
    return {"forgotten": conversation_memory.forget([key for key in keys if key])}
