"""Anthropic provider implementation (plain HTTP, /v1/messages)."""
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

API_BASE = "https://api.anthropic.com/v1"
CHAT_TIMEOUT = 120.0


class AnthropicFromEnv(BaseProvider):
    name: str = "anthropic"
    capabilities_set = {LLMCapability.CHAT, LLMCapability.JSON_OUTPUT, LLMCapability.TOOL_USE}

    def __init__(self):
        super().__init__()
        self.api_key = settings.ANTHROPIC_API_KEY or None
        self.model_id = settings.ANTHROPIC_MODEL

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
        payload: dict = {
            "model": request.model or self.default_model,
            "max_tokens": request.max_tokens or 2048,
            "temperature": request.temperature,
            "messages": [
                {"role": "user", "content": build_safe_prompt(request)}
            ],
        }
        if not payload["model"]:
            raise LLMError(self.name, "No model selected and no default configured", retryable=False)
        if request.system:
            payload["system"] = wrap_untrusted_for_system(request.system)

        headers = {
            "x-api-key": self.api_key or "",
            "anthropic-version": "2023-06-01",
            "Content-Type": "application/json",
        }
        start = time.monotonic()
        try:
            with httpx.Client(base_url=API_BASE, headers=headers, timeout=CHAT_TIMEOUT) as client:
                resp = client.post("/messages", json=payload)
            if resp.status_code in (429, 500, 503):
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

        parts = [b.get("text", "") for b in data.get("content", []) if b.get("type") == "text"]
        usage = data.get("usage") or {}
        return LLMResponse(
            text="".join(parts),
            provider=self.name,
            model=payload["model"],
            usage=LLMUsage(
                input_tokens=usage.get("input_tokens"),
                output_tokens=usage.get("output_tokens"),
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
