"""Lingua's local Spanish practice partner (target_language = es).

A rule-based conversation for the Spanish Pre-A1 course, not a generative
model, and it says so when it matters:

  * it walks a short itinerary of Pre-A1 topics (name, how you are, where you
    are from, likes, wants, goodbye) and asks one question at a time, in
    Spanish;
  * it recognises the answers the course teaches, including regional forms;
  * it corrects only what it can name with confidence — the same calques and
    ser/estar, gustar and gender errors as the lesson evaluator
    (src/learning/courses/es/evaluator.js) — and explains them in English;
  * anything it cannot read is NOT corrected: Lingua says she did not follow,
    in Spanish and English, and offers a guided question instead.

The client tells it which topic it last asked (`optional_context.topic`, a
validated id) and can select a short or detailed article explanation. Explanations are in
English because the Spanish course is offered only with English explanations.
"""
from __future__ import annotations

import re
import unicodedata

from ai.es_repairs import agreement
from ai.schemas import ChatMode, ChatResult, LanguageInfo, LearningAction

TARGET = LanguageInfo(code="es", base="es", name="Spanish")
TOPICS = ["name", "wellbeing", "origin", "likes", "wants", "goodbye"]

QUESTIONS = {
    "name": "¡Hola! Me llamo Lingua. ¿Cómo te llamas?",
    "wellbeing": "¿Cómo estás hoy?",
    "origin": "¿De dónde eres?",
    "likes": "¿Qué te gusta? Por ejemplo: la música, el café, el fútbol…",
    "wants": "Estamos en un café. ¿Qué quieres tomar?",
    "goodbye": "Me tengo que ir. ¡Hasta luego!",
}
MODELS = {
    "name": "Me llamo Ana.", "wellbeing": "Bien, gracias. ¿Y tú?", "origin": "Soy de Chicago.",
    "likes": "Me gusta la música.", "wants": "Un café, por favor.", "goodbye": "¡Adiós, hasta luego!",
}


