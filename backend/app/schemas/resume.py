from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class ResumeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    filename: str
    status: str
    is_active: bool
    parsed_skills: list[str] | None
    version_count: int = 0
    created_at: datetime | None
    updated_at: datetime | None


class ResumeParsedOut(BaseModel):
    text_preview: str
    sections: dict[str, str]
    skills: list[str]
    parser: str


class ResumeVersionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    version: int
    note: str | None
    content_preview: str
    created_at: datetime | None


class ResumeVersionCreate(BaseModel):
    content_text: str | None = None
    content_json: dict[str, Any] | None = None
    note: str | None = None
