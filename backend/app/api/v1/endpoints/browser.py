from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.models import User
from app.schemas.browser import ApproveIn, BrowserSessionCreated, BrowserSessionIn, BrowserSessionOut, ConfirmIn
from app.services.auth.service import get_current_user
from app.services.browser import service

router = APIRouter(prefix="/browser", tags=["browser"])


@router.post("/sessions", response_model=BrowserSessionCreated, status_code=201)
def create_session(
    payload: BrowserSessionIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Prepare a fill-only automation run for one application.

    Returns a one-time approval token — shown exactly once. The run will not
    execute until this user approves with it. Automation never submits: it
    fills the form from the candidate's own profile and stops for a human."""
    session, token = service.create_session(db, user.id, payload.application_id, payload.url)
    out = BrowserSessionCreated.model_validate(session)
    out.approval_token = token
    return out


@router.post("/sessions/{session_id}/approve", response_model=BrowserSessionOut)
def approve_session(
    session_id: int,
    payload: ApproveIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Consume the one-time token to move the session to APPROVED."""
    return service.approve_session(db, user.id, session_id, payload.token)


@router.post("/sessions/{session_id}/run", response_model=BrowserSessionOut)
def run_session(
    session_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Execute the fill-only run. Requires prior approval. Stops at
    FILLED_READY_FOR_HUMAN or BLOCKED_EXTERNAL (captcha/MFA/login wall)."""
    return service.run_session(db, user.id, session_id)


@router.post("/sessions/{session_id}/confirm", response_model=BrowserSessionOut)
def confirm_submission(
    session_id: int,
    payload: ConfirmIn | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Human confirms they personally clicked submit -> application becomes APPLIED.

    An explicit confirmed_by_human=false is refused: this endpoint exists only
    to record a real human action."""
    if payload is not None and not payload.confirmed_by_human:
        raise HTTPException(status_code=400, detail="Confirmation requires a human who actually submitted the application")
    return service.mark_submitted(db, user.id, session_id)


@router.post("/sessions/{session_id}/cancel", response_model=BrowserSessionOut)
def cancel_session(
    session_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return service.cancel_session(db, user.id, session_id)


@router.get("/sessions", response_model=list[BrowserSessionOut])
def list_sessions(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return service.list_sessions(db, user.id)


@router.get("/sessions/{session_id}", response_model=BrowserSessionOut)
def get_session(
    session_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return service.get_session(db, user.id, session_id)


@router.get("/sessions/{session_id}/screenshot")
def get_screenshot(
    session_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return Response(service.get_screenshot(db, user.id, session_id), media_type="image/png")
