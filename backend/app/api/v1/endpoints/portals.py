"""API endpoints for Portal Skill System."""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.models import User
from app.models.portal import PortalSkill as DBPortalSkill
from app.schemas.portal import PortalSkillCreate, PortalSkillResponse
from app.services.auth.service import get_current_user
from app.services.portal_skill.registry import PortalSkillRegistry

router = APIRouter(prefix="/portals", tags=["portals"])


@router.post("", response_model=PortalSkillResponse, status_code=201)
def create_portal(
    payload: PortalSkillCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Create a new portal skill."""
    portal = DBPortalSkill(
        user_id=user.id,
        name=payload.name,
        description=payload.description,
        portal_type=payload.portal_type,
        config=payload.config or {},
        supports_search=payload.supports_search,
        supports_details=payload.supports_details,
        requires_auth=payload.requires_auth,
        is_active=payload.is_active,
        tags=payload.tags,
    )
    db.add(portal)
    db.commit()
    db.refresh(portal)
    return portal


@router.get("", response_model=list[PortalSkillResponse])
def list_portals(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    include_inactive: bool = Query(False),
):
    """List user's portal skills."""
    query = db.query(DBPortalSkill).filter(DBPortalSkill.user_id == user.id)
    if not include_inactive:
        query = query.filter(DBPortalSkill.is_active == True)
    return query.order_by(DBPortalSkill.created_at.desc()).all()


@router.get("/{portal_id}", response_model=PortalSkillResponse)
def get_portal(
    portal_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Get a specific portal skill."""
    portal = db.query(DBPortalSkill).filter(
        DBPortalSkill.id == portal_id,
        DBPortalSkill.user_id == user.id,
    ).first()
    if not portal:
        raise HTTPException(status_code=404, detail="Portal skill not found")
    return portal


@router.patch("/{portal_id}", response_model=PortalSkillResponse)
def update_portal(
    portal_id: int,
    payload: PortalSkillCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Update a portal skill."""
    portal = db.query(DBPortalSkill).filter(
        DBPortalSkill.id == portal_id,
        DBPortalSkill.user_id == user.id,
    ).first()
    if not portal:
        raise HTTPException(status_code=404, detail="Portal skill not found")

    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(portal, field, value)

    db.commit()
    db.refresh(portal)
    return portal


@router.delete("/{portal_id}", status_code=204)
def delete_portal(
    portal_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Delete a portal skill."""
    portal = db.query(DBPortalSkill).filter(
        DBPortalSkill.id == portal_id,
        DBPortalSkill.user_id == user.id,
    ).first()
    if not portal:
        raise HTTPException(status_code=404, detail="Portal skill not found")
    db.delete(portal)
    db.commit()
    return None


@router.get("/registry")
def list_registered_skills():
    """List all registered portal skill types."""
    import asyncio
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)

    registry = loop.run_until_complete(PortalSkillRegistry.get_instance())
    return {"skills": registry.list_skills()}