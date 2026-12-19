import os
import warnings

import pytest

warnings.filterwarnings("ignore")

os.environ.update(EMBEDDING_BACKEND="none", HISTORY_ENABLED="false", SERVICE_API_KEY="")


class StubLLM:
    """LLM palsu: tes pipeline tanpa internet / API key."""

    active = ["stub"]
    skipped = {}

    def generate(self, system_prompt, user_message, context):
        return "Jawaban contoh dari LLM.", "stub"


class FailingLLM(StubLLM):
    def generate(self, system_prompt, user_message, context):
        raise RuntimeError("kuota habis")


@pytest.fixture(scope="session")
def bot():
    from app.services.chatbot_service import ChatbotService

    service = ChatbotService()
    service.llm = StubLLM()
    return service


@pytest.fixture()
def client(bot):
    from fastapi.testclient import TestClient

    from app.api import chat as chat_module
    from app.main import app

    original = chat_module.chatbot.llm
    chat_module.chatbot.llm = StubLLM()
    yield TestClient(app)
    chat_module.chatbot.llm = original
