# Embedding semantik opsional: 'e5' (lokal, gratis) atau 'gemini' (API)
import logging
from functools import lru_cache

import numpy as np

from app.core.config import settings

logger = logging.getLogger("savena.embeddings")


@lru_cache(maxsize=2)
def load_sentence_model(name: str):
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(name)


class E5Embedder:
    name = "e5"

    def __init__(self):
        self.model = load_sentence_model(settings.E5_MODEL)

    def embed(self, texts, is_query=False):
        prefix = "query: " if is_query else "passage: "
        return np.asarray(self.model.encode([prefix + t for t in texts], normalize_embeddings=True))


class GeminiEmbedder:
    name = "gemini"

    def __init__(self):
        if not settings.GEMINI_API_KEY:
            raise ValueError("GEMINI_API_KEY kosong")
        from google import genai

        self.client = genai.Client(api_key=settings.GEMINI_API_KEY)

    def embed(self, texts, is_query=False):
        prefix = "task: search result | query: " if is_query else "title: none | text: "
        vectors = []
        for text in texts: 
            result = self.client.models.embed_content(model=settings.GEMINI_EMBED_MODEL, contents=prefix + text)
            vectors.append(result.embeddings[0].values)
        matrix = np.asarray(vectors, dtype=float)
        return matrix / np.linalg.norm(matrix, axis=1, keepdims=True)


def build_embedder(backend: str):
    # auto = pakai e5 bila terpasang; gagal apa pun -> None (retrieval tetap jalan)
    backend = backend.strip().lower()
    cls = {"auto": E5Embedder, "e5": E5Embedder, "gemini": GeminiEmbedder}.get(backend)
    if cls is None:
        return None
    try:
        return cls()
    except Exception as exc:
        logger.warning("Embedding '%s' tidak aktif: %s", backend, exc)
        return None
