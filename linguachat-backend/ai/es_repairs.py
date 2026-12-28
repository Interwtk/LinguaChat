"""Narrow agreement checks for written Spanish. No course or mastery changes."""
from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Agreement:
    pattern: str
    expected: str
    hint: str
    detail: str
    practice: str


RULES = (
    Agreement(r"(?:las|los|estos|estas) (?:resultados|efectos|consecuencias|ventajas|riesgos|costes|costos) "
              r"(?:del|de la|de este|de esta) [a-záéíóúñ]+ (?P<verb>parece|parecen) [a-záéíóúñ]+s",
              "parecen", "Use parecen with the plural head noun.",
              "The singular noun after de describes the subject but does not control the verb.",
              "Omit the phrase beginning with de and try the sentence again."),
    Agreement(r"(?:escasas|pocas|muchas|numerosas|escasos|pocos|muchos|numerosos) (?P<verb>era|eran) "
              r"(?:las|los) (?:posibilidades|razones|oportunidades|ocasiones|recursos|indicios|motivos) "
              r"(?:de|para) [a-záéíóúñ ]+",
              "eran", "The plural subject following the verb calls for eran.",
              "The adjective comes first for emphasis, but the subject still controls agreement.",
              "Put the subject first and keep the original meaning."),
    Agreement(r"(?:ayer |anoche |el lunes )?yo (?P<verb>fue|fui) (?:a la|al) \w+(?: y .+)?",
              "fui", "Use fui with yo in the past.",
              "Fue goes with él, ella or usted. Here ir describes your own trip.",
              "Describe another trip starting with Ayer yo…"),
    Agreement(r"(?:ella|él|usted) (?P<verb>tomamos|toma) (?:el|la|un|una) \w+(?: porque .+)?",
              "toma", "Use toma for a single third-person subject.",
              "Tomamos includes the speaker and means we take.",
              "Describe what another person takes to work."),
    Agreement(r"si [^,]+, (?:más|menos|muchos|muchas|los|las) (?:viajer[oa]s|personas|clientes|pasajer[oa]s|estudiantes) (?P<verb>elegiría|elegirían) (?:el|la|un|una) \w+",
              "elegirían", "The plural subject needs elegirían.",
              "Keep the conditional ending -ía and add -n for the plural.",
              "Write a new conditional with a different plural subject."),
    Agreement(r"(?:aunque [^,]+, )?(?:sus|las|los|estas|estos) \w+s(?: a (?:corto|medio|largo) plazo)? (?P<verb>sigue|siguen) sin (?:estar|ser) \w+s",
              "siguen", "The plural subject needs siguen.",
              "A phrase indicating time does not change the number of the subject.",
              "Move the time phrase or omit it and rewrite the sentence."),
    Agreement(r"lejos (?P<verb>estaba|estaban) (?:los|las|estos|estas) \w+s de (?:sospechar|imaginar|saber|pensar) .+",
              "estaban", "Use estaban with the plural subject after the verb.",
              "Fronting lejos changes the word order without changing agreement.",
              "Rewrite the sentence with its subject first."),
)

# Only accept familiar alternatives for the particular structure being practised.
ALTERNATIVES = (
    r"(?:ayer |anoche |el lunes )?yo (?:escribí|leí|recibí|mandé) (?:una|un|el|la) [^ ,]+",
    r"(?:ella|él|usted) (?:trabaja|vive|estudia) (?:cerca|lejos) (?:del|de la) \w+",
    r"si (?:hubiera|hubiese) [^,]+, (?:los|las) \w+s (?:visitarían|conocerían|explorarían) (?:el|la) \w+",
)


def agreement(text: str):
    sentence = text.strip().removesuffix(".")
    if not re.fullmatch(r"[^\W\d_]+(?:,? [^\W\d_]+)*", sentence):
        return None
    for rule in RULES:
        match = re.fullmatch(rule.pattern, sentence, re.I)
        if match:
            if match["verb"].lower() == rule.expected:
                return rule, None
            start, end = match.span("verb")
            replacement = rule.expected.upper() if match["verb"].isupper() else rule.expected
            return rule, text.strip()[:start] + replacement + text.strip()[end:]
    if any(re.fullmatch(pattern, sentence, re.I) for pattern in ALTERNATIVES):
        return None, None
    return None
