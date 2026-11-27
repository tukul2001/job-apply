"""AI settings service: provider status, per-provider config, task routing.

Secrets never enter the database. The DB stores only non-secret preferences
(enabled flag, preferred model, task->provider routing). Credentials come
from environment variables / `.env`, and are surfaced to the UI only as
configured/not-configured.
"""
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.ai_settings import AIProviderSetting, AITaskRouting
from app.schemas.ai_settings import ProviderSettingIn, RoutingIn
from app.services.ai.llm import LLMTask
from app.services.ai.registry import ProviderRegistry


def providers_status(registry: ProviderRegistry, db: Session) -> list[dict]:
    """Merge registry health with locally-stored config for the Settings UI."""
    enabled_by_name = {
        p.provider_name: bool(p.enabled)
        for p in db.query(AIProviderSetting).all()
    }
    routing = {
        r.task: r.provider_name for r in db.query(AITaskRouting).all() if r.provider_name
    }
    out = []
    for health in registry.health():
        p = registry.get(health.provider)
        out.append(
            {
                "name": health.provider,
                "status": health.status.value,
                "detail": health.detail,
                "capabilities": sorted(c.value for c in health.capabilities),
                "configured": p.is_configured if p else False,
                "enabled": enabled_by_name.get(health.provider, True),
                "default_model": p.default_model if p else None,
                "preferred_model": _preferred(db, health.provider),
                "routing": routing,
            }
        )
    return out


def _preferred(db: Session, provider: str) -> str | None:
    row = db.query(AIProviderSetting).filter(AIProviderSetting.provider_name == provider).first()
    return row.preferred_model if row else None


def update_provider(db: Session, provider: str, payload: ProviderSettingIn) -> dict:
    row = db.query(AIProviderSetting).filter(AIProviderSetting.provider_name == provider).first()
    if row is None:
        row = AIProviderSetting(provider_name=provider)
        db.add(row)
    if payload.enabled is not None:
        row.enabled = int(payload.enabled)
    if payload.preferred_model is not None:
        row.preferred_model = payload.preferred_model
    db.commit()
    return {"provider": provider, "enabled": bool(row.enabled), "preferred_model": row.preferred_model}


def set_routing(db: Session, payload: RoutingIn) -> dict:
    if payload.provider_name is not None:
        valid_tasks = [t.value for t in LLMTask]
        if payload.task not in valid_tasks:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unknown task. Valid: {valid_tasks}",
            )
    row = db.query(AITaskRouting).filter(AITaskRouting.task == payload.task).first()
    if row is None:
        row = AITaskRouting(task=payload.task)
        db.add(row)
    row.provider_name = payload.provider_name
    db.commit()
    return {"task": payload.task, "provider_name": payload.provider_name}


def task_routing_map(db: Session) -> dict[str, str | None]:
    """task -> provider (None = auto). Used by AIService.route()."""
    return {r.task: r.provider_name for r in db.query(AITaskRouting).all()}
