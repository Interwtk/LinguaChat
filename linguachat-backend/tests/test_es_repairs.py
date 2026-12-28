import pytest

from ai.es_tutor import contextual_response
from ai.schemas import LanguageLevel


def reply(text, history=(), depth="short"):
    return contextual_response(text, None, level=LanguageLevel.B1, history=history,
                               assistance="none", explanation_depth=depth)


@pytest.mark.parametrize("sentence,bad,good", [
    ("Anoche yo fue al parque.", "fue", "fui"),
    ("Él tomamos un taxi.", "tomamos", "toma"),
    ("Si bajara la tarifa, menos pasajeros elegiría el avión.", "elegiría", "elegirían"),
    ("Las opciones a corto plazo sigue sin estar definidas.", "sigue", "siguen"),
    ("Lejos estaba las alumnas de imaginar el resultado.", "estaba", "estaban"),
])
def test_agreement_repair_preserves_context(sentence, bad, good):
    result = reply(sentence)
    assert result.correction == sentence.replace(bad, good)
    assert reply(result.correction).analysis["verdict"] == "no_issue_detected"
    assert len(reply(sentence, depth="detailed").explanation) > len(result.explanation)
    history = [{"user": sentence, "correction": result.correction}]
    assert reply(sentence, history).learning_action.prompt != result.learning_action.prompt


@pytest.mark.parametrize("text", [
    "Ella y yo tomamos un taxi.", "Ayer ella fue a la escuela.",
    "Si pudiera, más veces elegiría el tren.", "Lejos estaba la autora de sospechar eso.",
    "Me dijo que ella tomamos un taxi.", "¿Ella tomamos un taxi?",
])
def test_agreement_abstains_outside_known_structures(text):
    assert not reply(text).correction


@pytest.mark.parametrize("text", [
    "Yo recibí la noticia.", "Usted vive cerca de la plaza.",
    "Si hubiese dinero, las alumnas explorarían la costa.",
])
def test_other_agreeing_verbs_in_transfer_contexts(text):
    result = reply(text)
    assert result.analysis["verdict"] == "no_issue_detected"
    assert not result.correction and result.evaluation is None


def test_new_article_use_can_reduce_support_but_copy_is_marked():
    def practice(message):
        return contextual_response(message, "wants", level=LanguageLevel.A1,
                                   history=[{"correction": "Quiero una manzana."}],
                                   assistance="none", explanation_depth="normal")

    assert practice("quiero una manzana").evaluation["evidence"]["kind"] == "copied"
    for text in ("Quiero un jugo.", "Quiero un zumo."):
        result = practice(text)
        assert result.evaluation is None
        assert result.analysis["findings"][0]["type"] == "es_article_checked"
