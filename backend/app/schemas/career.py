from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.models.career import CoverLetter
from app.models.resume import ResumeVersion


class TailoredResumeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    resume_id: int
    version: int
    content_text: str | None
    note: str | None
    created_at: datetime

    source: str = "deterministic"
    job_id: int | None = None


class CoverLetterIn(BaseModel):
    use_llm: bool = True


class CoverLetterOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    job_id: int
    resume_id: int | None
    body: str
    source: str
    notes: str | None
    created_at: datetime


class TailorIn(BaseModel):
    use_llm: bool = True
