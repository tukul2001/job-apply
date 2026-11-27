from sqlalchemy import Column, Integer, String, DateTime, JSON, ForeignKey
from sqlalchemy.sql import func

from app.core.database import Base


class BrowserSession(Base):
    """A Playwright-assisted application session.

    State machine (human-approval gate enforced by the service, not the UI):
      PENDING_APPROVAL -> APPROVED -> RUNNING ->
        FILLED_READY_FOR_HUMAN   (automation stops before submit; human submits)
        BLOCKED_EXTERNAL         (captcha/MFA/access restriction detected -> stop hard)
        FAILED                   (transient error; never retried automatically)
      CANCELLED / COMPLETED are user-driven terminal states.
    The one-time approval token is shown exactly once at approval; only its
    hash is stored.
    """

    __tablename__ = "browser_sessions"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    job_id = Column(Integer, ForeignKey("jobs.id"), index=True, nullable=False)
    application_id = Column(Integer, ForeignKey("applications.id"), index=True, nullable=True)
    url = Column(String, nullable=False)
    # PENDING_APPROVAL | APPROVED | RUNNING | FILLED_READY_FOR_HUMAN |
    # BLOCKED_EXTERNAL | FAILED | COMPLETED | CANCELLED
    status = Column(String, default="PENDING_APPROVAL")
    # sha256 of the one-time approval token; the token itself is returned once
    approval_token_hash = Column(String, nullable=True)
    approved_at = Column(DateTime(timezone=True), nullable=True)
    # [{ts, event, detail}] step log
    steps = Column(JSON, default=list)
    # marker that blocked execution ("captcha" | "mfa" | "access restriction" | ...)
    blocked_reason = Column(String, nullable=True)
    screenshot_path = Column(String, nullable=True)
    error = Column(String, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    started_at = Column(DateTime(timezone=True), nullable=True)
    finished_at = Column(DateTime(timezone=True), nullable=True)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
