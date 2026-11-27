"""OpenAI-compatible HTTP provider (used by OpenAI and any /v1/chat endpoint).

Deliberately uses plain httpx instead of vendor SDKs:
- one shared implementation for OpenAI + Ollama + vLLM + LM Studio + custom
- no vendor dependency pinned into the app
- trivially unit-testable with a mocked transport
"""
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

CHAT_TIMEOUT = 120.0


class OpenAICompatibleProvider(BaseProvider):
    """Base for every /v1/chat/completions-shaped backend."""

    name: str = "openai_compatible"
    api_base: str = ""
    api_key: str | None = None
    model_id: str = ""
    capabilities_set: set[LLMCapability] = {
        LLMCapability.CHAT,
        LLMCapability.JSON_OUTPUT,
    }

    @property
    def capabilities(self) -> set[LLMCapability]:
        return self.capabilities_set

    @property
    def is_configured(self) -> bool:
        return bool(self.api_base)

    @property
    def default_model(self) -> str | None:
        return self.model_id or None

    def _client(self) -> httpx.Client:
        headers: dict[str, str] = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        return httpx.Client(base_url=self.api_base, headers=headers, timeout=CHAT_TIMEOUT)

    def complete(self, request: LLMRequest) -> LLMResponse:
        payload: dict = {
            "model": request.model or self.default_model,
            "messages": [],
            "temperature": request.temperature,
        }
        if not payload["model"]:
            raise LLMError(self.name, "No model selected and no default configured", retryable=False)
        if request.system:
            payload["messages"].append(
                {"role": "system", "content": wrap_untrusted_for_system(request.system)}
            )
        if request.max_tokens:
            payload["max_tokens"] = request.max_tokens
        if request.json_mode:
            payload["response_format"] = {"type": "json_object"}
        payload["messages"].append({"role": "user", "content": build_safe_prompt(request)})

        start = time.monotonic()
        try:
            with self._client() as client:
                resp = client.post("/chat/completions", json=payload)
            if resp.status_code >= 500:
                raise LLMError(self.name, f"HTTP {resp.status_code}: {resp.text[:200]}", retryable=True)
            if resp.status_code == 429:
                raise LLMError(self.name, "Rate limited", retryable=True)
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
            text = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError) as exc:
            raise LLMError(self.name, f"Malformed response: {exc}", retryable=False)
        usage = data.get("usage") or {}
        return LLMResponse(
            text=text or "",
            provider=self.name,
            model=payload["model"],
            usage=LLMUsage(
                input_tokens=usage.get("prompt_tokens"),
                output_tokens=usage.get("completion_tokens"),
                total_tokens=usage.get("total_tokens"),
            ),
            latency_ms=latency_ms,
        )

    def _probe(self) -> ProviderHealth:
        if not self.is_configured:
            return super()._probe()
        # A light GET /models (or /v1/models) proves reachability without
        # burning quota. Some servers don't expose it — treat 404 as online.
        try:
            with self._client() as client:
                resp = client.get("/models", timeout=10.0)
            if resp.status_code in (200, 401, 403, 404):
                status = LLMProviderStatus.ONLINE
                detail = "reachable"
            else:
                status = LLMProviderStatus.DEGRADED
                detail = f"HTTP {resp.status_code} from /models"
        except httpx.HTTPError:
            status = LLMProviderStatus.OFFLINE
            detail = "unreachable"
        return ProviderHealth(
            provider=self.name,
            status=status,
            detail=detail,
            capabilities=self.capabilities,
        )


class OpenAIFromEnv(OpenAICompatibleProvider):
    name = "openai"

    def __init__(self):
        super().__init__()
        self.api_base = "https://api.openai.com/v1"
        self.api_key = settings.OPENAI_API_KEY or None
        self.model_id = settings.OPENAI_MODEL

    @property
    def is_configured(self) -> bool:
        return bool(self.api_key)


class OllamaFromEnv(OpenAICompatibleProvider):
    name = "ollama"
    capabilities_set = {LLMCapability.CHAT}

    def __init__(self):
        super().__init__()
        self.api_base = settings.OLLAMA_BASE_URL or "http://127.0.0.1:11434"
        self.api_key = None
        self.model_id = settings.OLLAMA_MODEL

    @property
    def is_configured(self) -> bool:
        # Ollama is local-first; it counts as configured once a model is picked.
        # Health probing then verifies the server is actually reachable.
        return bool(self.model_id)

    def _probe(self) -> ProviderHealth:
        if not self.model_id:
            return ProviderHealth(
                provider=self.name,
                status=LLMProviderStatus.NOT_CONFIGURED,
                detail="No Ollama model selected (OLLAMA_MODEL)",
                capabilities=self.capabilities,
            )
        try:
            with self._client() as client:
                resp = client.get("/tags", timeout=5.0)
            if resp.status_code == 200:
                models = [m.get("name") for m in resp.json().get("models", [])]
                status = LLMProviderStatus.ONLINE
                detail = f"online; models: {', '.join(models) if models else 'none pulled yet'}"
            else:
                status = LLMProviderStatus.DEGRADED
                detail = f"HTTP {resp.status_code} from /tags"
        except httpx.HTTPError:
            status = LLMProviderStatus.OFFLINE
            detail = "Ollama server not reachable"
        return ProviderHealth(
            provider=self.name, status=status, detail=detail, capabilities=self.capabilities
        )


class OpenAICompatibleFromEnv(OpenAICompatibleProvider):
    """User-supplied OpenAI-compatible endpoint (vLLM, LM Studio, ...)."""

    def __init__(
        self,
        base_url: str | None = None,
        api_key: str | None = None,
        model: str | None = None,
        name: str | None = None,
    ):
        super().__init__()
        self.api_base = (base_url or settings.OPENAI_COMPAT_BASE_URL or "").rstrip("/")
        self.api_key = api_key or settings.OPENAI_COMPAT_API_KEY or None
        self.model_id = model or settings.OPENAI_COMPAT_MODEL
        if name:
            self.name = name
