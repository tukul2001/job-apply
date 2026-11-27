from datetime import datetime

from pydantic import BaseModel, Field, ConfigDict

from app.models.models import Job


class JobIn(BaseModel):
    title: str = Field(min_length=1)
    company: str | None = None
    location: str | None = None
    remote: bool = False
    description: str | None = None
    url: str | None = None
    salary_range: str | None = None
    source: str = "manual"
    external_id: str | None = None


class JobOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    external_id: str | None
    title: str
    company: str | None
    location: str | None
    remote: bool
    description: str | None
    url: str | None
    salary_range: str | None
    source: str
    raw_data: dict | None
    posted_at: datetime | None
    created_at: datetime
    updated_at: datetime | None


class IngestIn(BaseModel):
    source: str = "json_feed"
    url: str = ""
    limit: int = Field(50, ge=1, le=200)


class IngestResult(BaseModel):
    source: str
    total: int
    added: int
    updated: int
    skipped: int
