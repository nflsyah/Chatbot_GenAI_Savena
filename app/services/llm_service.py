"""
Lapisan LLM Savena Petcare.

Satu antarmuka untuk tiga provider:
  - OllamaService  -> Ollama Cloud atau Ollama lokal (OpenAI-compatible)
  - GeminiService  -> Google Gemini API (google-genai)
  - QwenService    -> Qwen via DashScope (OpenAI-compatible)

`LLMRouter` mencoba provider sesuai urutan (LLM_PROVIDER lalu LLM_FALLBACKS)
sehingga jika kena rate limit / kuota habis, otomatis pindah ke
provider berikutnya
"""

import logging

from app.core.config import settings

logger = logging.getLogger("savena.llm")


class LLMError(RuntimeError):
    """Semua provider gagal / tidak tersedia."""


class LLMConfigError(RuntimeError):
    """Konfigurasi provider belum lengkap (mis. API key kosong)."""


def build_grounded_prompt(system_prompt: str, context: str) -> str:
    return f"""{system_prompt}

OFFICIAL RETRIEVED KNOWLEDGE:

<context>
{context}
</context>
"""


class BaseLLM:
    name = "base"

    def generate(self, system_prompt: str, user_message: str, context: str) -> str:
        raise NotImplementedError


# Gemini
class GeminiService(BaseLLM):
    name = "gemini"

    def __init__(self):
        if not settings.GEMINI_API_KEY:
            raise LLMConfigError("GEMINI_API_KEY belum diisi di .env")

        from google import genai
        from google.genai import types

        self._types = types
        self.client = genai.Client(
            api_key=settings.GEMINI_API_KEY,
            http_options=types.HttpOptions(
                timeout=int(settings.LLM_TIMEOUT_SECONDS * 1000)  
            ),
        )
        self.model = settings.GEMINI_MODEL

    def generate(self, system_prompt, user_message, context):
        response = self.client.models.generate_content(
            model=self.model,
            contents=user_message,
            config=self._types.GenerateContentConfig(
                system_instruction=build_grounded_prompt(system_prompt, context),
                temperature=0.2,
                max_output_tokens=settings.MAX_OUTPUT_TOKENS,

                thinking_config=self._types.ThinkingConfig(thinking_level="low"),
            ),
        )

        answer = response.text
        if not answer or not answer.strip():
            raise RuntimeError("Gemini mengembalikan respons kosong.")
        return answer.strip()


# Open-AI-compatible (Ollama, Qwen)
class _OpenAICompatService(BaseLLM):
    def __init__(self, api_key: str, base_url: str, model: str):
        from openai import OpenAI

        self.client = OpenAI(
            api_key=api_key,
            base_url=base_url,
            timeout=settings.LLM_TIMEOUT_SECONDS,
            max_retries=1,
        )
        self.model = model

    def generate(self, system_prompt, user_message, context):
        response = self.client.chat.completions.create(
            model=self.model,
            messages=[
                {
                    "role": "system",
                    "content": build_grounded_prompt(system_prompt, context),
                },
                {"role": "user", "content": user_message},
            ],
            temperature=0.2,
            max_tokens=settings.MAX_OUTPUT_TOKENS,
        )

        answer = response.choices[0].message.content
        if not answer or not answer.strip():
            raise RuntimeError(f"{self.name} mengembalikan respons kosong.")
        return answer.strip()


class OllamaService(_OpenAICompatService):
    name = "ollama"

    def __init__(self):
        # Cloud (ollama.com) wajib API key; server lokal mengabaikannya.
        if "ollama.com" in settings.OLLAMA_BASE_URL and not settings.OLLAMA_API_KEY:
            raise LLMConfigError("OLLAMA_API_KEY belum diisi di .env")
        super().__init__(
            api_key=settings.OLLAMA_API_KEY or "ollama",
            base_url=settings.OLLAMA_BASE_URL,
            model=settings.OLLAMA_MODEL,
        )


class QwenService(_OpenAICompatService):
    name = "qwen"

    def __init__(self):
        if not settings.QWEN_API_KEY:
            raise LLMConfigError("QWEN_API_KEY belum diisi di .env")
        super().__init__(
            api_key=settings.QWEN_API_KEY,
            base_url=settings.QWEN_BASE_URL,
            model=settings.QWEN_MODEL,
        )


PROVIDERS = {
    "gemini": GeminiService,
    "ollama": OllamaService,
    "qwen": QwenService,
}
 
# Router + fallback
class LLMRouter:
    def __init__(self, order=None):
        self.providers: list[BaseLLM] = []
        self.skipped: dict[str, str] = {}
        self.cache: dict[tuple, tuple] = {} 

        for name in order or settings.llm_order:
            cls = PROVIDERS.get(name)
            if cls is None:
                self.skipped[name] = "provider tidak dikenal"
                logger.warning("Provider LLM '%s' tidak dikenal, dilewati", name)
                continue
            try:
                self.providers.append(cls())
            except Exception as exc: 
                self.skipped[name] = str(exc)
                logger.warning("Provider LLM '%s' dilewati: %s", name, exc)

        logger.info(
            "LLM aktif (urutan): %s",
            [p.name for p in self.providers] or "TIDAK ADA",
        )

    @property
    def active(self) -> list[str]:
        return [p.name for p in self.providers]

    def generate(self, system_prompt, user_message, context):
        # Return (jawaban, nama_provider). Raise LLMError jika semua gagal
        if not self.providers:
            raise LLMError(f"Tidak ada provider LLM yang siap. Dilewati: {self.skipped}")

        key = (" ".join(user_message.lower().split()), context, system_prompt)
        if key in self.cache:
            return self.cache[key]

        errors: dict[str, str] = {}
        for provider in self.providers:
            try:
                answer = provider.generate(system_prompt, user_message, context)
                if len(self.cache) >= 200:
                    self.cache.pop(next(iter(self.cache)))
                self.cache[key] = (answer, provider.name)
                return answer, provider.name
            except Exception as exc:
                errors[provider.name] = f"{type(exc).__name__}: {exc}"
                logger.warning(
                    "Provider '%s' gagal (%s), mencoba berikutnya",
                    provider.name,
                    errors[provider.name],
                )

        raise LLMError(f"Semua provider gagal: {errors}")
