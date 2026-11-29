"""API endpoints for Template Registry."""
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.models import User
from app.models.template import TemplateRegistry as DBTemplate
from app.schemas.template import TemplateCreate, TemplateResponse, TemplateUpdate
from app.services.auth.service import get_current_user

router = APIRouter(prefix="/templates", tags=["templates"])


@router.post("", response_model=TemplateResponse, status_code=201)
def create_template(
    payload: TemplateCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Create a new template."""
    template = DBTemplate(
        user_id=user.id,
        name=payload.name,
        template_type=payload.template_type,
        content_format=payload.content_format,
        content=payload.content,
        description=payload.description,
        supported_variables=payload.supported_variables,
    )
    db.add(template)
    db.commit()
    db.refresh(template)
    return template


@router.get("", response_model=list[TemplateResponse])
def list_templates(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    template_type: Optional[str] = Query(None),
):
    """List user's templates."""
    query = db.query(DBTemplate).filter(
        DBTemplate.user_id == user.id,
        DBTemplate.is_active == True,
    )
    if template_type:
        query = query.filter(DBTemplate.template_type == template_type)
    return query.order_by(DBTemplate.created_at.desc()).all()


@router.get("/defaults")
def get_default_templates():
    """Get built-in default templates."""
    from app.services.template_registry.service import TemplateRegistryService

    # Create a minimal DB session for the service
    mock_db = None  # Not needed for defaults
    service = TemplateRegistryService.__new__(TemplateRegistryService)
    service.db = mock_db
    return service.get_default_templates()


@router.get("/{template_id}", response_model=TemplateResponse)
def get_template(
    template_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Get a specific template."""
    template = db.query(DBTemplate).filter(
        DBTemplate.id == template_id,
        DBTemplate.user_id == user.id,
        DBTemplate.is_active == True,
    ).first()
    if not template:
        raise HTTPException(status_code=404, detail="Template not found")
    return template


@router.patch("/{template_id}", response_model=TemplateResponse)
def update_template(
    template_id: int,
    payload: TemplateUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Update a template."""
    template = db.query(DBTemplate).filter(
        DBTemplate.id == template_id,
        DBTemplate.user_id == user.id,
    ).first()
    if not template:
        raise HTTPException(status_code=404, detail="Template not found")

    for field, value in payload.model_dump(exclude_unset=True).items():
        if value is not None:
            setattr(template, field, value)

    db.commit()
    db.refresh(template)
    return template


@router.delete("/{template_id}", status_code=204)
def delete_template(
    template_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Delete a template (soft delete)."""
    template = db.query(DBTemplate).filter(
        DBTemplate.id == template_id,
        DBTemplate.user_id == user.id,
    ).first()
    if not template:
        raise HTTPException(status_code=404, detail="Template not found")
    template.is_active = False
    db.commit()
    return None