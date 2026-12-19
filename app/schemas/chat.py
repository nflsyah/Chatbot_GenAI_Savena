from pydantic import BaseModel, Field

from app.core.config import settings


class ChatRequest(BaseModel):
    message: str = Field(
        min_length=1,
        max_length=settings.MAX_INPUT_LENGTH,
        description="Pertanyaan pelanggan.",
        examples=["Jam buka klinik hari Senin jam berapa?"],
    )
    session_id: str | None = Field(
        default=None, max_length=100, description="Opsional, untuk mengelompokkan riwayat chat."
    )


class ChatResponse(BaseModel):
    answer: str = Field(description="Jawaban chatbot yang siap ditampilkan.")
    status: str = Field(
        description=(
            "success | medical | pricing | prompt_injection | out_of_scope | "
            "low_intent_confidence | knowledge_not_found | llm_error | "
            "output_price_violation | output_medical_violation | empty | too_long"
        )
    )
    intent: str | None = None
    confidence: float | None = None
    retrieval_score: float | None = None
    provider: str | None = Field(
        default=None, description="LLM yang menjawab (gemini/ollama/qwen), jika ada."
    )
