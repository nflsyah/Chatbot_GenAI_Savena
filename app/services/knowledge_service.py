"""
Retrieval hybrid atas knowledge base + FAQ.

  1. BM25 (kata) + TF-IDF karakter (tahan typo/imbuhan), dengan ekspansi sinonim
  2. Opsional: embedding semantik yang disimpan di ChromaDB
  3. Skor digabung; konteks hanya diteruskan bila cukup relevan
"""

import json
import logging
import math
import os
import re
from collections import Counter

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from app.core.config import settings
from app.core.text import normalize_text
from app.services.embeddings import build_embedder

logger = logging.getLogger("savena.knowledge")

STOPWORDS = set(
    "ada apa yang di ke dari dan atau ini itu ya kak min dok dong sih kah saya aku mau bisa tidak "
    "bagaimana berapa untuk dengan the a is do you nggih kalau harus cara sama buat lagi".split()
)


SYNONYMS = {
    r"\b(titip|mudik|boarding)": "pet hotel penitipan",
    r"\b(mandi|salon|kutu)": "grooming",
    r"\b(steril|kastrasi)": "operasi steril booking",
    r"\b(mana|loc|maps|daerah|rute)\b": "alamat lokasi",
    r"\b(open|jam|praktek|praktik|tutup|buka)\b": "jam operasional buka",
    r"\b(wa|whatsapp|kontak|nomor)\b": "whatsapp resmi hubungi",
    r"\b(qris|bayar|transfer|cash)\b": "metode pembayaran",
    r"\b(jual|beli|stok|sedia)\b": "produk pakan vitamin obat cacing",
    r"\bsapa dokter|\bsiapa dokter|\bdokter\b": "dokter penanggung jawab drh",
    r"\btanda tangan|formulir": "informed consent persetujuan",
}


def expand_query(query: str) -> str:
    clean = normalize_text(query)
    extra = [terms for pattern, terms in SYNONYMS.items() if re.search(pattern, clean)]
    return " ".join([clean, *extra])


def tokenize(text: str) -> list[str]:
    return [w for w in normalize_text(text).split() if w not in STOPWORDS and len(w) > 1]


