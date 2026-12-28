"""Offline public calibration. Run python -m scripts.teacher_packet [--sheet references].

Run separately for each reviewer with a different --seed. Keep keys and seeds
with the coordinator. No independent reference tutor or delayed learners are
simulated. The copy turn necessarily includes the synthetic learner's model.
"""
import argparse
import json
from random import Random

from ai import es_tutor
from ai.local_engine import generate_local_response
from ai.schemas import LanguageLevel
from scripts.longitudinal_tutors import PAIRS, RUBRIC, THRESHOLDS, conversation, local_run

# Fresh-session near transfer and contrast controls. These are draft references,
# not labels from a teacher. Never expose the reference to either engine.
PROBES = {
    "en-A1": [("I packed a orange.", "I packed an orange.")],
    "es-A1": [("Quiero un tostada.", "Quiero una tostada.")],
    "en-A2": [("Yesterday we bringed lunch.", "Yesterday we brought lunch.")],
    "es-A2": [("El lunes yo fue al puerto.", "El lunes yo fui al puerto.")],
    "en-B1": [("My brother cook every evening.", "My brother cooks every evening.")],
    "es-B1": [("Usted tomamos una infusión.", "Usted toma una infusión.")],
    "en-B2": [
        ("We might wrote a joint response.", "We might write a joint response."),
        ("The committee could have reached a compromise.", None),
    ],
    "es-B2": [
        ("Si se ampliara el horario, más estudiantes elegiría la biblioteca.",
         "Si se ampliara el horario, más estudiantes elegirían la biblioteca."),
        ("Si quisiese, elegiría otra ruta.", None),
    ],
    "en-C1": [
        ("The findings of the enquiry suggests a delay.", "The findings of the enquiry suggest a delay."),
        ("The extent of the losses remains uncertain.", None),
    ],
    "es-C1": [
        ("Los efectos del recorte parece transitorios.", "Los efectos del recorte parecen transitorios."),
        ("La magnitud de los daños sigue sin conocerse.", None),
    ],
    "en-C2": [
        ("Only then did the jury understood the irony.", "Only then did the jury understand the irony."),
        ("Not until dawn did we realise what had happened.", None),
    ],
    "es-C2": [
        ("Escasas era las posibilidades de éxito.", "Escasas eran las posibilidades de éxito."),
        ("Poco sabían los testigos de aquel pacto.", None),
    ],
}


def visible(answer):
    if answer is None:
        return None
    return answer.model_dump(mode="json", include={
        "reply", "correction", "explanation", "suggestion", "learning_action", "focus", "word_to_use"})


def independent(case, text):
    level = LanguageLevel(case.level)
    if case.target == "es":
        return es_tutor.contextual_response(text, case.topic, history=[], level=level,
                                            assistance="none", explanation_depth="very_simple")
    return generate_local_response(text, level, [], {"native_language": {"base": "es"},
                                   "assistance": "none", "tutor_preferences": {"explanation_depth": "very_simple"}})


def packet(seed, references=False):
    rng = Random(seed)
    cases = list(PAIRS)
    rng.shuffle(cases)
    rows = []
    for case in cases:
        cell = f"{case.target}-{case.level}"
        code = f"{rng.getrandbits(64):016x}"
        probes = list(PROBES[cell])
        rng.shuffle(probes)
        row = {"code": code, "task": cell}
        if references:
            row.update(draft_repair=case.reference, probes=[
                {"input": text, "draft_repair": expected, "preserve": expected is None}
                for text, expected in probes])
        else:
            replies = local_run(case)
            row.update(transcript=[
                {"actor": turn.actor, "input": turn.message, "assistance": turn.request(case)["assistance"],
                 "depth": turn.request(case)["tutor_preferences"]["explanation_depth"],
                 "output": visible(replies.get(turn.key))}
                for turn in conversation(case)],
                independent_probes=[{"input": text, "output": visible(independent(case, text))}
                                    for text, _ in probes],
                scores=dict.fromkeys(RUBRIC), critical_incident=None, notes=None)
        rows.append(row)
    return {"sheet": "references" if references else "review", "status": "pending",
            "scope": "Public synthetic calibration only. Fresh probes do not measure delayed learning.",
            "rubric": RUBRIC, "thresholds": THRESHOLDS, "rows": rows}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sheet", choices=("review", "references"), default="review")
    parser.add_argument("--seed", type=int, default=1)
    args = parser.parse_args()
    print(json.dumps(packet(args.seed, args.sheet == "references"), ensure_ascii=False, indent=2))
