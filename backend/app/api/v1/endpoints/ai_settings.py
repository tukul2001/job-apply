from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.schemas.ai_settings import ProviderSettingIn, RoutingIn
from app.services.ai import settings_service
from app.services.ai.registry import build_default_registry
from app.services.auth.service import get_current_user
from app.models.models import User

router = APIRouter(prefix="/ai", tags=["ai"])


def _registry() -> "ProviderRegistry":
    return build_default_registry()


@router.get("/providers")
def list_providers(db: Session = Depends(get_db)):
    """Provider health + local config, for the AI Settings UI."""
    return settings_service.providers_status(_registry(), db)


@router.put("/providers/{provider}")
def update_provider(
    provider: str,
    payload: ProviderSettingIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if provider not in _registry().names:
        from fastapi import HTTPException

        raise HTTPException(status_code=404, detail="Unknown provider")
    return settings_service.update_provider(db, provider, payload)


@router.put("/routing")
def set_routing(
    payload: RoutingIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    result = settings_service.set_routing(db, payload)
    # Refresh the global service so the new routing takes effect immediately.
    from app.services.ai.service import ai_service

    ai_service.set_routing(settings_service.task_routing_map(db))
    return result


@router.get("/routing")
def get_routing(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return settings_service.task_routing_map(db)
