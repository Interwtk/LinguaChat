"""Sentence-local feedback. No learner state, proficiency or course activation."""
import re
from typing import NamedTuple

# Each rule changes only its captured word, never a whole clause.
_PATTERNS = (
    (r"(?:if [\w '-]+, )?(?:i|we|they|you|he|she|(?:more|many|the|some) [a-z]+s) (?:would|could|should|might|will|can) (?:not )?(?P<word>chose|went|took|wrote|bought|made) [\w '-]+",
     "modal", {"chose":"choose", "went":"go", "took":"take", "wrote":"write", "bought":"buy", "made":"make"}),
    (r"(?:(?:although|while|even though) [\w '-]+, )?(?:its|their|our|the|these|those) (?:long-term |short-term |financial |social |legal )?(?:implications|consequences|costs|results|risks|effects|benefits|details|outcomes) (?P<word>remains|seems|appears) (?:unclear|uncertain|unknown|significant|limited|high|low|unresolved|ambiguous)",
     "plural", {"remains":"remain", "seems":"seem", "appears":"appear"}),
    (r"(?:the|our|their|these) (?:findings|results|implications|conclusions|effects|outcomes) "
     r"(?:of|from) (?:the|a|an|our) (?:report|survey|study|enquiry|inquiry|analysis|review|trial) "
     r"(?P<word>suggests|indicates|shows|reveals|confirms) [a-z '-]+",
     "head", {"suggests": "suggest", "indicates": "indicate", "shows": "show",
              "reveals": "reveal", "confirms": "confirm"}),
    (r"(?:little|never|rarely|seldom|only then|only later|only recently|not until dawn) did (?:i|we|they|you|he|she|the [a-z]+) (?P<word>suspected|realised|realized|expected|imagined|knew|thought|believed|understood|noticed|recognised|recognized) [\w '-]+",
     "inversion", {"suspected":"suspect", "realised":"realise", "realized":"realize", "expected":"expect", "imagined":"imagine", "knew":"know", "thought":"think", "believed":"believe", "understood":"understand", "noticed":"notice", "recognised":"recognise", "recognized":"recognize"}),
    (r"(?:i|we|they|you|he|she) (?P<word>did|do|does) (?:a|an|another|the) (?:mistake|error|decision)",
     "collocation", {"did":"made", "do":"make", "does":"makes"}),
)

EXPLANATIONS = {
    "modal": (("Use the base form after a modal.", "The modal carries the tense. Compare would go and went."),
              ("Usa el verbo en forma base después del modal.", "El modal marca el tiempo. Compara would go con went.")),
    "plural": (("The subject is plural.", "Remove the introductory clause and match the verb to the plural noun."),
               ("El sujeto es plural.", "Aísla la oración principal y haz concordar el verbo con el sustantivo plural.")),
    "head": (("Match the verb to the plural head noun.", "Temporarily remove the phrase beginning with of or from."),
             ("El núcleo del sujeto está en plural.", "Quita por un momento el complemento introducido por of o from.")),
    "inversion": (("After did, use the base form.", "In this formal inversion did already marks the past."),
                  ("Después de did, usa la forma base.", "En esta inversión formal, did ya marca el pasado.")),
    "collocation": (("This noun goes with make.", "Use make for decisions and mistakes, and do for tasks."),
                    ("Este sustantivo se combina con make.", "Usa make con decisiones y errores, y do con tareas.")),
}


def english_repair(message):
    text = message.strip()
    for pattern, key, changes in _PATTERNS:
        match = re.fullmatch(pattern, text.removesuffix("."), re.I)
        if match:
            wrong = match["word"]
            right = changes.get(wrong.lower())
            if not right:
                return None
            if wrong.isupper():
                right = right.upper()
            start, end = match.span("word")
            return {"verdict": "error", "source": "local_rules", "confidence": "high",
                    "corrected": text[:start] + right + text[end:],
                    "findings": [{"rule": "other", "original": wrong, "replacement": right,
                                  "confidence": "high", "facts": {"structure": key}}]}


class UsageFeedback(NamedTuple):
    kind: str
    text: str


def usage_note(message, spanish=False):
    note = usage_feedback(message, spanish)
    return note.text if note else None


def usage_feedback(message, spanish=False) -> UsageFeedback | None:
    """Questions about meaning and register are not graded exercises."""
    text = message.strip().lower().removesuffix(".")
    if spanish:
        if re.fullmatch(r"(?:quiero |quisiera |me pone |me da )?una agua(?:,? por favor)?", text):
            return UsageFeedback("variant", "Una agua es admisible. Un agua es la forma más habitual. Agua sigue siendo femenina, como en agua fría.")
        if re.fullmatch(r"¿?(?:ordenador o computadora|computadora u ordenador)\?", text):
            return UsageFeedback("variant", "Ambas formas son válidas. Ordenador es habitual en España y computadora en muchos países de América.")
        if re.fullmatch(r"(?:actualmente|en realidad) significa actually\??", text.strip("¿")):
            return UsageFeedback("meaning", "Actualmente indica tiempo presente. Para aclarar o rectificar una idea, suele encajar en realidad.")
        if re.fullmatch(r"¿?qué significa (?:estar en las nubes|estar en la luna)\??", text):
            return UsageFeedback("ambiguity", "En sentido figurado, ambas expresiones pueden indicar distracción. ¿En qué contexto la escuchaste?")
        if re.fullmatch(r"(?:sin embargo|por eso),? (?:llegué|llegamos) tarde", text):
            return UsageFeedback("ambiguity", "¿Quieres señalar una consecuencia o un contraste? Por eso indica una consecuencia y sin embargo introduce un contraste.")
        if re.fullmatch(r"(?:vi|vimos) a (?:la mujer|la niña|mi amiga|mi amigo) con (?:los prismáticos|el telescopio)", text):
            return UsageFeedback("ambiguity", "¿Quién usaba el instrumento, tú o la otra persona?")
        if re.fullmatch(r"(?:tú puedes|usted puede|vos podés) (?:ayudarme|venir|llamarme)\??", text.strip("¿")):
            return UsageFeedback("register", "Tú y vos suelen expresar cercanía. Usted puede indicar respeto o distancia según la región.")
    else:
        if text in {"colour or color?", "color or colour?", "centre or center?", "center or centre?"}:
            return UsageFeedback("variant", "Both spellings are valid. Colour and centre are usual in British English, color and center in American English.")
        if re.fullmatch(r"what does (?:put off|put it off) mean\??", text):
            return UsageFeedback("ambiguity", "It can mean postpone, as in put off a meeting, or discourage, as in the noise put me off. Which fits your example?")
        if re.fullmatch(r"(?:i|we) (?:will|can|could) put off (?:it|them)", text):
            return UsageFeedback("usage", "For postponing something, put the pronoun in the middle, as in put it off or put them off.")
        if re.fullmatch(r"i have [1-9][0-9]? years", text):
            return UsageFeedback("ambiguity", "Are you talking about age or time available? For age, use I am … years old.")
        if re.fullmatch(r"(?:however|therefore),? (?:we were|i was) late", text):
            return UsageFeedback("ambiguity", "Are you showing contrast or a consequence? However signals contrast and therefore signals a consequence.")
        if re.fullmatch(r"(?:i|we) saw (?:the man|the woman|my friend) with (?:the telescope|binoculars)", text):
            return UsageFeedback("ambiguity", "Who was using the instrument, you or the other person?")
        if re.fullmatch(r"(?:can|could|would) you (?:help me|call me|open the door)\??", text):
            return UsageFeedback("register", "Can you is direct. Could you and would you often soften a request.")
