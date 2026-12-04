from app.core.config import Settings
from app.modules.ai.exceptions import AINotConfiguredError
from app.modules.ai.providers.base import BaseAIProvider
from app.modules.ai.providers.gemini import GeminiProvider
from app.modules.ai.providers.openai import OpenAIProvider


def create_ai_provider(cfg: Settings) -> BaseAIProvider:
    if not cfg.ai_enabled:
        raise AINotConfiguredError("خدمة مساعد أثَر الذكي غير مفعّلة حاليًا في إعدادات الخادم.")

    api_key = cfg.active_ai_api_key
    if not api_key:
        raise AINotConfiguredError(
            "لم يتم إعداد مفتاح مزود الذكاء الاصطناعي على الخادم بعد. يرجى إضافته في متغيرات البيئة."
        )

    if cfg.ai_provider == "gemini":
        return GeminiProvider(
            api_key=api_key,
            model=cfg.effective_ai_model,
            timeout_seconds=cfg.ai_timeout_seconds,
            max_retries=cfg.ai_max_retries,
        )

    if cfg.ai_provider == "openai":
        return OpenAIProvider(
            api_key=api_key,
            model=cfg.effective_ai_model,
            timeout_seconds=cfg.ai_timeout_seconds,
            max_retries=cfg.ai_max_retries,
        )

    raise AINotConfiguredError("مزود الذكاء الاصطناعي المحدد غير مدعوم.")
