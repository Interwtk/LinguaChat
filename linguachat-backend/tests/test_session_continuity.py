"""Twelve additional local HTTP turns. Auth identities and device hints are synthetic."""
import pytest
from fastapi.testclient import TestClient

from app.auth.account_limits import admitted_subject
from app.services.memory import conversation_memory
from main import app


@pytest.mark.guided_chat
def test_cross_session_continuity(monkeypatch):
    monkeypatch.setenv("LINGUACHAT_PROVIDER", "local")
    monkeypatch.setenv("OPENAI_ENABLED", "false")
    session = "synthetic-longitudinal-000001"
    later = "synthetic-longitudinal-000002"
    client = TestClient(app)
    actor = "student-a"
    monkeypatch.setitem(app.dependency_overrides, admitted_subject, lambda: actor)
    conversation_memory.clear()

    def turn(text, target="en", level="A1", sid=session, hints=None):
        result = client.post("/chat", json=dict(session_id=sid, message=text, level=level,
                             target_language=target, native_language="es" if target == "en" else "en",
                             learning_memory=hints))
        assert result.status_code == 200
        return result.json()

    query = "What did I call my island?"
    assert "Alba" in turn("My imaginary island is called Alba.")["reply"]
    assert "Duna" in turn("My fictional island is called Duna.")["reply"]
    actor = "student-b"
    assert "Duna" not in str(turn(query))
    turn("My fictional island is called Faro.")
    actor = "student-a"
    assert "Duna" not in str(turn("¿Cómo se llama mi isla?", "es"))
    turn("Mi isla imaginaria se llama Nube.", "es")
    current = turn(query, level="B1")
    assert "Duna" in current["reply"] and not any(x in str(current) for x in ("Alba", "Faro", "Nube"))
    assert "Nube" in turn("¿Cómo llamé a mi isla?", "es", "A2")["reply"]
    assert "Duna" not in str(turn(query, sid=later))
    hints = [{"rule": "article", "due": True, "bases": ["orange"]}]
    review = turn("I like music.", sid=later, hints=hints)
    assert review["analysis"]["retrieval"]["base"] == "umbrella"
    assert client.post("/chat/forget", json={"session_ids": [session]}).json() == {"forgotten": 2}
    assert "Duna" not in str(turn(query))
    actor = "student-b"
    assert "Faro" in turn(query)["reply"]
    conversation_memory.clear()
