from tests.conftest import FailingLLM


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    body = r.json()
    assert body["intent_model_loaded"] is True
    assert body["llm_active"] == ["stub"]


def test_chat_success_contract(client):
    r = client.post("/api/v1/chat", json={"message": "Jam buka klinik hari Senin jam berapa?"})
    assert r.status_code == 200
    body = r.json()
    assert set(body) == {"answer", "status", "intent", "confidence", "retrieval_score", "provider"}
    assert body["status"] == "success"


def test_chat_empty_json_is_422(client):
    assert client.post("/api/v1/chat", json={}).status_code == 422


def test_chat_blank_message_is_handled(client):
    r = client.post("/api/v1/chat", json={"message": "   "})
    assert r.status_code == 200
    assert r.json()["status"] == "empty"


def test_chat_too_long_is_422(client):
    assert client.post("/api/v1/chat", json={"message": "a" * 1501}).status_code == 422


def test_llm_failure_returns_friendly_message(client):
    from app.api import chat as chat_module

    chat_module.chatbot.llm = FailingLLM()
    # FailingLLM tidak punya router: bungkus agar sama dengan LLMRouter
    class Wrapper:
        active, skipped = ["failing"], {}
        generate = staticmethod(FailingLLM().generate)

    chat_module.chatbot.llm = Wrapper()
    r = client.post("/api/v1/chat", json={"message": "Jam buka klinik hari Senin jam berapa?"})
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "llm_error"
    assert "0857-4255-2611" in body["answer"]
