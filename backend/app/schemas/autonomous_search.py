"""Pydantic schemas for Autonomous Search models."""
from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field
from enum import Enum

from app.models.autonomous_search import SearchStrategy, SearchFrequency, SearchStatus


class AutonomousSearchConfigBase(BaseModel):
    enabled: bool = False
    max_concurrent_searches: int = 3
    max_jobs_per_search: int = 50
    max_applications_per_week: int = 10
    default_keywords: Optional[List[str]] = None
    default_locations: Optional[List[str]] = None
    default_job_types: Optional[List[str]] = None
    default_job_levels: Optional[List[str]] = None
    default_salary_min: Optional[int] = None
    default_remote_only: bool = False
    excluded_keywords: Optional[List[str]] = None
    excluded_companies: Optional[List[str]] = None
    excluded_locations: Optional[List[str]] = None
    strategy_weights: Optional[Dict[str, float]] = None
    min_match_score: float = Field(default=60.0, ge=0, le=100)
    require_easy_apply: bool = False
    exclude_recruiter_postings: bool = False
    only_direct_company: bool = False
    auto_generate_cover_letters: bool = True
    auto_tailor_resumes: bool = True
    auto_score_applications: bool = True
    auto_submit_applications: bool = False
    require_human_approval: bool = True
    notify_on_new_matches: bool = True
    notify_on_high_match: bool = True
    notify_on_application_submitted: bool = True
    notify_on_interview_scheduled: bool = True
    daily_digest: bool = True
    weekly_summary: bool = True
    search_frequency: SearchFrequency = SearchFrequency.DAILY
    preferred_search_time: str = "09:00"
    timezone: str = "UTC"
    skip_weekends: bool = False
    max_requests_per_minute: int = 10
    max_requests_per_hour: int = 100
    respect_robots_txt: bool = True
    keep_job_history_days: int = 90
    keep_application_history_days: int = 365


class AutonomousSearchConfigCreate(AutonomousSearchConfigBase):
    pass


class AutonomousSearchConfigUpdate(BaseModel):
    enabled: Optional[bool] = None
    max_concurrent_searches: Optional[int] = None
    max_jobs_per_search: Optional[int] = None
    max_applications_per_week: Optional[int] = None
    default_keywords: Optional[List[str]] = None
    default_locations: Optional[List[str]] = None
    default_job_types: Optional[List[str]] = None
    default_job_levels: Optional[List[str]] = None
    default_salary_min: Optional[int] = None
    default_remote_only: Optional[bool] = None
    excluded_keywords: Optional[List[str]] = None
    excluded_companies: Optional[List[str]] = None
    excluded_locations: Optional[List[str]] = None
    strategy_weights: Optional[Dict[str, float]] = None
    min_match_score: Optional[float] = Field(None, ge=0, le=100)
    require_easy_apply: Optional[bool] = None
    exclude_recruiter_postings: Optional[bool] = None
    only_direct_company: Optional[bool] = None
    auto_generate_cover_letters: Optional[bool] = None
    auto_tailor_resumes: Optional[bool] = None
    auto_score_applications: Optional[bool] = None
    auto_submit_applications: Optional[bool] = None
    require_human_approval: Optional[bool] = None
    notify_on_new_matches: Optional[bool] = None
    notify_on_high_match: Optional[bool] = None
    notify_on_application_submitted: Optional[bool] = None
    notify_on_interview_scheduled: Optional[bool] = None
    daily_digest: Optional[bool] = None
    weekly_summary: Optional[bool] = None
    search_frequency: Optional[SearchFrequency] = None
    preferred_search_time: Optional[str] = None
    timezone: Optional[str] = None
    skip_weekends: Optional[bool] = None
    max_requests_per_minute: Optional[int] = None
    max_requests_per_hour: Optional[int] = None
    respect_robots_txt: Optional[bool] = None
    keep_job_history_days: Optional[int] = None
    keep_application_history_days: Optional[int] = None


