"""Bounded fictional place practice. Never extract names from assistant text."""
import re

from ai.schemas import ChatMode, ChatResult, LearningAction

_TASKS = {
    "A1": ("What is there?", "¿Qué hay allí?"),
    "A2": ("What did you do there yesterday?", "¿Qué hiciste allí ayer?"),
    "B1": ("Why would you recommend a visit?", "¿Por qué recomendarías una visita?"),
    "B2": ("What would change if tourism doubled?", "¿Qué cambiaría si se duplicara el turismo?"),
    "C1": ("Weigh two competing proposals for this place.", "Compara dos propuestas opuestas para este lugar."),
    "C2": ("Describe it ironically, then neutrally.", "Descríbela con ironía y luego con tono neutro."),
}


def story_turn(message, history, level, *, spanish=False):
    noun = "ciudad|isla|aldea" if spanish else "city|island|village"
    statement = (rf"mi ({noun}) (?:imaginaria|ficticia) se llama " if spanish else
                 rf"my (?:imaginary|fictional) ({noun}) is called ")
    question = (rf"¿?cómo (?:llamé a|se llama) mi ({noun})\??" if spanish else
                rf"(?:what did i call my|what is the name of my) ({noun})\??")

    def declaration(text):
        return re.fullmatch(statement + r"([^\W\d_]{1,24}(?: [^\W\d_]{1,24}){0,2})\.?",
                            text.strip(), re.I)

    fact = declaration(message)
    if not fact:
        query = re.fullmatch(question, message.strip(), re.I)
        if not query:
            return None
        for item in reversed((history or [])[-8:]):
            candidate = declaration(item.get("user") or "")
            if candidate and candidate[1].casefold() == query[1].casefold():
                fact = candidate
                break
    if not fact:
        return None
    task = _TASKS[level.value][int(spanish)]
    reply = f"Se llama {fact[2]}. {task}" if spanish else f"It's called {fact[2]}. {task}"
    return ChatResult(reply=reply, mode=ChatMode.CHAT, correction=None, suggestion=None,
                      explanation=None, learning_action=LearningAction(type="answer_question", prompt=task),
                      analysis={"verdict": "no_issue_detected", "findings": [], "story": True})
