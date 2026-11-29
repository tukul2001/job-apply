"""Factory for creating and managing AI providers."""
from enum import Enum
from typing import Optional, Dict, Any, List
from app.services.ai_providers.base import BaseAIProvider, AIResponse
from app.services.ai_providers.openai import OpenAIProvider
from app.services.ai_providers.anthropic import AnthropicProvider
from app.services.ai_providers.local import LocalProvider


class ProviderType(str, Enum):
    OPENAI = "openai"
    ANTHROPIC = "anthropic"
    LOCAL = "local"


class AIProviderFactory:
    """Factory for creating and managing AI provider instances."""

    def __init__(self):
        self._providers: Dict[ProviderType, BaseAIProvider] = {}
        self._default_provider: Optional[ProviderType] = None
        self._fallback_chain: List[ProviderType] = []

    def register_provider(
        self,
        provider_type: ProviderType,
        provider: BaseAIProvider,
        is_default: bool = False,
        is_fallback: bool = True,
    ):
        """Register a provider instance."""
        self._providers[provider_type] = provider
        if is_default:
            self._default_provider = provider_type
        if is_fallback and provider_type not in self._fallback_chain:
            self._fallback_chain.append(provider_type)

    def get_provider(self, provider_type: Optional[ProviderType] = None) -> Optional[BaseAIProvider]:
        """Get a specific provider or the default one."""
        if provider_type:
            return self._providers.get(provider_type)
        if self._default_provider:
            return self._providers.get(self._default_provider)
        # Return first available if no default set
        for pt in self._fallback_chain:
            if pt in self._providers:
                return self._providers[pt]
        return None

    def get_all_providers(self) -> Dict[ProviderType, BaseAIProvider]:
        """Get all registered providers."""
        return self._providers.copy()

    async def generate(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        provider_type: Optional[ProviderType] = None,
        model: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 2048,
        response_format: Optional[Dict[str, Any]] = None,
        use_fallback: bool = True,
    ) -> AIResponse:
        """Generate text with automatic fallback to other providers on failure."""
        # Try specific provider or default
        primary_provider = self.get_provider(provider_type)
        if primary_provider:
            try:
                return await primary_provider.generate(
                    prompt=prompt,
                    system_prompt=system_prompt,
                    model=model,
                    temperature=temperature,
                    max_tokens=max_tokens,
                    response_format=response_format,
                )
            except Exception as e:
                if not use_fallback:
                    raise

        # Fallback chain
        for pt in self._fallback_chain:
            if pt == provider_type or pt == self._default_provider:
                continue
            provider = self._providers.get(pt)
            if provider:
                try:
                    return await provider.generate(
                        prompt=prompt,
                        system_prompt=system_prompt,
                        model=model,
                        temperature=temperature,
                        max_tokens=max_tokens,
                        response_format=response_format,
                    )
                except Exception:
                    continue

        raise Exception("All AI providers failed to generate response")

    async def health_check_all(self) -> Dict[ProviderType, bool]:
        """Health check all registered providers."""
        results = {}
        for pt, provider in self._providers.items():
            try:
                results[pt] = await provider.health_check()
            except Exception:
                results[pt] = False
        return results

    async def get_available_models(self) -> Dict[ProviderType, List[str]]:
        """Get available models for all providers (where supported)."""
        models = {}
        for pt, provider in self._providers.items():
            try:
                if hasattr(provider, 'list_models'):
                    models[pt] = await provider.list_models()
                else:
                    models[pt] = [provider.default_model] if provider.default_model else []
            except Exception:
                models[pt] = []
        return models


# Global factory instance
_factory: Optional[AIProviderFactory] = None


def get_factory() -> AIProviderFactory:
    """Get or create the global AI provider factory."""
    global _factory
    if _factory is None:
        _factory = AIProviderFactory()
    return _factory


async def initialize_providers(
    openai_api_key: Optional[str] = None,
    openai_model: str = "gpt-4o-mini",
    anthropic_api_key: Optional[str] = None,
    anthropic_model: str = "claude-3-5-sonnet-20241022",
    local_base_url: str = "http://localhost:11434",
    local_model: str = "llama3.2:3b",
    default_provider: str = "local",
) -> AIProviderFactory:
    """Initialize all AI providers from configuration."""
    factory = get_factory()

    # Register OpenAI if configured
    if openai_api_key:
        factory.register_provider(
            ProviderType.OPENAI,
            OpenAIProvider(api_key=openai_api_key, default_model=openai_model),
            is_default=(default_provider == "openai"),
            is_fallback=True,
        )

    # Register Anthropic if configured
    if anthropic_api_key:
        factory.register_provider(
            ProviderType.ANTHROPIC,
            AnthropicProvider(api_key=anthropic_api_key, default_model=anthropic_model),
            is_default=(default_provider == "anthropic"),
            is_fallback=True,
        )

    # Register Local (always available as fallback)
    factory.register_provider(
        ProviderType.LOCAL,
        LocalProvider(base_url=local_base_url, default_model=local_model),
        is_default=(default_provider == "local"),
        is_fallback=True,
    )

    return factory