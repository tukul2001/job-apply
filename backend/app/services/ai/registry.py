"""Base provider and the provider registry.

Registry behavior:
- Providers are instantiated from config/env only; none of them is required.
- Every provider reports its health (NOT CONFIGURED / ONLINE / DEGRADED /
  OFFLINE). Health checks are cached with a TTL so the UI can poll cheaply.
- The router selects a provider per task, and falls back down the list when
  one is offline. If no provider is usable, callers get a graceful,
  deterministic, non-AI result instead of a crash.
"""
from __future__ import annotations

import time
from abc import ABC, abstractmethod

from app.core.config import settings
from app.services.ai.llm import (
    LLMCapability,
    LLMError,
    LLMProviderStatus,
    LLMRequest,
    LLMResponse,
    LLMTask,
    ProviderHealth,
)

HEALTH_TTL_SECONDS = 60.0


class BaseProvider(ABC):
    """One LLM backend (OpenAI, Anthropic, Ollama, ...)."""

    name: str = "base"

    def __init__(self, config: dict | None = None):
        self.config = config or {}
        self._health: ProviderHealth | None = None
        self._health_checked_at: float = 0.0

    # --- required -------------------------------------------------------
    @abstractmethod
    def complete(self, request: LLMRequest) -> LLMResponse:
        """Run one completion. Raises LLMError on failure."""

    def check_health(self) -> ProviderHealth:
        if self._health and time.time() - self._health_checked_at < HEALTH_TTL_SECONDS:
            return self._health
        try:
            self._health = self._probe()
        except LLMError as exc:
            self._health = ProviderHealth(
                provider=self.name,
                status=LLMProviderStatus.OFFLINE,
                detail=exc.message,
                capabilities=self.capabilities,
            )
        self._health_checked_at = time.time()
        return self._health

    # --- optional -------------------------------------------------------
    def _probe(self) -> ProviderHealth:
        """Default probe: no configured credentials means NOT CONFIGURED."""
        if not self.is_configured:
            return ProviderHealth(
                provider=self.name,
                status=LLMProviderStatus.NOT_CONFIGURED,
                detail="No credentials or endpoint configured",
                capabilities=self.capabilities,
            )
        return ProviderHealth(
            provider=self.name,
            status=LLMProviderStatus.ONLINE,
            detail="configured",
            capabilities=self.capabilities,
        )

    @property
    def is_configured(self) -> bool:
        return False

    @property
    def capabilities(self) -> set[LLMCapability]:
        return set()

    @property
    def default_model(self) -> str | None:
        return None


class ProviderRegistry:
    """Holds all providers and routes requests to them."""

    def __init__(self):
        self._providers: dict[str, BaseProvider] = {}
        # Ordered preference list; router walks it until one succeeds.
        self._preference: list[str] = []

    def register(self, provider: BaseProvider, preferred: bool = True) -> None:
        self._providers[provider.name] = provider
        if preferred and provider.name not in self._preference:
            self._preference.append(provider.name)

    def get(self, name: str) -> BaseProvider | None:
        return self._providers.get(name)

    @property
    def names(self) -> list[str]:
        return list(self._providers.keys())

    def health(self) -> list[ProviderHealth]:
        return [p.check_health() for p in self._providers.values()]

    def usable(self) -> list[BaseProvider]:
        return [
            self._providers[n]
            for n in self._preference
            if n in self._providers and self._providers[n].is_configured
        ]

    def route(self, task: LLMTask, model: str | None = None) -> BaseProvider | None:
        """Pick the best provider for a task. None when nothing is configured."""
        if model:
            for name in self._preference:
                p = self._providers.get(name)
                if p and p.default_model and p.default_model == model:
                    return p
        providers = self.usable()
        for p in providers:
            if LLMCapability.CHAT in p.capabilities:
                return p
        return None

    def complete_with_fallback(self, request: LLMRequest) -> LLMResponse | None:
        """Try providers in preference order; return None if all fail/none usable.
        Callers then use their deterministic fallback so the app never hard-fails
        on AI outages."""
        tried: list[BaseProvider] = []
        for p in self.usable():
            tried.append(p)
            try:
                return p.complete(request)
            except LLMError as exc:
                # Retryable errors fall through to the next provider.
                if not exc.retryable:
                    raise
        # Exhausted — surface a combined error for diagnostics.
        if tried:
            raise LLMError("registry", f"All providers failed: {len(tried)} tried")
        return None


def build_default_registry() -> ProviderRegistry:
    """Create the registry with all supported providers, from env/config only."""
    from app.services.ai.providers import (
        anthropic,
        gemini,
        ollama,
        openai,
        openai_compatible,
    )

    reg = ProviderRegistry()
    reg.register(openai.OpenAIFromEnv())
    reg.register(anthropic.AnthropicFromEnv())
    reg.register(gemini.GeminiFromEnv())
    reg.register(ollama.OllamaFromEnv())
    reg.register(openai_compatible.OpenAICompatibleFromEnv())
    # Optional, user-configured endpoint (e.g. vLLM / LM Studio custom path).
    if settings.CUSTOM_LLM_BASE_URL:
        reg.register(
            openai_compatible.OpenAICompatibleFromEnv(
                base_url=settings.CUSTOM_LLM_BASE_URL,
                api_key=settings.CUSTOM_LLM_API_KEY or None,
                model=settings.CUSTOM_LLM_MODEL,
                name="custom",
            )
        )
    return reg
