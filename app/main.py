import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.chat import chatbot, router
from app.core.config import settings

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)

app = FastAPI(
    title=settings.APP_NAME,
    description="AI Customer Service Chatbot for Savena Petcare",
    version="1.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router)


@app.get("/")
def root():
    return {
        "application": settings.APP_NAME,
        "status": "running",
        "version": "1.1.0",
    }


@app.get("/health")
def health():
    # Dipakai Express/Render untuk cek kondisi
    active = chatbot.llm.active
    return {
        "status": "healthy" if active else "degraded",
        "llm_active": active,
        "llm_skipped": chatbot.llm.skipped,
        "intent_model_loaded": chatbot.intent.model is not None,
        "retrieval_mode": chatbot.knowledge.mode,
    }
