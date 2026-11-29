"""Mock AI providers for testing."""
from typing import Optional, Dict, Any, AsyncGenerator
from app.services.ai_providers.base import BaseAIProvider, AIResponse


class MockAIProvider(BaseAIProvider):
    """Mock AI provider that returns deterministic responses for testing."""

    def __init__(
        self,
        default_model: str = "mock-model",
        response_map: Optional[Dict[str, str]] = None,
        should_fail: bool = False,
        fail_with: Optional[Exception] = None,
    ):
        super().__init__(default_model=default_model)
        self.response_map = response_map or {}
        self.should_fail = should_fail
        self.fail_with = fail_with or Exception("Mock provider configured to fail")
        self.call_count = 0
        self.last_request: Optional[Dict[str, Any]] = None

    async def generate(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        model: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 2048,
        response_format: Optional[Dict[str, Any]] = None,
    ) -> AIResponse:
        """Return a mock response."""
        self.call_count += 1
        self.last_request = {
            "prompt": prompt,
            "system_prompt": system_prompt,
            "model": model,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "response_format": response_format,
        }

        if self.should_fail:
            raise self.fail_with

        # Check for exact prompt match
        if prompt in self.response_map:
            content = self.response_map[prompt]
        else:
            # Generate deterministic response based on prompt
            content = self._generate_deterministic_response(prompt)

        return AIResponse(
            content=content,
            model=model or self.default_model,
            provider="mock",
            prompt_tokens=len(prompt.split()),
            completion_tokens=len(content.split()),
            total_tokens=len(prompt.split()) + len(content.split()),
            latency_ms=10,
            raw_response={"mock": True, "call_count": self.call_count},
        )

    def _generate_deterministic_response(self, prompt: str) -> str:
        """Generate deterministic mock response based on prompt content."""
        prompt_lower = prompt.lower()

        if "cover letter" in prompt_lower:
            return "Dear Hiring Manager,\n\nI am writing to express my interest in the position. With my experience in software development, I believe I would be a great fit.\n\nSincerely,\nTest User"

        if "resume" in prompt_lower and "tailor" in prompt_lower:
            return '{"skills": ["Python", "FastAPI", "PostgreSQL", "React", "TypeScript"], "experience_highlights": ["Built scalable APIs", "Led team of 5"], "match_score": 85}'

        if "job" in prompt_lower and "analy" in prompt_lower:
            return '{"required_skills": ["Python", "SQL", "AWS"], "preferred_skills": ["Docker", "Kubernetes"], "experience_years": 3, "key_responsibilities": ["Develop APIs", "Maintain databases"]}'

        if "interview" in prompt_lower:
            return "Here are 5 technical interview questions for a software engineer role:\n1. Explain the difference between SQL and NoSQL databases.\n2. How would you optimize a slow API endpoint?\n3. What is your experience with CI/CD pipelines?\n4. Describe a challenging bug you fixed.\n5. How do you approach code reviews?"

        if "career" in prompt_lower or "advice" in prompt_lower:
            return "Based on your background, I recommend focusing on cloud-native technologies and system design. Consider getting AWS certification and contributing to open source projects."

        # Default response
        return f"Mock response for: {prompt[:50]}..."

    async def generate_stream(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        model: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 2048,
    ) -> AsyncGenerator[str, None]:
        """Stream mock response word by word."""
        response = await self.generate(prompt, system_prompt, model, temperature, max_tokens)
        words = response.content.split()
        for word in words:
            yield word + " "

    async def health_check(self) -> bool:
        """Mock health check always returns True unless should_fail."""
        return not self.should_fail


class FailingAIProvider(MockAIProvider):
    """Mock provider that always fails."""

    def __init__(self, default_model: str = "failing-model", error_message: str = "Simulated failure"):
        super().__init__(
            default_model=default_model,
            should_fail=True,
            fail_with=Exception(error_message),
        )


class SlowAIProvider(MockAIProvider):
    """Mock provider with configurable delay."""

    def __init__(
        self,
        default_model: str = "slow-model",
        delay_seconds: float = 2.0,
        response_map: Optional[Dict[str, str]] = None,
    ):
        super().__init__(default_model=default_model, response_map=response_map)
        self.delay_seconds = delay_seconds

    async def generate(self, *args, **kwargs) -> AIResponse:
        import asyncio
        await asyncio.sleep(self.delay_seconds)
        return await super().generate(*args, **kwargs)