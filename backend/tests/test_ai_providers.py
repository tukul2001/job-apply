"""Tests for AI Provider Abstraction Layer."""
import pytest
from app.services.ai_providers import (
    AIProviderFactory, ProviderType, get_factory, initialize_providers,
    AIResponse
)
from tests.mocks.ai_providers import MockAIProvider, FailingAIProvider


class TestAIProviderFactory:
    """Test the AI Provider Factory."""

    def test_factory_creation(self):
        """Test factory can be created."""
        factory = AIProviderFactory()
        assert factory is not None
        assert factory.get_provider() is None

    def test_register_provider(self):
        """Test registering providers."""
        factory = AIProviderFactory()
        mock_provider = MockAIProvider()

        factory.register_provider(ProviderType.LOCAL, mock_provider, is_default=True)
        assert factory.get_provider(ProviderType.LOCAL) is mock_provider
        assert factory.get_provider() is mock_provider

    def test_get_all_providers(self):
        """Test getting all registered providers."""
        factory = AIProviderFactory()
        mock1 = MockAIProvider(default_model="model1")
        mock2 = MockAIProvider(default_model="model2")

        factory.register_provider(ProviderType.OPENAI, mock1)
        factory.register_provider(ProviderType.ANTHROPIC, mock2)

        all_providers = factory.get_all_providers()
        assert len(all_providers) == 2
        assert ProviderType.OPENAI in all_providers
        assert ProviderType.ANTHROPIC in all_providers

    @pytest.mark.asyncio
    async def test_generate_with_mock_provider(self):
        """Test generating text with mock provider."""
        factory = AIProviderFactory()
        mock_provider = MockAIProvider(response_map={
            "test prompt": "mock response"
        })

        factory.register_provider(ProviderType.LOCAL, mock_provider, is_default=True)

        response = await factory.generate("test prompt")
        assert response.content == "mock response"
        assert response.provider == "mock"
        assert response.model == "mock-model"

    @pytest.mark.asyncio
    async def test_generate_with_fallback(self):
        """Test fallback to next provider when primary fails."""
        factory = AIProviderFactory()
        failing = FailingAIProvider()
        working = MockAIProvider(response_map={"test": "fallback response"})

        factory.register_provider(ProviderType.OPENAI, failing, is_default=True)
        factory.register_provider(ProviderType.LOCAL, working)

        response = await factory.generate("test")
        assert response.content == "fallback response"
        assert response.provider == "mock"

    @pytest.mark.asyncio
    async def test_generate_all_fail(self):
        """Test error when all providers fail."""
        factory = AIProviderFactory()
        failing1 = FailingAIProvider(error_message="Error 1")
        failing2 = FailingAIProvider(error_message="Error 2")

        factory.register_provider(ProviderType.OPENAI, failing1, is_default=True)
        factory.register_provider(ProviderType.LOCAL, failing2)

        with pytest.raises(Exception) as exc_info:
            await factory.generate("test")
        assert "All AI providers failed" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_health_check_all(self):
        """Test health checking all providers."""
        factory = AIProviderFactory()
        healthy = MockAIProvider()
        unhealthy = FailingAIProvider()

        factory.register_provider(ProviderType.OPENAI, healthy)
        factory.register_provider(ProviderType.LOCAL, unhealthy)

        results = await factory.health_check_all()
        assert results[ProviderType.OPENAI] is True
        assert results[ProviderType.LOCAL] is False


class TestMockAIProvider:
    """Test the Mock AI Provider."""

    @pytest.mark.asyncio
    async def test_deterministic_responses(self):
        """Test mock provider returns deterministic responses."""
        provider = MockAIProvider()

        # Cover letter prompt
        response = await provider.generate("Write a cover letter for a job")
        assert "cover letter" in response.content.lower() or "hiring manager" in response.content.lower()

        # Resume tailoring prompt
        response = await provider.generate("Tailor my resume for this job")
        assert "skills" in response.content.lower() or "experience" in response.content.lower()

        # Job analysis prompt
        response = await provider.generate("Analyze this job description")
        assert "required_skills" in response.content or "experience" in response.content

    @pytest.mark.asyncio
    async def test_custom_response_map(self):
        """Test custom response mapping."""
        provider = MockAIProvider(response_map={
            "specific prompt": "specific response"
        })

        response = await provider.generate("specific prompt")
        assert response.content == "specific response"

    @pytest.mark.asyncio
    async def test_streaming(self):
        """Test streaming response."""
        provider = MockAIProvider()

        chunks = []
        async for chunk in provider.generate_stream("test prompt"):
            chunks.append(chunk)

        assert len(chunks) > 0
        full_response = "".join(chunks)
        assert "Mock response" in full_response

    @pytest.mark.asyncio
    async def test_health_check(self):
        """Test health check."""
        provider = MockAIProvider()
        assert await provider.health_check() is True

        failing = FailingAIProvider()
        assert await failing.health_check() is False


class TestAIProviderInitialization:
    """Test the initialize_providers function."""

    def test_initialize_with_no_keys(self):
        """Test initialization with no API keys uses local only."""
        import asyncio

        async def test():
            factory = await initialize_providers(
                openai_api_key=None,
                anthropic_api_key=None,
                default_provider="local",
            )
            providers = factory.get_all_providers()
            assert ProviderType.LOCAL in providers
            assert ProviderType.OPENAI not in providers
            assert ProviderType.ANTHROPIC not in providers

        asyncio.run(test())

    def test_initialize_with_openai_key(self):
        """Test initialization with OpenAI key."""
        import asyncio

        async def test():
            factory = await initialize_providers(
                openai_api_key="test-key",
                anthropic_api_key=None,
                default_provider="openai",
            )
            providers = factory.get_all_providers()
            assert ProviderType.OPENAI in providers
            assert ProviderType.LOCAL in providers
            assert factory.get_provider(ProviderType.OPENAI) is not None

        asyncio.run(test())

    def test_initialize_with_all_keys(self):
        """Test initialization with all API keys."""
        import asyncio

        async def test():
            factory = await initialize_providers(
                openai_api_key="openai-key",
                anthropic_api_key="anthropic-key",
                default_provider="openai",
            )
            providers = factory.get_all_providers()
            assert len(providers) == 3
            assert ProviderType.OPENAI in providers
            assert ProviderType.ANTHROPIC in providers
            assert ProviderType.LOCAL in providers

        asyncio.run(test())


class TestAIResponse:
    """Test the AIResponse data class."""

    def test_ai_response_creation(self):
        """Test creating AIResponse."""
        response = AIResponse(
            content="Test response",
            model="test-model",
            provider="test-provider",
            prompt_tokens=10,
            completion_tokens=20,
            total_tokens=30,
            latency_ms=100,
        )

        assert response.content == "Test response"
        assert response.model == "test-model"
        assert response.provider == "test-provider"
        assert response.prompt_tokens == 10
        assert response.completion_tokens == 20
        assert response.total_tokens == 30
        assert response.latency_ms == 100