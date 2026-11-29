"""AI Provider Abstraction Layer - unified interface for multiple LLM providers."""

from app.services.ai_providers.base import BaseAIProvider, AIResponse
from app.services.ai_providers.openai import OpenAIProvider
from app.services.ai_providers.anthropic import AnthropicProvider
from app.services.ai_providers.local import LocalProvider
from app.services.ai_providers.factory import (
    AIProviderFactory,
    ProviderType,
    get_factory,
    initialize_providers,
)

__all__ = [
    "BaseAIProvider",
    "AIResponse",
    "OpenAIProvider",
    "AnthropicProvider",
    "LocalProvider",
    "AIProviderFactory",
    "ProviderType",
    "get_factory",
    "initialize_providers",
]