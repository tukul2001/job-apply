"""Google Gemini provider implementation (REST, plain httpx)."""
import time

import httpx

from app.core.config import settings
from app.services.ai.llm import (
    LLMCapability,
    LLMError,
    LLMProviderStatus,
    LLMRequest,
    LLMResponse,
    LLMUsage,
    ProviderHealth,
    build_safe_prompt,
    wrap_untrusted_for_system,
)
from app.services.ai.registry import BaseProvider

API_ROOT = "https://generativelanguage.googleapis.com/v1beta"
CHAT_TIMEOUT = 120.0


class GeminiFromEnv(BaseProvider):
    name: str = "gemini"
    capabilities_set = {LLMCapability.CHAT, LLMCapability.VISION, LLMCapability.JSON_OUTPUT}

    def __init__(self):
        super().__init__()
        self.api_key = settings.GEMINI_API_KEY or None
        self.model_id = settings.GEMINI_MODEL

    @property
    def capabilities(self) -> set[LLMCapability]:
        return self.capabilities_set

    @property
    def is_configured(self) -> bool:
        return bool(self.api_key)

    @property
    def default_model(self) -> str | None:
        return self.model_id or None

    def complete(self, request: LLMRequest) -> LLMResponse:
        model = request.model or self.default_model
        if not model:
            raise LLMError(self.name, "No model selected and no default configured", retryable=False)

        parts = [{"text": build_safe_prompt(request)}]
        payload: dict = {"contents": [{"role": "user", "parts": parts}]}
        if request.system:
            payload["systemInstruction"] = {
                "parts": [{"text": wrap_untrusted_for_system(request.system)}]
            }
        if request.json_mode:
            payload["generationConfig"] = {"responseMimeType": "application/json"}
        if request.temperature is not None:
            payload.setdefault("generationConfig", {})["temperature"] = request.temperature

        url = f"{API_ROOT}/models/{model}:generateContent"
        params = {"key": self.api_key}
        start = time.monotonic()
        try:
            with httpx.Client(timeout=CHAT_TIMEOUT) as client:
                resp = client.post(url, params=params, json=payload)
            if resp.status_code in (429, 500, 502, 503):
                raise LLMError(self.name, f"HTTP {resp.status_code}: {resp.text[:200]}", retryable=True)
            if resp.status_code >= 400:
                raise LLMError(self.name, f"HTTP {resp.status_code}: {resp.text[:200]}", retryable=False)
            data = resp.json()
        except LLMError:
            raise
        except httpx.HTTPError as exc:
            raise LLMError(self.name, f"Connection error: {exc}", retryable=True)
        finally:
            latency_ms = (time.monotonic() - start) * 1000

        try:
            text = "".join(
                p.get("text", "")
                for c in data["candidates"]
                for p in c.get("content", {}).get("parts", [])
            )
        except (KeyError, IndexError) as exc:
            raise LLMError(self.name, f"Malformed response: {exc}", retryable=False)
        usage = data.get("usageMetadata") or {}
        return LLMResponse(
            text=text,
            provider=self.name,
            model=model,
            usage=LLMUsage(
                input_tokens=usage.get("promptTokenCount"),
                output_tokens=usage.get("candidatesTokenCount"),
                total_tokens=usage.get("totalTokens"),
            ),
            latency_ms=latency_ms,
        )

    def _probe(self) -> ProviderHealth:
        if not self.is_configured:
            return super()._probe()
        return ProviderHealth(
            provider=self.name,
            status=LLMProviderStatus.ONLINE,
            detail="configured",
            capabilities=self.capabilities,
        )
