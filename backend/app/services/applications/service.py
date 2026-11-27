"""Application tracking: 13 statuses, CRUD + kanban/board views.

Rules:
- One application per (user, job); re-applying updates status/notes instead of
  creating duplicates.
- Statuses must come from the 13-status vocabulary; terminal states
  (HIRED/REJECTED/WITHDRAWN) are advisory UI metadata, not a DB constraint —
  a deliberate re-open back to INTERESTED/APPLIED is allowed.
- Kanban view returns all 13 columns with their cards, so the frontend can
  render an empty board.
"""
from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models.models import Application, Job
from app.schemas.application import ApplicationIn
from app.services.applications.statuses import STATUSES, is_valid


def _own_job(db: Session, user_id: int, job_id: int) -> Job:
    job = db.get(Job, job_id)
    if job is None or (job.user_id is not None and job.user_id != user_id):
        raise HTTPException(status_code=404, detail="Job not found")
    return job


def list_statuses() -> list[dict]:
    """Ordered status metadata for the UI (kanban columns, filters)."""
    from app.services.applications.statuses import TERMINAL

    return [{"name": s, "terminal": s in TERMINAL} for s in STATUSES]


def create_application(db: Session, user_id: int, job_id: int, payload: ApplicationIn) -> Application:
    _own_job(db, user_id, job_id)
    status = payload.status or "INTERESTED"
    if not is_valid(status):
        raise HTTPException(status_code=422, detail=f"Invalid status: {status}")

    existing = (
        db.query(Application)
        .filter(Application.user_id == user_id, Application.job_id == job_id)
        .first()
    )
    if existing:
        existing.status = status
        if payload.notes is not None:
            existing.notes = payload.notes
        db.add(existing)
        db.commit()
        db.refresh(existing)
        return existing

    app = Application(user_id=user_id, job_id=job_id, status=status)
    if payload.notes is not None:
        app.notes = payload.notes
    if payload.applied_at is not None:
        app.applied_at = payload.applied_at
    db.add(app)
    db.commit()
    db.refresh(app)
    return app


def list_applications(
    db: Session, user_id: int, status: str | None = None, limit: int = 200, offset: int = 0
) -> list[Application]:
    q = db.query(Application).filter(Application.user_id == user_id)
    if status:
        if not is_valid(status):
            raise HTTPException(status_code=422, detail=f"Invalid status: {status}")
        q = q.filter(Application.status == status)
    return q.order_by(Application.updated_at.desc().nulls_last()).limit(limit).offset(offset).all()


def get_application(db: Session, user_id: int, application_id: int) -> Application:
    app = db.query(Application).filter(
        Application.id == application_id, Application.user_id == user_id
    ).first()
    if app is None:
        raise HTTPException(status_code=404, detail="Application not found")
    return app


def update_status(db: Session, user_id: int, application_id: int, payload: ApplicationIn) -> Application:
    app = get_application(db, user_id, application_id)
    if payload.status and not is_valid(payload.status):
        raise HTTPException(status_code=422, detail=f"Invalid status: {payload.status}")
    if payload.status:
        app.status = payload.status
    if payload.notes is not None:
        app.notes = payload.notes
    if payload.applied_at is not None:
        app.applied_at = payload.applied_at
    db.add(app)
    db.commit()
    db.refresh(app)
    return app


def delete_application(db: Session, user_id: int, application_id: int) -> None:
    app = get_application(db, user_id, application_id)
    db.delete(app)
    db.commit()


def kanban_board(db: Session, user_id: int) -> dict:
    """Board view: every status (canonical order) -> its applications, so the
    frontend always renders all 13 columns including empty ones."""
    rows = db.query(Application).filter(Application.user_id == user_id).all()
    board: dict[str, list[Application]] = {s: [] for s in STATUSES}
    for a in rows:
        board[a.status].append(a)
    for column in board.values():
        column.sort(key=lambda a: (a.updated_at is None, a.updated_at, a.id))
    return {"columns": board, "statuses": list_statuses(), "total": len(rows)}
