from fastapi import APIRouter
from app.services.ai.registry import build_default_registry

api_router = APIRouter()

@api_router.get("/health")
def health_check():
    return {"status": "healthy"}

@api_router.get("/ai/providers")
def list_ai_providers():
    registry = build_default_registry()
    return [p.model_dump() for p in registry.health()]