class AutonomousSearchConfigResponse(AutonomousSearchConfigBase):
    id: int
    user_id: int
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class SearchJobBase(BaseModel):
    strategy: SearchStrategy
    keywords: Optional[List[str]] = None
    locations: Optional[List[str]] = None
    job_types: Optional[List[str]] = None
    job_levels: Optional[List[str]] = None
    salary_min: Optional[int] = None
    remote_only: bool = False
    company_filters: Optional[Dict[str, Any]] = None
    triggered_by: str = "schedule"
    trigger_data: Optional[Dict[str, Any]] = None


class SearchJobCreate(SearchJobBase):
    pass


class SearchJobUpdate(BaseModel):
    status: Optional[SearchStatus] = None
    error_message: Optional[str] = None
    error_count: Optional[int] = None
    sources_searched: Optional[List[Dict[str, Any]]] = None
    sources_failed: Optional[List[Dict[str, Any]]] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    duration_ms: Optional[int] = None
    next_scheduled_at: Optional[datetime] = None


class SearchJobResponse(SearchJobBase):
    id: int
    job_id: str
    user_id: int
    config_id: int
    status: SearchStatus = SearchStatus.ACTIVE
    jobs_found: int = 0
    jobs_new: int = 0
    jobs_matching: int = 0
    jobs_applied: int = 0
    jobs_saved: int = 0
    jobs_dismissed: int = 0
    error_message: Optional[str] = None
    error_count: int = 0
    last_error_at: Optional[datetime] = None
    sources_searched: Optional[List[Dict[str, Any]]] = None
    sources_failed: Optional[List[Dict[str, Any]]] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    duration_ms: Optional[int] = None
    next_scheduled_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class SearchResultBase(BaseModel):
    search_job_id: int
    normalized_job_id: int
    match_score: float = Field(ge=0, le=100)
    match_breakdown: Optional[Dict[str, float]] = None
    match_reasons: Optional[List[str]] = None
    match_concerns: Optional[List[str]] = None
    decision: Optional[str] = None
    decision_reason: Optional[str] = None
    decided_by: str = "ai"
    cover_letter_generated: bool = False
    resume_tailored: bool = False
    application_submitted: bool = False
    application_id: Optional[int] = None
    user_rating: Optional[int] = Field(None, ge=1, le=5)
    user_feedback: Optional[str] = None


class SearchResultCreate(SearchResultBase):
    pass


class SearchResultUpdate(BaseModel):
    match_score: Optional[float] = Field(None, ge=0, le=100)
    match_breakdown: Optional[Dict[str, float]] = None
    match_reasons: Optional[List[str]] = None
    match_concerns: Optional[List[str]] = None
    decision: Optional[str] = None
    decision_reason: Optional[str] = None
    decided_by: Optional[str] = None
    cover_letter_generated: Optional[bool] = None
    resume_tailored: Optional[bool] = None
    application_submitted: Optional[bool] = None
    application_id: Optional[int] = None
    user_rating: Optional[int] = Field(None, ge=1, le=5)
    user_feedback: Optional[str] = None


class SearchResultResponse(SearchResultBase):
    id: int
    decided_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class ApplicationWorkflowBase(BaseModel):
    workflow_id: str
    search_result_id: int
    normalized_job_id: int
    steps: List[Dict[str, Any]]
    total_steps: int
    approval_required: bool = True


class ApplicationWorkflowCreate(ApplicationWorkflowBase):
    pass


class ApplicationWorkflowUpdate(BaseModel):
    current_step: Optional[int] = None
    status: Optional[str] = None
    approval_required: Optional[bool] = None
    approved_at: Optional[datetime] = None
    approved_by: Optional[int] = None
    application_id: Optional[int] = None
    cover_letter_id: Optional[int] = None
    resume_version_id: Optional[int] = None
    error_message: Optional[str] = None
    failed_step: Optional[int] = None
    retry_count: Optional[int] = None


