"""High-level AI service used by all business modules.

Modules never talk to providers directly; they call `AIService.run()`,
which routes the task through the registry, and returns a `Result` that is
either LLM-generated or produced by the module's deterministic fallback.
That is what makes every feature usable with zero AI configured.
"""
from __future__ import annotations

from typing import Callable, TypeVar

from app.services.ai.llm import LLMError, LLMRequest, LLMTask, Result
from app.services.ai.registry import ProviderRegistry, build_default_registry

T = TypeVar("T")


class AIService:
    def __init__(self, registry: ProviderRegistry | None = None, routing: dict | None = None):
        self.registry = registry or build_default_registry()
        # task value -> provider name (None = auto). Refreshable from the DB.
        self._routing: dict[str, str | None] = routing or {}

    def set_routing(self, routing: dict[str, str | None]) -> None:
        self._routing = routing or {}

    def provider_for(self, task: LLMTask, model: str | None = None):
        # Explicit task routing wins; fall back to registry auto-selection.
        forced = self._routing.get(task.value)
        if forced:
            provider = self.registry.get(forced)
            if provider is not None and provider.is_configured:
                return provider
        return self.registry.route(task, model=model)

    def is_available(self) -> bool:
        return self.registry.route(LLMTask.CHAT) is not None

    def run(
        self,
        task: LLMTask,
        *,
        prompt: str,
        system: str | None = None,
        model: str | None = None,
        untrusted_content: list[str] | None = None,
        fallback: Callable[[], T] | None = None,
    ) -> Result[T]:
        """Run a task through the best available provider, or fall back.

        - No provider configured/usable -> deterministic fallback (or None).
        - Provider error -> deterministic fallback when one is supplied.
        - The Result always records its source ("llm:<provider>" or
          "deterministic") so the UI can be transparent about what happened.
        """
        provider = self.provider_for(task, model)
        if provider is None:
            if fallback is None:
                raise LLMError(
                    "none",
                    "No AI provider is configured and no deterministic fallback "
                    "was supplied for this task",
                )
            return Result(fallback(), source="deterministic", detail="no provider configured")

        request = LLMRequest(
            task=task,
            prompt=prompt,
            system=system,
            model=model,
            untrusted_content=untrusted_content or [],
        )
        try:
            response = provider.complete(request)
            return Result(
                value=response.text,
                source=f"llm:{provider.name}",
                detail=f"model={response.model} {response.latency_ms:.0f}ms",
            )
        except LLMError as exc:
            if fallback is None:
                raise
            return Result(fallback(), source="deterministic", detail=f"fallback: {exc}")


# Process-wide default service.
ai_service = AIService()
