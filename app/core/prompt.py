from app.core.config import settings
def load_system_prompt(path: str | None = None) -> str:
    with open(path or settings.SYSTEM_PROMPT_PATH, "r", encoding="utf-8") as f:
        return f.read()
