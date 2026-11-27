from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.models.browser import BrowserSession


class BrowserSessionIn(BaseModel):
    application_id: int
    url: str | None = None  # defaults to the job's URL


class ApproveIn(BaseModel):
    token: str


class BrowserSessionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    application_id: int | None
    job_id: int
    url: str
    status: str
    blocked_reason: str | None
    error: str | None
    steps: list[dict]
    created_at: datetime | None
    started_at: datetime | None
    finished_at: datetime | None


class BrowserSessionCreated(BrowserSessionOut):
    """Returned once at creation; carries the one-time approval token."""

    approval_token: str = ""


class ConfirmIn(BaseModel):
    """The human confirms they personally clicked submit on the live page."""

    confirmed_by_human: bool = True
