"""Base abstract class and common data classes for AI Providers."""
from abc import ABC, abstractmethod
from typing import Optional, List, Dict, Any, AsyncGenerator
from pydantic import BaseModel


class AIResponse(BaseModel):
    content: str
    model: str
    provider: str
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    latency_ms: int = 0
    raw_response: Optional[Dict[str, Any]] = None


class BaseAIProvider(ABC):
    """Abstract base class for all AI providers (OpenAI, Anthropic, Local/Ollama)."""

    def __init__(self, api_key: Optional[str] = None, default_model: Optional[str] = None, base_url: Optional[str] = None):
        self.api_key = api_key
        self.default_model = default_model
        self.base_url = base_url

    @abstractmethod
    async def generate(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        model: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 2048,
        response_format: Optional[Dict[str, Any]] = None,
    ) -> AIResponse:
        """Generate text completion asynchronously."""
        pass

    @abstractmethod
    async def generate_stream(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        model: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 2048,
    ) -> AsyncGenerator[str, None]:
        """Stream text completion asynchronously."""
        pass

    @abstractmethod
    async def health_check(self) -> bool:
        """Check if the provider API is accessible and healthy."""
        pass
