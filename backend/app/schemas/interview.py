from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class InterviewSessionIn(BaseModel):
    job_id: int | None = None
    topic: str | None = Field(default=None, max_length=200)
    count: int = Field(default=6, ge=1, le=20)
    use_llm: bool = True


class InterviewQuestion(BaseModel):
    id: int
    question: str
    focus: str = "mixed"  # technical | behavioral | mixed
    skill: str | None = None
    user_answer: str | None = None
    feedback: str | None = None
    feedback_source: str | None = None
    feedback_source: str | None = None


class InterviewSessionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    job_id: int | None
    topic: str | None
    mode: str
    questions: list[InterviewQuestion] = []
    source: str
    summary: str | None
    score: float | None
    status: str
    created_at: datetime | None = None
    updated_at: datetime | None = None


class AnswerIn(BaseModel):
    answer: str = Field(min_length=1, max_length=8000)
    use_llm: bool = True


class CompleteIn(BaseModel):
    score: float | None = Field(default=None, ge=0, le=100)
