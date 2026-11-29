"""Pydantic schemas for Job Discovery models."""
from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field, HttpUrl
from enum import Enum

from app.models.job_discovery import JobSource, JobType, JobLevel, JobStatus


class JobSourceBase(BaseModel):
    name: str
    source_type: JobSource
    base_url: Optional[HttpUrl] = None
    api_endpoint: Optional[str] = None
    api_key_encrypted: Optional[str] = None
    rate_limit_per_minute: int = 10
    rate_limit_per_hour: int = 100
    enabled: bool = True
    config: Optional[Dict[str, Any]] = None
    priority: int = 0


class JobSourceCreate(JobSourceBase):
    pass


class JobSourceUpdate(BaseModel):
    name: Optional[str] = None
    source_type: Optional[JobSource] = None
    base_url: Optional[HttpUrl] = None
    api_endpoint: Optional[str] = None
    api_key_encrypted: Optional[str] = None
    rate_limit_per_minute: Optional[int] = None
    rate_limit_per_hour: Optional[int] = None
    enabled: Optional[bool] = None
    config: Optional[Dict[str, Any]] = None
    priority: Optional[int] = None


class JobSourceResponse(JobSourceBase):
    id: int
    last_scraped_at: Optional[datetime] = None
    total_jobs_scraped: int = 0
    success_rate: float = 0.0
    last_error: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class DiscoveredJobBase(BaseModel):
    source: JobSource
    source_job_id: str
    source_url: HttpUrl
    raw_title: str
    raw_company: str
    raw_location: Optional[str] = None
    raw_description: Optional[str] = None
    raw_requirements: Optional[str] = None
    raw_salary_min: Optional[int] = None
    raw_salary_max: Optional[int] = None
    raw_salary_currency: str = "USD"
    raw_job_type: Optional[str] = None
    raw_job_level: Optional[str] = None
    raw_posted_date: Optional[datetime] = None
    raw_expires_date: Optional[datetime] = None
    raw_data: Optional[Dict[str, Any]] = None


class DiscoveredJobCreate(DiscoveredJobBase):
    pass


class DiscoveredJobResponse(DiscoveredJobBase):
    id: int
    normalized: bool = False
    normalized_job_id: Optional[int] = None
    duplicate_of_id: Optional[int] = None
    scraped_at: datetime
    processed_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class NormalizedJobBase(BaseModel):
    title: str
    company_name: str
    company_profile_id: Optional[int] = None
    location: Optional[str] = None
    remote_type: Optional[str] = None
    description: Optional[str] = None
    requirements: Optional[str] = None
    responsibilities: Optional[str] = None
    benefits: Optional[str] = None
    job_type: JobType = JobType.FULL_TIME
    job_level: Optional[JobLevel] = None
    categories: Optional[List[str]] = None
    skills_required: Optional[List[str]] = None
    skills_preferred: Optional[List[str]] = None
    salary_min: Optional[int] = None
    salary_max: Optional[int] = None
    salary_currency: str = "USD"
    salary_period: str = "yearly"
    equity: Optional[str] = None
    application_url: Optional[HttpUrl] = None
    application_email: Optional[str] = None
    application_instructions: Optional[str] = None
    deadline: Optional[datetime] = None
    status: JobStatus = JobStatus.ACTIVE
    posted_date: Optional[datetime] = None
    expires_date: Optional[datetime] = None
    source_count: int = 1
    confidence_score: float = 100.0


class NormalizedJobCreate(NormalizedJobBase):
    pass


class NormalizedJobUpdate(BaseModel):
    title: Optional[str] = None
    company_name: Optional[str] = None
    company_profile_id: Optional[int] = None
    location: Optional[str] = None
    remote_type: Optional[str] = None
    description: Optional[str] = None
    requirements: Optional[str] = None
    responsibilities: Optional[str] = None
    benefits: Optional[str] = None
    job_type: Optional[JobType] = None
    job_level: Optional[JobLevel] = None
    categories: Optional[List[str]] = None
    skills_required: Optional[List[str]] = None
    skills_preferred: Optional[List[str]] = None
    salary_min: Optional[int] = None
    salary_max: Optional[int] = None
    salary_currency: Optional[str] = None
    salary_period: Optional[str] = None
    equity: Optional[str] = None
    application_url: Optional[HttpUrl] = None
    application_email: Optional[str] = None
    application_instructions: Optional[str] = None
    deadline: Optional[datetime] = None
    status: Optional[JobStatus] = None
    posted_date: Optional[datetime] = None
    expires_date: Optional[datetime] = None
    source_count: Optional[int] = None
    confidence_score: Optional[float] = None


