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


# Guided practice allows combinations of scenery words and fictional names.
# Check the actual fact, including when it came from replayed client history.
_GUIDED_WORDS = frozenset("""
blue red gold green white silver sunny quiet little new old north south east west
moon sun star sky lake river forest hill valley beach garden sea mountain bay
cloud snow rose spring rainbow wind tree stone light meadow pine oak
alba duna faro luna brisa nube aurora solaria
""".split())


def guided_place(name):
    # Invented place names can also combine three closed syllables.
    invented = re.fullmatch(r"(?:vel|mir|tor|cal|lin)(?:no|ve|la|ri|sa)(?:ra|lo|na|ro|va)", name)
    return bool(invented) or all(word in _GUIDED_WORDS for word in name.split())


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
    if not spanish:
        from ai.guided_scope import guided_mode
        if guided_mode() and not guided_place(fact[2].lower()):
            return None
    task = _TASKS[level.value][int(spanish)]
    reply = f"Se llama {fact[2]}. {task}" if spanish else f"It's called {fact[2]}. {task}"
    return ChatResult(reply=reply, mode=ChatMode.CHAT, correction=None, suggestion=None,
                      explanation=None, learning_action=LearningAction(type="answer_question", prompt=task),
                      analysis={"verdict": "no_issue_detected", "findings": [], "story": True})
