import asyncio

import httpx

from app.modules.ai.exceptions import (
    AIInvalidResponseError,
    AIProviderError,
    AIProviderTimeoutError,
)
from app.modules.ai.providers.base import BaseAIProvider, LLMRequest, LLMResponse

_TRANSIENT_STATUS_CODES = {429, 500, 502, 503, 504}


class GeminiProvider(BaseAIProvider):
    """Google Gemini API provider using generateContent REST endpoint via x-goog-api-key header."""

    provider_name = "gemini"

    def __init__(
        self,
        *,
        api_key: str,
        model: str,
        timeout_seconds: float = 25.0,
        max_retries: int = 2,
        base_url: str = "https://generativelanguage.googleapis.com",
    ) -> None:
        self._api_key = api_key
        self._model = model
        self._timeout = timeout_seconds
        self._max_retries = max(0, max_retries)
        self._base_url = base_url.rstrip("/")

    async def generate(self, request: LLMRequest) -> LLMResponse:
        url = f"{self._base_url}/v1beta/models/{self._model}:generateContent"
        headers = {
            "x-goog-api-key": self._api_key,
            "Content-Type": "application/json",
        }
        contents = [
            {
                "role": "model" if m.role == "assistant" else "user",
                "parts": [{"text": m.content}],
            }
            for m in request.messages
        ]
        payload = {
            "systemInstruction": {"parts": [{"text": request.system_prompt}]},
            "contents": contents,
            "generationConfig": {
                "maxOutputTokens": request.max_output_tokens,
                "temperature": request.temperature,
            },
        }

        last_exc: Exception | None = None
        for attempt in range(self._max_retries + 1):
            try:
                async with httpx.AsyncClient(timeout=self._timeout) as client:
                    response = await client.post(url, headers=headers, json=payload)

                if response.status_code in _TRANSIENT_STATUS_CODES and attempt < self._max_retries:
                    await asyncio.sleep(0.35 * (attempt + 1))
                    continue

                if response.status_code >= 400:
                    raise AIProviderError()

                try:
                    data = response.json()
                except ValueError as exc:
                    raise AIInvalidResponseError() from exc

                candidates = data.get("candidates")
                if not isinstance(candidates, list) or not candidates:
                    raise AIInvalidResponseError()

                parts = candidates[0].get("content", {}).get("parts")
                if not isinstance(parts, list):
                    raise AIInvalidResponseError()

                text_chunks = [
                    p.get("text", "")
                    for p in parts
                    if isinstance(p, dict) and isinstance(p.get("text"), str)
                ]
                combined = "".join(text_chunks).strip()
                if not combined:
                    raise AIInvalidResponseError()

                usage = data.get("usageMetadata") or {}
                return LLMResponse(
                    text=combined,
                    provider=self.provider_name,
                    model=self._model,
                    prompt_tokens=usage.get("promptTokenCount"),
                    completion_tokens=usage.get("candidatesTokenCount"),
                )
            except (AIInvalidResponseError, AIProviderError):
                raise
            except httpx.TimeoutException as exc:
                last_exc = exc
                if attempt < self._max_retries:
                    await asyncio.sleep(0.35 * (attempt + 1))
                    continue
                raise AIProviderTimeoutError() from exc
            except httpx.HTTPError as exc:
                last_exc = exc
                if attempt < self._max_retries:
                    await asyncio.sleep(0.35 * (attempt + 1))
                    continue
                raise AIProviderError() from exc

        raise AIProviderError() from last_exc
