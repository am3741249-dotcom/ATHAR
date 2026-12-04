import asyncio

import httpx

from app.modules.ai.exceptions import (
    AIInvalidResponseError,
    AIProviderError,
    AIProviderTimeoutError,
)
from app.modules.ai.providers.base import BaseAIProvider, LLMRequest, LLMResponse

_TRANSIENT_STATUS_CODES = {429, 500, 502, 503, 504}


class OpenAIProvider(BaseAIProvider):
    """OpenAI Chat Completions REST provider."""

    provider_name = "openai"

    def __init__(
        self,
        *,
        api_key: str,
        model: str,
        timeout_seconds: float = 25.0,
        max_retries: int = 2,
        base_url: str = "https://api.openai.com",
    ) -> None:
        self._api_key = api_key
        self._model = model
        self._timeout = timeout_seconds
        self._max_retries = max(0, max_retries)
        self._base_url = base_url.rstrip("/")

    async def generate(self, request: LLMRequest) -> LLMResponse:
        url = f"{self._base_url}/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
        }
        messages = [{"role": "system", "content": request.system_prompt}]
        messages.extend({"role": m.role, "content": m.content} for m in request.messages)
        payload = {
            "model": self._model,
            "messages": messages,
            "max_completion_tokens": request.max_output_tokens,
            "temperature": request.temperature,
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

                choices = data.get("choices")
                if not isinstance(choices, list) or not choices:
                    raise AIInvalidResponseError()

                msg = choices[0].get("message") or {}
                raw_content = msg.get("content")
                if isinstance(raw_content, str):
                    text = raw_content.strip()
                elif isinstance(raw_content, list):
                    text = "".join(
                        part.get("text", "")
                        for part in raw_content
                        if isinstance(part, dict) and isinstance(part.get("text"), str)
                    ).strip()
                else:
                    text = ""

                if not text:
                    raise AIInvalidResponseError()

                usage = data.get("usage") or {}
                return LLMResponse(
                    text=text,
                    provider=self.provider_name,
                    model=self._model,
                    prompt_tokens=usage.get("prompt_tokens"),
                    completion_tokens=usage.get("completion_tokens"),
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
