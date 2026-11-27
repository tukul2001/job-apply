import pytest
from app.services.ai.llm import LLMTask, Result
from app.services.ai.registry import build_default_registry
from app.services.ai.service import AIService

def test_service_fallback_when_no_provider_configured():
    service = AIService(registry=build_default_registry())
    # Given no AI keys are provided in .env, AIService fallback should run without error
    result = service.run(
        LLMTask.CHAT,
        prompt="Hello",
        fallback=lambda: "Deterministic local answer",
    )
    assert isinstance(result, Result)
    assert result.value == "Deterministic local answer"
    assert result.source == "deterministic"
    assert result.llm_used is False
