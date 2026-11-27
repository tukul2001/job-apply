from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.models import User
from app.schemas.application import ApplicationIn, ApplicationOut, BoardOut, StatusOut
from app.services.applications import service
from app.services.auth.service import get_current_user

router = APIRouter(prefix="/applications", tags=["applications"])


@router.get("/statuses", response_model=list[StatusOut])
def list_statuses(user: User = Depends(get_current_user)):
    """The ordered 13-status vocabulary, with terminal-state flags."""
    return service.list_statuses()


@router.post("/{job_id}", response_model=ApplicationOut, status_code=201)
def create_application(
    job_id: int,
    payload: ApplicationIn | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Create or update the user's application for a job (one per job)."""
    if payload is None:
        payload = ApplicationIn()
    return service.create_application(db, user.id, job_id, payload)


@router.get("", response_model=list[ApplicationOut])
def list_applications(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    status: str | None = Query(None),
    limit: int = Query(200, ge=1, le=1000),
    offset: int = Query(0, ge=0),
):
    """Table view of the user's applications, optionally filtered by status."""
    return service.list_applications(db, user.id, status, limit, offset)


@router.get("/board", response_model=BoardOut)
def kanban_board(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Kanban view: all 13 columns in canonical order, cards ordered by activity."""
    return service.kanban_board(db, user.id)


@router.get("/{application_id}", response_model=ApplicationOut)
def get_application(
    application_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return service.get_application(db, user.id, application_id)


@router.patch("/{application_id}", response_model=ApplicationOut)
def update_status(
    application_id: int,
    payload: ApplicationIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Move a card: new status and/or notes (kanban drag = this call)."""
    return service.update_status(db, user.id, application_id, payload)


@router.delete("/{application_id}", status_code=204)
def delete_application(
    application_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    service.delete_application(db, user.id, application_id)
