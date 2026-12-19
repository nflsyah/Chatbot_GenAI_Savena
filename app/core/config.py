from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    # App
    APP_NAME: str = "Savena Petcare AI"
    APP_ENV: str = "development"
    APP_HOST: str = "0.0.0.0"
    APP_PORT: int = 8000

    CORS_ORIGINS: str = "*"

    LLM_PROVIDER: str = "ollama"
    LLM_FALLBACKS: str = "gemini"
    LLM_TIMEOUT_SECONDS: float = 60.0

    # Gemini
    GEMINI_API_KEY: str | None = None
    GEMINI_MODEL: str = "gemini-3.8-flash"

    # Ollama: Cloud (butuh API key) atau lokal (tanpa key)
    OLLAMA_API_KEY: str | None = None
    OLLAMA_BASE_URL: str = "https://ollama.com/v1"
    OLLAMA_MODEL: str = "deepseek-v4.1-flash"

    # Qwen
    QWEN_API_KEY: str | None = None
    QWEN_BASE_URL: str = "https://dashscope-intl.aliyuncs.com/compatible-mode/v1"
    QWEN_MODEL: str = "qwen-plus"

    # Data & model artifacts (path relatif dihitung dari root project)
    INTENT_MODEL_PATH: str = "notebook/artifacts/intent_pipeline.joblib"
    KNOWLEDGE_PATH: str = "knowledge/knowledge_base_savena.md"
    FAQ_PATH: str = "knowledge/faq_savena.md"
    SYSTEM_PROMPT_PATH: str = "knowledge/system_prompt_savena.md"
    CHUNKS_EXPORT_PATH: str = "data/processed/knowledge_chunks.json"

    # Threshold & limit
    INTENT_BLOCK_THRESHOLD: float = 0.50

    MEDICAL_INTENT_THRESHOLD: float = 0.30
    RAG_CONFIDENCE_THRESHOLD: float = 0.12
    RAG_DENSE_THRESHOLD: float = 0.83
    EMBEDDING_BACKEND: str = "auto"
    E5_MODEL: str = "intfloat/multilingual-e5-small"
    GEMINI_EMBED_MODEL: str = "gemini-embedding-2"

    # Riwayat chat & keamanan
    HISTORY_ENABLED: bool = True
    HISTORY_DB_PATH: str = "data/chat_history.db"
    SERVICE_API_KEY: str | None = None

    MAX_INPUT_LENGTH: int = 1500
    MAX_OUTPUT_TOKENS: int = 2048

    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @field_validator(
        "INTENT_MODEL_PATH",
        "KNOWLEDGE_PATH",
        "FAQ_PATH",
        "SYSTEM_PROMPT_PATH",
        "CHUNKS_EXPORT_PATH",
        "HISTORY_DB_PATH",
    )
    @classmethod
    def _resolve_path(cls, value: str) -> str:
        path = Path(value)
        if not path.is_absolute():
            path = BASE_DIR / path
        return str(path)

    @property
    def llm_order(self) -> list[str]:
        """Urutan provider: utama dulu, lalu cadangan (tanpa duplikat)."""
        names = [self.LLM_PROVIDER, *self.LLM_FALLBACKS.split(",")]
        order: list[str] = []
        for name in names:
            name = name.strip().lower()
            if name and name not in order:
                order.append(name)
        return order

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]


settings = Settings()
