"""Browser automation sessions: create -> approve (one-time token) -> run ->
human submits -> confirm.

The gate is enforced in code: `run_session` refuses anything that is not in
APPROVED (or FAILED-for-rerun) state, and the automation engine itself never
clicks submit and never bypasses a blocker.
"""
from __future__ import annotations

import hashlib
import secrets
from datetime import datetime, timezone

from fastapi import HTTPException
from sqlalchemy.orm import Session as DbSession

from app.models.browser import BrowserSession
from app.models.models import Application, CandidateProfile, Job, User
from app.services.browser import automation
from app.services.storage.service import read_file, safe_upload

APPROVABLE = {"APPROVED", "FAILED"}  # FAILED may be re-run under the same approval


def _own_application(db: DbSession, user_id: int, application_id: int) -> Application:
    app = db.query(Application).filter(
        Application.id == application_id, Application.user_id == user_id
    ).first()
    if app is None:
        raise HTTPException(status_code=404, detail="Application not found")
    return app


def _own_session(db: DbSession, user_id: int, session_id: int) -> BrowserSession:
    s = db.query(BrowserSession).filter(
        BrowserSession.id == session_id, BrowserSession.user_id == user_id
    ).first()
    if s is None:
        raise HTTPException(status_code=404, detail="Browser session not found")
    return s


def create_session(db: DbSession, user_id: int, application_id: int, url: str | None = None) -> tuple[BrowserSession, str]:
    app = _own_application(db, user_id, application_id)
    job = db.get(Job, app.job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")
    if job.user_id is not None and job.user_id != user_id:
        raise HTTPException(status_code=404, detail="Job not found")

    target_url = url or job.url
    if not target_url:
        raise HTTPException(status_code=422, detail="No application URL available; pass url explicitly")

    token = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(token.encode()).hexdigest()
    session = BrowserSession(
        user_id=user_id,
        job_id=job.id,
        application_id=application_id,
        url=target_url,
        status="PENDING_APPROVAL",
        approval_token_hash=token_hash,
        steps=[],
    )
    db.add(session)
    db.commit()
    db.refresh(session)
    return session, token


def approve_session(db: DbSession, user_id: int, session_id: int, token: str) -> BrowserSession:
    s = _own_session(db, user_id, session_id)
    if s.status != "PENDING_APPROVAL":
        raise HTTPException(status_code=409, detail=f"Session is {s.status}, not pending approval")
    if hashlib.sha256(token.encode()).hexdigest() != (s.approval_token_hash or ""):
        raise HTTPException(status_code=403, detail="Invalid approval token")
    s.status = "APPROVED"
    s.approved_at = datetime.now(timezone.utc)
    s.steps = (s.steps or []) + [{"ts": _ts(), "event": "approved", "detail": "one-time token verified"}]
    db.add(s)
    db.commit()
    db.refresh(s)
    return s


def _ts() -> str:
    return datetime.now(timezone.utc).isoformat()


def _facts_for(user: User, profile: CandidateProfile | None) -> dict:
    """Only facts the candidate actually stored; missing => never filled."""
    return {
        "name": user.full_name or user.email.split("@")[0],
        "email": user.email,
        "skills": profile.skills if profile else [],
        "summary": profile.summary if profile else None,
        "education_level": profile.education_level if profile else None,
        "location": profile.location_preference if profile else None,
        "remote_preference": profile.remote_preference if profile else None,
    }


def run_session(db: DbSession, user_id: int, session_id: int) -> BrowserSession:
    s = _own_session(db, user_id, session_id)
    if s.status not in APPROVABLE:
        raise HTTPException(
            status_code=409,
            detail=f"Session is {s.status}; only APPROVED (or FAILED, for a re-run) can execute",
        )

    user = db.get(User, user_id)
    profile = (
        db.query(CandidateProfile).filter(CandidateProfile.user_id == user_id).first()
    )
    s.status = "RUNNING"
    s.started_at = datetime.now(timezone.utc)
    s.steps = (s.steps or []) + [{"ts": _ts(), "event": "started", "detail": s.url}]
    s.error = None
    s.blocked_reason = None
    db.add(s)
    db.commit()

    result = automation.run(s.url, _facts_for(user, profile))

    s.status = result["status"]
    s.blocked_reason = result["blocked_reason"]
    s.error = result["error"]
    s.steps = s.steps + result["steps"]
    s.finished_at = datetime.now(timezone.utc)
    if result.get("screenshot_bytes"):
        rel, _ = safe_upload(user_id, result["screenshot_bytes"], f"session-{s.id}.png")
        s.screenshot_path = rel
    db.add(s)
    db.commit()
    db.refresh(s)
    return s


def mark_submitted(db: DbSession, user_id: int, session_id: int) -> BrowserSession:
    """The human confirms they clicked submit themselves. Flips the
    application to APPLIED — the only way automation ever advances a card."""
    s = _own_session(db, user_id, session_id)
    if s.status != "FILLED_READY_FOR_HUMAN":
        raise HTTPException(status_code=409, detail=f"Session is {s.status}, not ready for human submit")
    app = _own_application(db, user_id, s.application_id)
    app.status = "APPLIED"
    app.applied_at = datetime.now(timezone.utc)
    s.status = "COMPLETED"
    s.steps = (s.steps or []) + [{"ts": _ts(), "event": "human-submitted", "detail": "confirmed by user"}]
    db.add(s)
    db.add(app)
    db.commit()
    db.refresh(s)
    return s


def cancel_session(db: DbSession, user_id: int, session_id: int) -> BrowserSession:
    s = _own_session(db, user_id, session_id)
    if s.status in {"COMPLETED", "CANCELLED"}:
        raise HTTPException(status_code=409, detail=f"Session already {s.status}")
    s.status = "CANCELLED"
    s.steps = (s.steps or []) + [{"ts": _ts(), "event": "cancelled", "detail": "user cancelled"}]
    db.add(s)
    db.commit()
    db.refresh(s)
    return s


def list_sessions(db: DbSession, user_id: int) -> list[BrowserSession]:
    return db.query(BrowserSession).filter(BrowserSession.user_id == user_id).order_by(BrowserSession.created_at.desc()).all()


def get_session(db: DbSession, user_id: int, session_id: int) -> BrowserSession:
    return _own_session(db, user_id, session_id)


def get_screenshot(db: DbSession, user_id: int, session_id: int) -> bytes:
    s = _own_session(db, user_id, session_id)
    if not s.screenshot_path:
        raise HTTPException(status_code=404, detail="No screenshot captured")
    try:
        return read_file(user_id, s.screenshot_path)
    except (ValueError, OSError):
        raise HTTPException(status_code=404, detail="Screenshot unavailable")
