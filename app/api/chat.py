import logging
import secrets

from fastapi import APIRouter, Depends, Header, HTTPException, Query

from app.core.config import settings
from app.schemas.chat import ChatRequest, ChatResponse
from app.services.chatbot_service import ChatbotService
from app.services.history_service import HistoryService

logger = logging.getLogger("savena.api")

def require_api_key(x_api_key: str | None = Header(default=None)):
    expected = settings.SERVICE_API_KEY
    if expected and not secrets.compare_digest((x_api_key or "").encode(), expected.encode()):
        raise HTTPException(status_code=401, detail="X-API-Key tidak valid")


router = APIRouter(prefix="/api/v1", tags=["Savena Chatbot"], dependencies=[Depends(require_api_key)])

chatbot = ChatbotService()
history = HistoryService(settings.HISTORY_DB_PATH) if settings.HISTORY_ENABLED else None


@router.post("/chat", response_model=ChatResponse)
def chat_endpoint(request: ChatRequest):
    try:
        result = chatbot.chat(request.message)
    except Exception:
        logger.exception("Chatbot gagal memproses permintaan")
        raise HTTPException(status_code=500, detail="Internal chatbot error")
    if history:
        history.save(session_id=request.session_id, message=request.message, **result)
    return ChatResponse(**result)


@router.get("/history/{session_id}")
def history_endpoint(session_id: str, limit: int = Query(default=50, ge=1, le=200)):
    # Riwayat berisi data pelanggan: hanya dibuka bila SERVICE_API_KEY diisi.
    if not history or not settings.SERVICE_API_KEY:
        raise HTTPException(status_code=403, detail="Aktifkan HISTORY_ENABLED dan SERVICE_API_KEY")
    return history.list(session_id, limit)