class NormalizedJobResponse(NormalizedJobBase):
    id: int
    created_at: datetime
    updated_at: Optional[datetime] = None
    last_synced_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class JobAlertBase(BaseModel):
    name: str
    keywords: Optional[List[str]] = None
    companies: Optional[List[str]] = None
    locations: Optional[List[str]] = None
    job_types: Optional[List[JobType]] = None
    job_levels: Optional[List[JobLevel]] = None
    salary_min: Optional[int] = None
    remote_only: bool = False
    exclude_keywords: Optional[List[str]] = None
    exclude_companies: Optional[List[str]] = None
    frequency: str = "daily"
    notify_email: bool = True
    notify_in_app: bool = True


class JobAlertCreate(JobAlertBase):
    pass


class JobAlertUpdate(BaseModel):
    name: Optional[str] = None
    keywords: Optional[List[str]] = None
    companies: Optional[List[str]] = None
    locations: Optional[List[str]] = None
    job_types: Optional[List[JobType]] = None
    job_levels: Optional[List[JobLevel]] = None
    salary_min: Optional[int] = None
    remote_only: Optional[bool] = None
    exclude_keywords: Optional[List[str]] = None
    exclude_companies: Optional[List[str]] = None
    frequency: Optional[str] = None
    notify_email: Optional[bool] = None
    notify_in_app: Optional[bool] = None
    active: Optional[bool] = None


class JobAlertResponse(JobAlertBase):
    id: int
    user_id: int
    active: bool = True
    last_sent_at: Optional[datetime] = None
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class JobMatchBase(BaseModel):
    overall_score: float = Field(ge=0, le=100)
    skills_match_score: Optional[float] = Field(None, ge=0, le=100)
    experience_match_score: Optional[float] = Field(None, ge=0, le=100)
    location_match_score: Optional[float] = Field(None, ge=0, le=100)
    salary_match_score: Optional[float] = Field(None, ge=0, le=100)
    culture_match_score: Optional[float] = Field(None, ge=0, le=100)
    match_reasons: Optional[List[str]] = None
    gaps: Optional[List[str]] = None
    recommendations: Optional[List[str]] = None
    decision: Optional[str] = None
    decision_reason: Optional[str] = None
    decided_by: str = "ai"


class JobMatchCreate(JobMatchBase):
    job_id: int


class JobMatchUpdate(BaseModel):
    overall_score: Optional[float] = Field(None, ge=0, le=100)
    skills_match_score: Optional[float] = Field(None, ge=0, le=100)
    experience_match_score: Optional[float] = Field(None, ge=0, le=100)
    location_match_score: Optional[float] = Field(None, ge=0, le=100)
    salary_match_score: Optional[float] = Field(None, ge=0, le=100)
    culture_match_score: Optional[float] = Field(None, ge=0, le=100)
    match_reasons: Optional[List[str]] = None
    gaps: Optional[List[str]] = None
    recommendations: Optional[List[str]] = None
    decision: Optional[str] = None
    decision_reason: Optional[str] = None
    decided_by: Optional[str] = None


class JobMatchResponse(JobMatchBase):
    id: int
    user_id: int
    job_id: int
    decided_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class ScrapingJobBase(BaseModel):
    source: JobSource
    search_params: Optional[Dict[str, Any]] = None


class ScrapingJobCreate(ScrapingJobBase):
    pass


class ScrapingJobResponse(ScrapingJobBase):
    id: int
    status: str = "pending"
    jobs_found: int = 0
    jobs_new: int = 0
    jobs_updated: int = 0
    error_message: Optional[str] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    created_at: datetime

    class Config:
        from_attributes = True


class JobMonitorConfigBase(BaseModel):
    company_profile_id: Optional[int] = None
    company_name: Optional[str] = None
    career_page_url: Optional[str] = None
    check_frequency_hours: int = 24
    notify_on_new: bool = True
    notify_on_change: bool = True
    active: bool = True


class JobMonitorConfigCreate(JobMonitorConfigBase):
    pass


class JobMonitorConfigUpdate(BaseModel):
    company_profile_id: Optional[int] = None
    company_name: Optional[str] = None
    career_page_url: Optional[HttpUrl] = None
    check_frequency_hours: Optional[int] = None
    notify_on_new: Optional[bool] = None
    notify_on_change: Optional[bool] = None
    active: Optional[bool] = None


class JobMonitorConfigResponse(JobMonitorConfigBase):
    id: int
    user_id: int
    last_checked_at: Optional[datetime] = None
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True