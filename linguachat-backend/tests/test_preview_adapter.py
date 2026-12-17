import importlib.util
from pathlib import Path
from fastapi.testclient import TestClient


def test_same_origin_preview_uses_existing_local_routers(monkeypatch):
    monkeypatch.setenv('LINGUACHAT_PROVIDER', 'local')
    monkeypatch.setenv('OPENAI_ENABLED', 'false')
    path = Path(__file__).resolve().parents[2] / 'api' / 'index.py'
    spec = importlib.util.spec_from_file_location('preview_api', path)
    adapter = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(adapter)
    with TestClient(adapter.app) as client:
        assert client.get('/api/health').json()['provider'] == 'local'
        response = client.post('/api/chat', json={'message': 'Hello, my name is Alex', 'level': 'A1'})
        assert response.status_code == 200
        assert response.json()['reply']
        response = client.post('/api/learning/evaluate', json={
            'expected_intent': 'introduction', 'learner_response': 'My name is Alex',
            'learner_name': 'Alex', 'assistance_used': False,
        })
        assert response.status_code == 200
        assert 'completed_objective' in response.json()
        assert client.post('/api/chat', json={'message': ''}).status_code == 422
        assert client.get('/api/user').status_code == 404


def test_deployment_without_verified_identity_never_addresses_shared_history(monkeypatch):
    from app.services.memory import conversation_memory
    from ai.schemas import ChatMode, ChatResult, LanguageLevel

    monkeypatch.setenv("LINGUACHAT_AUTH_REQUIRED", "false")
    monkeypatch.delenv("VERCEL", raising=False)
    path = Path(__file__).resolve().parents[2] / "api" / "index.py"
    spec = importlib.util.spec_from_file_location("isolated_preview", path)
    adapter = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(adapter)
    sid = "synthetic-browser-session-123456"
    other = sid + ":es"
    conversation_memory.clear()
    try:
        conversation_memory.add(sid, "private-fixture", ChatResult(reply="example", mode=ChatMode.CHAT,
                                correction=None, explanation=None, suggestion=None), LanguageLevel.A1)
        with TestClient(adapter.app) as client:
            for key, lang in [(sid, "en"), (other, "es")]:
                reply = client.post("/api/chat", json={"message": "Hello" if lang == "en" else "Me llamo Ana",
                                    "session_id": key, "target_language": lang, "native_language": "en"})
                assert reply.status_code == 200 and "private-fixture" not in reply.text
            assert len(conversation_memory.get(sid)) == 1
            assert not conversation_memory.get(other)
            assert not conversation_memory.recent_user_turns(other)
            result = client.post("/api/chat/forget", json={"session_ids": [sid, other]})
            assert result.json() == {"forgotten": 0}
            assert len(conversation_memory.get(sid)) == 1
    finally:
        conversation_memory.clear()
