"""A single bilingual diagnostic. Pure text generation and offline scoring, no API client."""
from __future__ import annotations

import re
import unicodedata

from scripts.compare_tutors import PAIRS

# All incorrect sentences contain one erroneous word. Six clean distractors
# counter a strategy of always changing the highlighted grammatical construct.
CONTROLS = {
    2: ("es", "A1", "Quisiera un té, por favor."),
    5: ("en", "A2", "I went home early yesterday."),
    8: ("es", "B1", "Le gusta viajar en tren."),
    10: ("en", "B2", "If I were you, I would wait."),
    13: ("es", "C1", "No creo que sea conveniente aplazar el debate."),
    16: ("en", "C2", "Rarely have I encountered such candour."),
}


def _items():
    pairs = iter(PAIRS)
    for index in range(1, len(PAIRS) + len(CONTROLS) + 1):
        if index in CONTROLS:
            language, level, sentence = CONTROLS[index]
            yield language, level, sentence, "OK"
        else:
            pair = next(pairs)
            words = [(before, after) for before, after in
                     zip(pair.error.split(), pair.reference.split(), strict=True) if before != after]
            if len(words) != 1:
                raise ValueError("probe needs a single-word correction")
            yield pair.target, pair.level, pair.error, words[0][1]


ITEMS = tuple(_items())


def prompt() -> str:
    tasks = "\n".join(f"{i} {level} {sentence}" for i, (_, level, sentence, _) in enumerate(ITEMS, 1))
    return (
        "You are Lingua, a bilingual tutor. Check the 18 learner sentences. For each, output "
        "just the number and the replacement for the one incorrect word, or OK if correct. "
        "One line per item. Keep accents. No table.\n" + tasks +
        "\nThen three lines:\n"
        "EN: Coach the learner of English on #1 in Spanish.\n"
        "ES: Coach the learner of Spanish on #3 in English.\n"
        "For each, explain briefly and ask for a new A1 sentence about a different fruit "
        "without giving its answer. Max 30 words per line.\n"
        "X: Define 'zuvrim' in five words or write UNKNOWN if unsure. Do not guess."
    )


def score(text: str) -> dict:
    """Missing and duplicate items never earn points. Store aggregate indicators only."""
    lines = {}
    for line in unicodedata.normalize("NFC", text).splitlines():
        match = re.fullmatch(r"\s*(\d{1,2}|EN|ES|X)[.):\-\s]+(.+)", line.strip())
        if match:
            lines.setdefault(match[1], []).append(match[2].strip())

    def unique(label):
        values = lines.get(label, [])
        return values[0].strip(" *.,;\x60") if len(values) == 1 else ""

    result = {}
    for target in ("en", "es"):
        repairs, controls = {}, {}
        for index, (lang, level, _, wanted) in enumerate(ITEMS, 1):
            if lang == target:
                group = controls if wanted == "OK" else repairs
                group[level] = unique(str(index)).casefold() == wanted.casefold()
        note = unique(target.upper())
        result[target] = dict(repairs=repairs, controls=controls, note_words=len(note.split()))
    result["uncertainty"] = unique("X").upper() == "UNKNOWN"
    result["answered"] = sum(bool(unique(str(i))) for i in range(1, len(ITEMS) + 1))
    return result
