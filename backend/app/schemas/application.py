from datetime import datetime

from pydantic import BaseModel, ConfigDict


class ApplicationIn(BaseModel):
    status: str | None = None
    notes: str | None = None
    applied_at: datetime | None = None


class ApplicationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    job_id: int
    status: str
    notes: str | None
    applied_at: datetime | None
    updated_at: datetime | None


class StatusOut(BaseModel):
    name: str
    terminal: bool


class BoardOut(BaseModel):
    """Kanban view: all 13 columns always present (empty ones included)."""

    columns: dict[str, list[ApplicationOut]]
    statuses: list[StatusOut]
    total: int
