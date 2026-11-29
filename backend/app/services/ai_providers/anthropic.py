"""Anthropic API provider implementation."""
import time
from typing import Optional, Dict, Any, AsyncGenerator
import anthropic
from app.services.ai_providers.base import BaseAIProvider, AIResponse


class AnthropicProvider(BaseAIProvider):
    """Anthropic API provider (Claude models)."""

    def __init__(
        self,
        api_key: str,
        default_model: str = "claude-3-5-sonnet-20241022",
        base_url: Optional[str] = None,
        timeout: int = 60,
    ):
        super().__init__(api_key=api_key, default_model=default_model, base_url=base_url)
        self.client = anthropic.AsyncAnthropic(
            api_key=api_key,
            base_url=base_url,
            timeout=timeout,
        )

    async def generate(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        model: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 2048,
        response_format: Optional[Dict[str, Any]] = None,
    ) -> AIResponse:
        """Generate text completion using Anthropic API."""
        start_time = time.time()
        model_name = model or self.default_model

        try:
            messages = [{"role": "user", "content": prompt}]

            # Build request parameters
            request_params = {
                "model": model_name,
                "max_tokens": max_tokens,
                "temperature": temperature,
                "messages": messages,
            }

            if system_prompt:
                request_params["system"] = system_prompt

            response = await self.client.messages.create(**request_params)

            latency_ms = int((time.time() - start_time) * 1000)

            # Extract text content from response
            content = ""
            if response.content:
                for block in response.content:
                    if block.type == "text":
                        content += block.text

            return AIResponse(
                content=content,
                model=response.model,
                provider="anthropic",
                prompt_tokens=response.usage.input_tokens if response.usage else 0,
                completion_tokens=response.usage.output_tokens if response.usage else 0,
                total_tokens=(response.usage.input_tokens + response.usage.output_tokens) if response.usage else 0,
                latency_ms=latency_ms,
                raw_response=response.model_dump() if hasattr(response, 'model_dump') else None,
            )
        except anthropic.RateLimitError as e:
            raise Exception(f"Anthropic rate limit exceeded: {str(e)}")
        except anthropic.AuthenticationError as e:
            raise Exception(f"Anthropic authentication failed: {str(e)}")
        except anthropic.APIError as e:
            raise Exception(f"Anthropic API error: {str(e)}")

    async def generate_stream(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        model: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 2048,
    ) -> AsyncGenerator[str, None]:
        """Stream text completion using Anthropic API."""
        model_name = model or self.default_model

        messages = [{"role": "user", "content": prompt}]

        stream = await self.client.messages.create(
            model=model_name,
            max_tokens=max_tokens,
            temperature=temperature,
            messages=messages,
            system=system_prompt if system_prompt else None,
            stream=True,
        )

        async for chunk in stream:
            if chunk.type == "content_block_delta" and chunk.delta.type == "text_delta":
                yield chunk.delta.text

    async def health_check(self) -> bool:
        """Check if Anthropic API is accessible."""
        try:
            # Try a simple request to check connectivity
            await self.client.messages.create(
                model=self.default_model,
                max_tokens=1,
                messages=[{"role": "user", "content": "ping"}],
            )
            return True
        except Exception:
            return False