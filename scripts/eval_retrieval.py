"""python -m scripts.eval_retrieval  -> hit@3 & penolakan luar topik (lama vs hybrid)."""
from pathlib import Path

import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from app.core.config import settings
from app.services.knowledge_service import KnowledgeService

ROOT = Path(__file__).resolve().parents[1]


def evaluate(get_chunks, df):
    inside, outside = df[df.expected.notna()], df[df.expected.isna()]
    hits = [any(e.lower() in c.lower() for c in get_chunks(q)) for q, e in zip(inside["query"], inside.expected)]
    rejected = [not get_chunks(q) for q in outside["query"]]
    return {"hit@3": f"{sum(hits)}/{len(hits)}", "tolak_luar_topik": f"{sum(rejected)}/{len(rejected)}"}


def run():
    df = pd.read_csv(ROOT / "data" / "eval" / "retrieval_eval.csv")
    service = KnowledgeService([settings.KNOWLEDGE_PATH, settings.FAQ_PATH])
    vectorizer = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True)
    matrix = vectorizer.fit_transform(service.chunks)

    def baseline(q):
        scores = cosine_similarity(vectorizer.transform([q]), matrix)[0]
        return [service.chunks[i] for i in scores.argsort()[::-1][:3] if scores[i] >= 0.05]

    def hybrid(q):
        context, _ = service.get_context(q)
        return [context] if context else []

    return pd.DataFrame({"tfidf_lama": evaluate(baseline, df), service.mode: evaluate(hybrid, df)}).T


if __name__ == "__main__":
    print(run().to_string())
