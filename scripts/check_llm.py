"""python -m scripts.check_llm  -> tes API key tiap provider (memanggil API sungguhan)."""
from app.core.config import settings
from app.services.llm_service import PROVIDERS

for name in settings.llm_order:
    try:
        answer = PROVIDERS[name]().generate("Jawab singkat.", "Halo!", "-")
        print(f"[OK]    {name}: {answer[:80]}")
    except Exception as exc:
        print(f"[GAGAL] {name}: {type(exc).__name__}: {exc}")

if settings.EMBEDDING_BACKEND != "none":
    from app.services.embeddings import build_embedder

    embedder = build_embedder(settings.EMBEDDING_BACKEND)
    try:
        print(f"[OK]    embedding {embedder.name}: dimensi {len(embedder.embed(['halo'], is_query=True)[0])}")
    except Exception as exc:
        print(f"[INFO]  embedding tidak aktif (retrieval leksikal tetap jalan): {exc}")
