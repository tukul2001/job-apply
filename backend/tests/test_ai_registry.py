import pytest
from app.services.ai.registry import build_default_registry
from app.services.ai.llm import LLMProviderStatus

def test_registry_initialization():
    registry = build_default_registry()
    assert len(registry.names) >= 5
    assert "openai" in registry.names
    assert "anthropic" in registry.names
    assert "gemini" in registry.names
    assert "ollama" in registry.names
    assert "openai_compatible" in registry.names

def test_registry_health_defaults():
    registry = build_default_registry()
    health_reports = registry.health()
    for report in health_reports:
        # By default, without .env, they should be NOT_CONFIGURED or ONLINE (if local defaults allow)
        assert report.status in [LLMProviderStatus.NOT_CONFIGURED, LLMProviderStatus.ONLINE]
