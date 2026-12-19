"""Kasus di luar data latih: slang/typo, validator output, ChromaDB, riwayat"""
import numpy as np
import pytest

from app.core.config import settings
from app.services.guardrail_service import GuardrailService
from app.services.history_service import HistoryService
from app.services.knowledge_service import KnowledgeService

guard = GuardrailService()


@pytest.mark.parametrize("text", [
    "anabul gamau makan udh 2 hari", "meng ku muntah2 terus", "kucingku kejangg barusan",
    "dikasih paracetamol boleh ga",
])
def test_medical_slang(text):
    assert guard.detect_medical(text)


@pytest.mark.parametrize("text", [
    "mau grooming kutu dong", "ada jual vitamin bulu rontok kucing?", "jam buka klinik?", "ada vaksin rabies ga",
])
def test_not_medical(text):
    assert not guard.detect_medical(text)


@pytest.mark.parametrize("answer,safe", [
    ("Mulai dari Rp 35.000 ya Kak.", True), ("Mulai dari Rp35.000,- ya.", True),
    ("Biayanya Rp 55.000.", False), ("Sekitar 55 ribu.", False), ("Kisaran 70.000 Kak.", False),
    ("Hubungi 0857-4255-2611, alamat No.34, buka 12.00-21.00, 40 kandang.", True),
])
def test_output_price(answer, safe):
    assert guard.check_output(answer)["safe"] is safe


class FakeEmbedder:
    name = "fake"

    def embed(self, texts, is_query=False):
        v = np.array([[1.0, float("qris" in t.lower()), float("kandang" in t.lower())] for t in texts])
        return v / np.linalg.norm(v, axis=1, keepdims=True)


def test_chromadb_path():
    pytest.importorskip("chromadb")
    service = KnowledgeService([settings.KNOWLEDGE_PATH, settings.FAQ_PATH], embedder=FakeEmbedder())
    assert service.mode == "hybrid+fake+chromadb"
    assert service.retrieve("bisa qris")[0]["dense"] is not None


def test_history_roundtrip(tmp_path):
    history = HistoryService(str(tmp_path / "h.db"))
    history.save(session_id="s1", message="halo", answer="hai", status="success")
    assert history.list("s1")[0]["answer"] == "hai"
    assert history.list("lain") == []
