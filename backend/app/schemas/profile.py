from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class CandidateProfileIn(BaseModel):
    summary: str | None = None
    skills: list[str] = Field(default_factory=list)
    experience_years: float | None = None
    education_level: str | None = None  # none / bachelor / master / phd
    location_preference: str | None = None
    remote_preference: bool = False
    target_roles: list[str] = Field(default_factory=list)


class CandidateProfileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    summary: str | None
    skills: list[str]
    experience_years: float | None
    education_level: str | None
    location_preference: str | None
    remote_preference: bool
    target_roles: list[str]
    updated_at: datetime | None
