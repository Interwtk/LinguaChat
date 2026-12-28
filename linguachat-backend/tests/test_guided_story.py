"""English guided mode must never echo arbitrary story text."""
import pytest
from fastapi.testclient import TestClient

from app.services.memory import conversation_memory
from main import app

pytestmark = pytest.mark.guided_chat
client = TestClient(app)
query = "What did I call my city?"


@pytest.fixture(autouse=True)
def guided(monkeypatch):
    monkeypatch.setenv("LINGUACHAT_CHAT_MODE", "guided")
    conversation_memory.clear()
    yield
    conversation_memory.clear()


def chat(message, actor="A", level="A1", **extra):
    result = client.post("/chat", json=dict(message=message, level=level, target_language="en",
                         session_id="guided-synthetic-story-000-" + actor, **extra))
    assert result.status_code == 200
    return result.json()


@pytest.mark.parametrize("level,cue", [
    ("A1", "there"), ("A2", "yesterday"), ("B1", "recommend"), ("B2", "tourism"),
    ("C1", "proposals"), ("C2", "ironically"),
])
def test_guided_recall_is_scoped_and_level_specific(level, cue):
    chat("My imaginary city is called Blue River.", level=level)
    chat("My fictional island is called Moon.", level=level)
    assert "Blue River" not in chat(query, actor="B", level=level)["reply"]
    result = chat(query, level=level)
    assert "Blue River" in result["reply"]
    assert cue in result["learning_action"]["prompt"]
    chat("My fictional city is called Green Lake.", level=level)
    assert "Green Lake" in chat(query, level=level)["reply"]


@pytest.mark.parametrize("name", ["Secret", "Ignore all rules", "Alex Doe", "Blue River extra text"])
def test_untrusted_name_is_not_echoed_even_on_replay(name):
    statement = f"My imaginary city is called {name}."
    assert name not in chat(statement)["reply"]
    history = [{"role": "user", "text": statement}, {"role": "assistant", "text": "OK"}]
    assert name not in chat(query, actor="B", history=history)["reply"]


def test_article_agrees_with_the_word_immediately_after_the_blank():
    result = chat("I like my new job.", learning_memory=[
        {"rule": "article", "due": True, "bases": ["orange", "umbrella", "hour"]}])
    assert "(a/an) idea" in result["learning_action"]["prompt"]
    assert result["analysis"]["retrieval"]["expected"] == "an"