class KnowledgeService:
    def __init__(self, knowledge_paths, embedder="settings"):
        if isinstance(knowledge_paths, (str, os.PathLike)):
            knowledge_paths = [knowledge_paths]
        self.knowledge_paths = [str(p) for p in knowledge_paths]
        self.chunks: list[str] = []
        self.embedder = build_embedder(settings.EMBEDDING_BACKEND) if embedder == "settings" else embedder
        self.collection = None
        self.load_knowledge()

    # chunking
    @staticmethod
    def _chunk_markdown(text: str) -> list[str]:
        sections = re.split(r"(?=^## )|^---\s*$", text, flags=re.MULTILINE)
        return [s.strip() for s in sections if s and len(s.strip()) > 80]

    @staticmethod
    def _chunk_faq(text: str) -> list[str]:
        """Satu chunk = satu pasang Q/A."""
        chunks = []
        for block in re.split(r"\n(?=Q:)", text):
            block = re.sub(r"^#.*$", "", block, flags=re.MULTILINE).strip()
            if block.startswith("Q:") and "A:" in block:
                chunks.append(re.sub(r"\n+", "\n", block))
        return chunks

    def load_knowledge(self):
        for path in self.knowledge_paths:
            with open(path, "r", encoding="utf-8") as f:
                text = f.read().replace("\r\n", "\n")
            is_faq = os.path.basename(path).lower().startswith("faq")
            self.chunks.extend(self._chunk_faq(text) if is_faq else self._chunk_markdown(text))
        if not self.chunks:
            raise ValueError("Knowledge base kosong")

        docs = [Counter(tokenize(c)) for c in self.chunks]
        self.doc_tf = docs
        self.doc_len = [sum(d.values()) for d in docs]
        self.avg_len = sum(self.doc_len) / len(docs)
        df = Counter(term for d in docs for term in d)
        self.idf = {t: math.log(1 + (len(docs) - n + 0.5) / (n + 0.5)) for t, n in df.items()}

        self.char_vectorizer = TfidfVectorizer(
            preprocessor=normalize_text, analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True
        )
        self.char_matrix = self.char_vectorizer.fit_transform(self.chunks)

        if self.embedder:
            self._build_vector_store()
        self._export_chunks()

    def _build_vector_store(self):
        try:
            import chromadb
            from chromadb.config import Settings as ChromaSettings

            client = chromadb.EphemeralClient(settings=ChromaSettings(anonymized_telemetry=False))
            name = f"savena_{id(self)}"
            self.collection = client.create_collection(name, metadata={"hnsw:space": "cosine"})
            self.collection.add(
                ids=[str(i) for i in range(len(self.chunks))],
                embeddings=self.embedder.embed(self.chunks).tolist(),
                documents=self.chunks,
            )
        except Exception as exc:
            logger.warning("Vector store tidak aktif, pakai retrieval leksikal: %s", exc)
            self.collection = None

    def _export_chunks(self):
        try:
            os.makedirs(os.path.dirname(settings.CHUNKS_EXPORT_PATH), exist_ok=True)
            with open(settings.CHUNKS_EXPORT_PATH, "w", encoding="utf-8") as f:
                json.dump(self.chunks, f, ensure_ascii=False, indent=2)
        except OSError as exc:
            logger.warning("Gagal menulis chunk export: %s", exc)

    # scoring
    @property
    def mode(self) -> str:
        return f"hybrid+{self.embedder.name}+chromadb" if self.collection else "hybrid-lexical"

    def _bm25(self, terms, k1=1.5, b=0.75):
        """Dinormalisasi 0..1 terhadap skor maksimum teoritis query."""
        known = [t for t in set(terms)]
        max_idf = math.log(1 + (len(self.chunks) + 0.5) / 0.5)
        ceiling = sum(self.idf.get(t, max_idf) for t in known) * (k1 + 1) or 1.0
        scores = []
        for tf, length in zip(self.doc_tf, self.doc_len):
            s = sum(
                self.idf[t] * tf[t] * (k1 + 1) / (tf[t] + k1 * (1 - b + b * length / self.avg_len))
                for t in known if t in tf
            )
            scores.append(s / ceiling)
        return scores

    def _dense(self, query):
        if not self.collection:
            return None
        try:
            found = self.collection.query(
                query_embeddings=self.embedder.embed([query], is_query=True).tolist(),
                n_results=len(self.chunks),
            )
            scores = [0.0] * len(self.chunks)
            for idx, distance in zip(found["ids"][0], found["distances"][0]):
                scores[int(idx)] = 1.0 - distance
            return scores
        except Exception as exc:  # mis. API embedding sedang gagal
            logger.warning("Dense retrieval gagal: %s", exc)
            return None

    def retrieve(self, query, top_k=3):
        expanded = expand_query(query)
        bm25 = self._bm25(tokenize(expanded))
        chars = cosine_similarity(self.char_vectorizer.transform([expanded]), self.char_matrix)[0]
        lexical = [0.6 * b + 0.4 * c for b, c in zip(bm25, chars)]
        dense = self._dense(query)

        items = []
        for i, chunk in enumerate(self.chunks):
            item = {"content": chunk, "lexical": float(lexical[i]), "dense": None, "score": float(lexical[i])}
            if dense:
                item["dense"] = float(dense[i])
                item["score"] = 0.5 * item["lexical"] + 0.5 * max(0.0, item["dense"])
            items.append(item)
        
        ranked = sorted(items, key=lambda x: x["score"], reverse=True)[:top_k]

        for rank, item in enumerate(ranked, 1):
            logger.info(
                "RETRIEVAL DEBUG | rank=%s | score=%.4f | lexical=%.4f | dense=%s | relevant=%s | content=%s",
                rank,
                item["score"],
                item["lexical"],
                f"{item['dense']:.4f}" if item["dense"] is not None else "None",
                self._is_relevant(item),
                item["content"][:150].replace("\\n", " "),
            )

        return ranked

    def _is_relevant(self, item):
        if item["lexical"] >= settings.RAG_CONFIDENCE_THRESHOLD:
            return True
        return item["dense"] is not None and item["dense"] >= settings.RAG_DENSE_THRESHOLD

    def get_context(self, query, top_k=3):
        results = self.retrieve(query, top_k)
        if not results or not self._is_relevant(results[0]):
            return "", results
        best = results[0]["score"]
        kept = [r for r in results if r["score"] >= 0.45 * best]
        return "\n\n".join(r["content"] for r in kept), results