class ApplicationWorkflowResponse(ApplicationWorkflowBase):
    id: int
    user_id: int
    current_step: int = 0
    status: str = "pending"
    approval_required: bool = True
    approved_at: Optional[datetime] = None
    approved_by: Optional[int] = None
    application_id: Optional[int] = None
    cover_letter_id: Optional[int] = None
    resume_version_id: Optional[int] = None
    error_message: Optional[str] = None
    failed_step: Optional[int] = None
    retry_count: int = 0
    max_retries: int = 2
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    duration_ms: Optional[int] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class SearchAnalyticsBase(BaseModel):
    date: datetime
    searches_run: int = 0
    jobs_discovered: int = 0
    jobs_new: int = 0
    jobs_matching: int = 0
    applications_initiated: int = 0
    applications_submitted: int = 0
    applications_approved: int = 0
    applications_rejected_by_user: int = 0
    interviews_scheduled: int = 0
    offers_received: int = 0
    rejections_received: int = 0
    avg_match_score: Optional[float] = None
    avg_application_quality: Optional[float] = None
    strategy_breakdown: Optional[Dict[str, Any]] = None
    source_breakdown: Optional[Dict[str, Any]] = None
    total_errors: int = 0
    error_rate: float = 0.0


class SearchAnalyticsCreate(SearchAnalyticsBase):
    pass


class SearchAnalyticsResponse(SearchAnalyticsBase):
    id: int
    user_id: int
    created_at: datetime

    class Config:
        from_attributes = True


class SearchScheduleBase(BaseModel):
    config_id: int
    cron_expression: Optional[str] = None
    frequency: SearchFrequency
    custom_interval_minutes: Optional[int] = None
    strategy: Optional[SearchStrategy] = None
    keywords: Optional[List[str]] = None
    locations: Optional[List[str]] = None
    active_from: Optional[datetime] = None
    active_until: Optional[datetime] = None
    timezone: str = "UTC"
    exclude_holidays: bool = True
    holiday_calendar: str = "US"
    max_consecutive_failures: int = 5


class SearchScheduleCreate(SearchScheduleBase):
    pass


class SearchScheduleUpdate(BaseModel):
    cron_expression: Optional[str] = None
    frequency: Optional[SearchFrequency] = None
    custom_interval_minutes: Optional[int] = None
    strategy: Optional[SearchStrategy] = None
    keywords: Optional[List[str]] = None
    locations: Optional[List[str]] = None
    active_from: Optional[datetime] = None
    active_until: Optional[datetime] = None
    timezone: Optional[str] = None
    exclude_holidays: Optional[bool] = None
    holiday_calendar: Optional[str] = None
    active: Optional[bool] = None
    max_consecutive_failures: Optional[int] = None


class SearchScheduleResponse(SearchScheduleBase):
    id: int
    schedule_id: str
    user_id: int
    active: bool = True
    last_run_at: Optional[datetime] = None
    next_run_at: Optional[datetime] = None
    consecutive_failures: int = 0
    total_runs: int = 0
    successful_runs: int = 0
    failed_runs: int = 0
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class SearchFeedbackBase(BaseModel):
    search_result_id: int
    rating: int = Field(ge=1, le=5)
    feedback_type: str
    feedback_text: Optional[str] = None
    would_apply: Optional[bool] = None
    reasons: Optional[List[str]] = None
    search_job_id: int
    strategy: SearchStrategy


class SearchFeedbackCreate(SearchFeedbackBase):
    pass


class SearchFeedbackUpdate(BaseModel):
    rating: Optional[int] = Field(None, ge=1, le=5)
    feedback_type: Optional[str] = None
    feedback_text: Optional[str] = None
    would_apply: Optional[bool] = None
    reasons: Optional[List[str]] = None


class SearchFeedbackResponse(SearchFeedbackBase):
    id: int
    user_id: int
    created_at: datetime

    class Config:
        from_attributes = True