def _fold(text: str) -> str:
    s = unicodedata.normalize("NFD", str(text or "").lower())
    s = "".join(ch for ch in s if not ("̀" <= ch <= "ͯ") or ch == "̃")
    s = unicodedata.normalize("NFC", s)
    s = re.sub(r"[^\w\s]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def _has(pattern: str, f: str) -> bool:
    return re.search(pattern, f) is not None


ENGLISH = r"\b(my name|i am|i m|hello|how are you|where are you|i like|i want|please|thank you|thanks|nice to meet|good morning|what is your|what s your)\b"
SPANISH_HINT = r"\b(hola|me|soy|estoy|eres|de|el|la|un|una|por favor|gracias|que|como|tu|usted|quiero|gusta|llamo|bien|muy)\b"

# known nouns and their gender, for article agreement (never guessed for others)
NOUNS = {
    "cafe": ("m", "café"), "te": ("m", "té"), "agua": ("f", "agua"), "musica": ("f", "música"), "futbol": ("m", "fútbol"),
    "cine": ("m", "cine"), "pizza": ("f", "pizza"), "playa": ("f", "playa"), "libro": ("m", "libro"), "mesa": ("f", "mesa"),
    "chocolate": ("m", "chocolate"), "cerveza": ("f", "cerveza"), "jugo": ("m", "jugo"), "zumo": ("m", "zumo"), "leche": ("f", "leche"),
    "pollo": ("m", "pollo"), "pescado": ("m", "pescado"), "arroz": ("m", "arroz"), "pan": ("m", "pan"), "queso": ("m", "queso"), "sopa": ("f", "sopa"),
    "ensalada": ("f", "ensalada"), "carne": ("f", "carne"), "paella": ("f", "paella"), "tortilla": ("f", "tortilla"), "pasta": ("f", "pasta"), "tostada": ("f", "tostada"),
    "empanada": ("f", "empanada"), "pastel": ("m", "pastel"), "bocadillo": ("m", "bocadillo"), "manzana": ("f", "manzana"), "mesa": ("f", "mesa"),
    "sandwich": ("m", "sándwich"), "pelicula": ("f", "película"), "comida": ("f", "comida"), "fruta": ("f", "fruta"), "helado": ("m", "helado"),
}
GLOSSARY = {
    "hola": "hello / hi", "gracias": "thank you", "despacio": "slowly", "gusto": "pleasure (mucho gusto = nice to meet you)",
    "llamas": "you call yourself (¿cómo te llamas? = what's your name?)", "estas": "you are — for how you feel (estar)",
    "eres": "you are — for who/what/where from (ser)", "donde": "where", "quieres": "you want", "tomar": "to have (a drink) / to take",
    "cafe": "coffee", "agua": "water", "musica": "music", "luego": "later (hasta luego = see you later)", "ejemplo": "example",
    "hoy": "today", "tengo": "I have (me tengo que ir = I have to go)",
}


def _article_error(f: str) -> tuple[str, str] | None:
    for art, noun in re.findall(r"\b(el|la|un|una)\s+([a-zñ]+)", f):
        info = NOUNS.get(noun)
        if not info:
            continue
        gender, written = info
        want_def, want_ind = ("el", "un") if (gender == "m" or noun == "agua") else ("la", "una")
        want = want_def if art in ("el", "la") else want_ind
        if art != want:
            return want, written
    return None


def _repair_article(message: str) -> str | None:
    """Keep the original request. Never echo an arbitrary suffix as a correction."""
    match = re.fullmatch(
        r"([¿¡]?(?:(?:yo )?(?:quiero|quisiera|necesito|me da|me pone|(?:no )?me (?:gusta|encanta)) )?)"
        r"(el|la|un|una) ([a-záéíóúüñ]+)((?:,? por favor)?[.?!]?)", message.strip(), re.I,
    )
    if not match:
        return None
    lead, article, noun, tail = match.groups()
    repair = _article_error(_fold(article + " " + noun))
    if not repair:
        return None
    correct, spelling = repair
    if article[0].isupper():
        correct = correct.capitalize()
    return f"{lead}{correct} {spelling}{tail}"


def _natural(topic: str, name: str | None) -> str:
    return MODELS[topic].replace("Ana", name or "Ana")


def _result(reply: str, verdict: str, *, correction=None, explanation=None, suggestion=None, focus=None, findings=None) -> ChatResult:
    return ChatResult(
        reply=reply, correction=correction, explanation=explanation, suggestion=suggestion, mode=ChatMode.CHAT,
        focus=focus, target_language=TARGET,
        analysis={"verdict": verdict, "findings": findings or [], "course": "es", "engine": "es_local_rules"},
    )


def _next(topic: str) -> str:
    i = TOPICS.index(topic) if topic in TOPICS else -1
    return TOPICS[min(i + 1, len(TOPICS) - 1)]


def _check(topic: str, f: str) -> tuple[str, str] | None:
    """(error id, English explanation) for an error this engine can name with confidence."""
    if topic == "name":
        if _has(r"\bme llamo es\b", f):
            return "es_llamo_es", "“Me llamo” already means “my name is” — no extra “es”."
        if _has(r"\bmi llamo\b", f):
            return "es_mi_me", "It’s “me” (myself), not “mi” (my): me llamo…"
        if _has(r"(^|\s)(yo )?llamo\s+\w", f) and not _has(r"\bme llamo\b", f):
            return "es_missing_me", "“Llamarse” needs “me”: me llamo… (literally “I call myself”)."
        if _has(r"\bque es tu nombre\b", f):
            return "es_que_cual", "Spanish doesn’t say “qué es tu nombre”. Ask “¿Cómo te llamas?”."
    if topic == "wellbeing":
        if _has(r"\b(yo )?soy (bien|mal|cansad[oa]|feliz|regular)\b", f):
            return "es_ser_estar_feeling", "For how you feel right now, use “estar”: estoy bien."
        if _has(r"\b(estoy )?(bueno|buena)\b", f) and not _has(r"\bbien\b", f):
            return "es_bien_bueno", "“Bien” = well/fine. “Bueno” = good (a good book). Say: bien."
        if _has(r"\bcomo eres\b", f):
            return "es_ser_estar_question", "“¿Cómo eres?” asks what someone is like. For today: ¿cómo estás?"
    if topic == "origin":
        if _has(r"\bestoy de\b", f):
            return "es_ser_estar_origin", "Where you’re from uses “ser”: soy de…"
        if _has(r"\b(soy|estoy) en\b", f):
            return "es_en_vs_de", "“En” is where you are now; “de” is where you’re from: soy de…"
        if _has(r"\bdonde (eres|es) de\b", f):
            return "es_preposition_order", "Spanish puts “de” first: ¿De dónde eres?"
    if topic in ("likes", "wants"):
        if _has(r"\b(yo )?gusto\b", f) and not _has(r"\bme gusto\b", f):
            return "es_gustar_structure", "Spanish says “it pleases me”: me gusta…"
        if _has(r"\bme gusto\b", f):
            return "es_gustar_form", "“Me gusto” means “I like myself”. For things: me gusta…"
        if _has(r"\bme no gusta\b", f):
            return "es_negation_position", "“No” goes first: no me gusta…"
        if _has(r"\b(yo )?quiere\b", f) and not _has(r"\bquiero\b", f):
            return "es_conjugation_yo", "About yourself the verb ends in -o: quiero…"
        err = _article_error(f)
        if err:
            return "es_gender_article", f"Use “{err[0]} {err[1]}” for this noun."
    return None


def _recognised(topic: str, f: str) -> bool:
    return {
        "name": _has(r"\b(me llamo|mi nombre es|soy)\s+\w", f) and not _has(r"\bsoy de\b", f),
        "wellbeing": _has(r"\b(bien|mal|regular|cansad[oa]|genial|fenomenal|mas o menos|feliz|content[oa]|asi asi|triste|nervios[oa]|enferm[oa]|preocupad[oa]|agotad[oa])\b", f),
        "origin": _has(r"\b(soy|vengo) de\s+\w|^de\s+\w", f) or _has(r"\bsoy (estadounidense|american[oa]|chilen[oa]|mexican[oa]|canadiense|ingles[a]?|espanol[a]?|argentin[oa]|colombian[oa])\b", f),
        "likes": _has(r"\b(me|no me) (gusta|gustan|encanta|encantan)\b", f),
        "wants": _has(r"\b(quiero|quisiera|me da|me pone|necesito)\b|\b(un|una|dos|tres)\s+\w+.*\bpor favor\b|\bpor favor\b", f),
        "goodbye": _has(r"\b(adios|hasta luego|hasta mañana|chao|chau|nos vemos|hasta pronto)\b", f),
    }.get(topic, False)


def _name_in(text: str) -> str | None:
    m = re.search(r"\b(?:me llamo|mi nombre es|soy)\s+([A-ZÁÉÍÓÚÑ][\wáéíóúñ]+)", str(text or ""))
    return m.group(1) if m else None


def _learner_question(f: str) -> str | None:
    if _has(r"\bque significa\s+(\w+)", f):
        word = re.search(r"\bque significa\s+(\w+)", f).group(1)
        meaning = GLOSSARY.get(word)
        return (f"«{word}» significa…", f"“{word}” means: {meaning}." if meaning else f"I don’t have “{word}” in this level’s word list yet, so I won’t guess.")
    if _has(r"\b(mas despacio|no entiendo|puede repetir|puedes repetir|otra vez)\b", f):
        return ("¡Claro! Más despacio:", "Good repair phrase! Here it is again, slowly.")
    if _has(r"\bcomo te llamas\b", f):
        return ("Me llamo Lingua.", None)
    if _has(r"\b(y tu|como estas|que tal)\b", f):
        return ("¡Muy bien, gracias!", None)
    if _has(r"\bde donde eres\b", f):
        return ("Soy de muchos lugares: ¡vivo en LinguaChat!", None)
    return None


REACT = {
    "name": "¡Mucho gusto{n}!", "wellbeing": "¡Qué bien!", "origin": "¡Qué interesante!", "likes": "¡Gracias por contarme!",
    "wants": "¡Perfecto! Aquí tiene.", "goodbye": "¡Adiós! Fue un gusto practicar contigo.",
}


def _reaction(topic: str, f: str, name: str | None) -> str:
    """Respond to the meaning of this turn without inferring a lasting trait."""
    if topic == "wellbeing":
        if _has(r"\b(no|regular|mas o menos|asi asi|cansad[oa]|nervios[oa]|agotad[oa])\b", f):
            return "Gracias por contarme. Vamos a tu ritmo."
        if _has(r"\b(mal|triste|enferm[oa]|preocupad[oa])\b", f):
            return "Lo siento. Podemos ir despacio."
    if topic == "likes":
        if _has(r"\bno me (gusta|gustan|encanta|encantan)\b", f):
            return "Entiendo. ¡Cada persona tiene sus gustos!"
        if _has(r"\bme (gustan|encantan)\b", f):
            return "¡Qué interesante!"
    return REACT[topic].replace("{n}", f", {name}" if name else "")


def _preserve_intent(message, result):
    """A topic model is not a repair of a learner's free utterance."""
    if not result.correction:
        return result
    code = result.analysis["findings"][0]["type"]
    if code == "es_gender_article":
        return result  # Already a bounded minimal edit.
    # Match only the whole intended construction. In particular, llamo a,
    # estoy de viaje, me gustó, and third-person quiere can all be valid.
    rules = {
        "es_llamo_es": (r"me llamo es ([^\W\d_]+)", r"Me llamo \1"),
        "es_missing_me": (r"(?i:(?:yo )?llamo) ([A-ZÁÉÍÓÚÑ][a-záéíóúñ]+)", r"Me llamo \1"),
        "es_mi_me": (r"mi llamo ([^\W\d_]+)", r"Me llamo \1"),
        "es_ser_estar_feeling": (r"(?:yo )?soy (bien|mal)", r"Estoy \1"),
        "es_ser_estar_origin": (r"(?i:(?:yo )?estoy de) ([A-ZÁÉÍÓÚÑ][a-záéíóúñ]+)", r"Soy de \1"),
        "es_conjugation_yo": (r"yo quiere ((?:un|una|el|la) [^\W\d_]+|[^\W\d_]+)", r"Yo quiero \1"),
        "es_gustar_structure": (r"(?:yo )?gusto ((?:el|la) [^\W\d_]+)", r"Me gusta \1"),
        "es_negation_position": (r"me no gusta ((?:el|la) [^\W\d_]+)", r"No me gusta \1"),
    }
    if code in rules:
        pattern, replacement = rules[code]
        text = message.strip()
        flags = 0 if code in {"es_ser_estar_origin", "es_missing_me"} else re.I
        match = re.fullmatch(pattern, text.removesuffix("."), flags)
        if match and not _article_error(_fold(text)):
            fixed = match.expand(replacement) + ("." if text.endswith(".") else "")
            result.correction = result.suggestion = fixed
            return result
    # Ambiguous meaning or more than one change needed. Ask, don't grade.
    return _result("¿Qué quieres expresar? ¿Puedes decirlo de otra manera?", "insufficient",
                   focus=result.focus, findings=[{"type": "clarification"}])


def contextual_response(message, topic, *, level, history, assistance, explanation_depth):
    from ai.chat_evaluation import _evaluation, safe_assistance
    from ai.story_context import story_turn
    from ai.advanced_feedback import usage_note

    result = story_turn(message, history, level, spanish=True)
    if result:
        result.target_language = TARGET
        result.analysis["course"] = "es"
    elif note := usage_note(message, spanish=True):
        result = _result(note, "insufficient")
    elif match := re.fullmatch(r"(?i)(?:yo )?(hice|hago|hicimos|hacemos) (?:un|otro) error\.?", message.strip()):
        verb = match[1]
        fixed = {"hice": "cometí", "hago": "cometo", "hicimos": "cometimos", "hacemos": "cometemos"}[verb.lower()]
        if verb.isupper():
            fixed = fixed.upper()
        elif verb.istitle():
            fixed = fixed.capitalize()
        correction = message.strip().replace(verb, fixed, 1)
        why = "The usual expression is cometer un error."
        if explanation_depth == "detailed":
            why += " Keep the tense and person: hice becomes cometí, and hacemos becomes cometemos."
        result = _result("Prueba esta combinación.", "error", correction=correction,
                         explanation=why, findings=[{"type": "es_collocation"}])
        result.learning_action = LearningAction(type="rewrite", prompt="Use cometer un error with another subject.")
    elif checked := agreement(message):
        rule, correction = checked
        if correction:
            explanation = rule.hint
            if explanation_depth == "detailed":
                explanation += " " + rule.detail
            result = _result("Revisa la forma verbal.", "error", correction=correction,
                             explanation=explanation, findings=[{"type": "es_verb_agreement"}])
            result.learning_action = LearningAction(type="rewrite", prompt=rule.practice)
        else:
            result = _result("El verbo concuerda con el sujeto. ¿Puedes cambiar el sujeto y adaptar el verbo?",
                             "no_issue_detected", findings=[{"type": "es_agreement_checked"}])
    else:
        result = _preserve_intent(message, respond(message, topic, explanation_depth=explanation_depth))
        if result.analysis["verdict"] == "no_issue_detected" and topic in {"likes", "wants"}:
            phrase = _fold(message)
            article = re.fullmatch(r"(?:quiero|me gusta) (?:un|una|el|la) (\w+)", phrase)
            if article and article[1] in NOUNS and not _article_error(phrase):
                result.analysis["findings"].insert(0, {"type": "es_article_checked"})
    copied = any(item.get("correction") and _fold(item["correction"]) == _fold(message)
                 for item in history[-3:])
    if copied:
        result.evaluation = _evaluation(None, "none", [], "copied")
    elif safe_assistance(assistance) != "none":
        result.evaluation = _evaluation(None, "none", [], "assisted")
    if result.correction and any(item.get("correction") == result.correction
                                 and item.get("user") == message.strip() for item in history[-3:]):
        result.learning_action = LearningAction(
            type="rewrite", prompt="Compare the two sentences. Find the difference, then rewrite yours from memory.")
    return result


def respond(message: str, topic: str | None = None, *, explanation_depth: str | None = None) -> ChatResult:
    topic = topic if topic in TOPICS else "name"
    f = _fold(message)
    name = _name_in(message)

    if re.search(ENGLISH, f) and len(re.findall(SPANISH_HINT, f)) <= 1:
        return _result(f"¡En español, por favor! {QUESTIONS[topic]}", "not_target_language",
                       explanation="That’s English. Try answering in Spanish — the example below is one natural way.",
                       suggestion=_natural(topic, name), focus=topic, findings=[{"type": "not_target_language"}])

    question = _learner_question(f)
    error = _check(topic, f)
    if error:
        code, why = error
        if code == "es_gender_article":
            correction = _repair_article(message)
            if not correction:
                # A known article error is not an interpretation of the whole sentence.
                return _result(f"¡Casi! {QUESTIONS[topic]}", "error", explanation=why,
                               focus=topic, findings=[{"type": code}])
            article, noun = _article_error(f)
            if explanation_depth == "detailed":
                if noun == "agua":
                    why += (" Agua is feminine. Before its stressed first a, un is more common than una."
                            if article == "un" else
                            " Agua is feminine, but its stressed first a takes el directly before the noun.")
                else:
                    gender = "feminine" if article in {"la", "una"} else "masculine"
                    why += f" {noun.capitalize()} is {gender}, so the article must agree with it."
        else:
            correction = _natural(topic, name)
        result = _result(f"¡Casi! {QUESTIONS[topic]}", "error", correction=correction, explanation=why,
                         suggestion=correction, focus=topic, findings=[{"type": code}])
        if code == "es_gender_article":
            prompt = ("Say what else you like in Spanish. Use a different noun and its article."
                      if topic == "likes" else "Order something else in Spanish. Include its article.")
            result.learning_action = LearningAction(type="rewrite", prompt=prompt)
        return result

    if _recognised(topic, f):
        nxt = _next(topic)
        react = _reaction(topic, f, name)
        # a learner who answers AND asks back ("Bien, ¿y tú?") gets an answer too
        if question and question[1] is None:
            react = f"{react} {question[0]}"
        reply = react if topic == "goodbye" else f"{react} {QUESTIONS[nxt]}"
        return _result(reply, "no_issue_detected", focus=None if topic == "goodbye" else nxt,
                       findings=[{"type": "recognised", "topic": topic}])

    if question:
        spanish, english = question
        return _result(f"{spanish} {QUESTIONS[topic]}", "no_issue_detected", explanation=english, focus=topic,
                       findings=[{"type": "learner_question"}])

    # Not understood: say so, never invent a correction, offer a guided turn.
    return _result(
        f"Perdón, no entendí bien. {QUESTIONS[topic]}", "insufficient",
        explanation="I’m a practice partner for beginner Spanish, and I couldn’t follow that reliably — so I won’t correct it. "
                    "Let’s try a guided question: answer the one above, for example like this.",
        suggestion=_natural(topic, name), focus=topic, findings=[{"type": "not_evaluable"}])


def opening() -> ChatResult:
    return _result(QUESTIONS["name"], "no_issue_detected", focus="name")
