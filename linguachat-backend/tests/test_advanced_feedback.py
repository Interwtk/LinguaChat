import pytest

from ai.es_tutor import contextual_response
from ai.local_engine import generate_local_response
from ai.schemas import LanguageLevel


def english(text, history=(), depth="very_simple"):
    return generate_local_response(text, LanguageLevel.C1, list(history), {
        "native_language": {"base": "es"}, "tutor_preferences": {"explanation_depth": depth}})


def spanish(text):
    return contextual_response(text, None, level=LanguageLevel.B2, history=[],
                               assistance="none", explanation_depth="detailed")


@pytest.mark.parametrize("sentence,wrong,right", [
    ("They could went home.", "went", "go"),
    ("Our financial risks seems limited.", "seems", "seem"),
    ("Never did we realised the stakes.", "realised", "realise"),
    ("She did a mistake.", "did", "made"),
])
def test_advanced_explanation_and_retry(sentence, wrong, right):
    first = english(sentence)
    assert first.correction == sentence.replace(wrong, right)
    assert not first.evaluation["incidents"]
    assert not english(first.correction).correction
    assert len(english(sentence, depth="detailed").explanation) > len(first.explanation)
    assert english(sentence, [{"correction": first.correction, "user": sentence}]).explanation != first.explanation


@pytest.mark.parametrize("text", [
    "I would have chosen another option.", "Never did they realise the risk.",
    "Never did they realize the risk.", "They took a decision.", "I can saw wood.", "The cost remains high.",
    'She wrote "we could went home".',
])
def test_valid_or_quoted_variants(text):
    assert not english(text).correction


@pytest.mark.parametrize("send,text,fragment", [
    (english, "I saw my friend with binoculars.", "Who"),
    (english, "Could you open the door?", "soften"),
    (spanish, "Vi a mi amiga con los prismáticos.", "Quién"),
    (spanish, "¿Vos podés ayudarme?", "respeto"),
])
def test_usage_without_grading(send, text, fragment):
    result = send(text)
    assert not result.correction and fragment in result.reply
    assert result.analysis["verdict"] == "insufficient"


def test_spanish_collocation():
    assert spanish("Hicimos otro error.").correction == "Cometimos otro error."
    assert not spanish("Hicimos una pregunta.").correction


@pytest.mark.parametrize("send,text,expected", [
    (english, "Our results from the survey shows progress.", "Our results from the survey show progress."),
    (english, "Only later did they noticed the change.", "Only later did they notice the change."),
    (spanish, "Las ventajas de la reforma parece claras.", "Las ventajas de la reforma parecen claras."),
    (spanish, "Pocos era los recursos para invertir.", "Pocos eran los recursos para invertir."),
])
def test_nonadjacent_agreement_and_inversion(send, text, expected):
    assert send(text).correction == expected
    assert not send(expected).correction


@pytest.mark.parametrize("send,text", [
    (english, "The quality of the results indicates progress."),
    (english, "Only then did the team understand the change."),
    (spanish, "El coste de los equipos parece razonable."),
    (spanish, "Escasa era la ayuda para estudiar."),
])
def test_do_not_follow_nearest_noun(send, text):
    assert not send(text).correction
