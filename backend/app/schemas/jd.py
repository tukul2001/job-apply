from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class JDAnalysisOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    job_id: int
    job_skills: list[str]
    required_years: float | None
    seniority: str
    education_required: str | None
    soft_skills: list[str]
    source: str
    notes: str | None
    created_at: datetime


class MatchIn(BaseModel):
    resume_id: int | None = None
    weights: dict[str, float] | None = Field(
        None,
        description="Optional weight overrides; keys: tech, experience, responsibility, role, location, education, other",
    )


class MatchOut(BaseModel):
    job_id: int
    resume_id: int | None
    score: float
    breakdown: dict
    weights: dict
    verdict: str
    jd_skills: list[str]
    jd_required_years: float | None
    jd_seniority: str


class MatchScoreOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    job_id: int
    resume_id: int | None
    score: float
    verdict: str
    created_at: datetime
