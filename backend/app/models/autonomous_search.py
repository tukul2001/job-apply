"""Autonomous Job Search models for automated job search workflows and scheduling."""
import enum
from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, JSON, Text, Boolean, Float, Enum as SQLEnum, UniqueConstraint, Index
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship

from app.core.database import Base


class SearchStrategy(str, enum.Enum):
    BROAD = "broad"  # Wide search, many results
    TARGETED = "targeted"  # Specific criteria, high relevance
    EXPLORATORY = "exploratory"  # Discover new opportunities
    COMPETITIVE = "competitive"  # Target companies hiring for similar roles
    NETWORK_DRIVEN = "network_driven"  # Leverage connections
    SKILL_BASED = "skill_based"  # Match skills to jobs
    SALARY_FOCUSED = "salary_focused"  # Prioritize compensation
    LOCATION_FOCUSED = "location_focused"  # Prioritize location
    REMOTE_FIRST = "remote_first"  # Prioritize remote roles


class SearchFrequency(str, enum.Enum):
    CONTINUOUS = "continuous"  # Real-time monitoring
    HOURLY = "hourly"
    DAILY = "daily"
    WEEKLY = "weekly"
    BIWEEKLY = "biweekly"
    MONTHLY = "monthly"
    ON_DEMAND = "on_demand"


class SearchStatus(str, enum.Enum):
    ACTIVE = "active"
    PAUSED = "paused"
    COMPLETED = "completed"
    FAILED = "failed"
    ARCHIVED = "archived"


class AutonomousSearchConfig(Base):
    """Configuration for autonomous job search."""
    __tablename__ = "autonomous_search_configs"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), unique=True, index=True, nullable=False)

    # Global settings
    enabled = Column(Boolean, default=False)
    max_concurrent_searches = Column(Integer, default=3)
    max_jobs_per_search = Column(Integer, default=50)
    max_applications_per_week = Column(Integer, default=10)

    # Default search criteria
    default_keywords = Column(JSON, nullable=True)  # List of keywords
    default_locations = Column(JSON, nullable=True)  # List of locations
    default_job_types = Column(JSON, nullable=True)  # List of JobType
    default_job_levels = Column(JSON, nullable=True)  # List of JobLevel
    default_salary_min = Column(Integer, nullable=True)
    default_remote_only = Column(Boolean, default=False)
    excluded_keywords = Column(JSON, nullable=True)
    excluded_companies = Column(JSON, nullable=True)
    excluded_locations = Column(JSON, nullable=True)

    # Strategy weights (sum to 1.0)
    strategy_weights = Column(JSON, nullable=True)  # {strategy: weight}

    # Filtering
    min_match_score = Column(Float, default=60.0)  # Minimum job match score to consider
    require_easy_apply = Column(Boolean, default=False)
    exclude_recruiter_postings = Column(Boolean, default=False)
    only_direct_company = Column(Boolean, default=False)

    # Automation level
    auto_generate_cover_letters = Column(Boolean, default=True)
    auto_tailor_resumes = Column(Boolean, default=True)
    auto_score_applications = Column(Boolean, default=True)
    auto_submit_applications = Column(Boolean, default=False)  # Requires explicit approval
    require_human_approval = Column(Boolean, default=True)

    # Notifications
    notify_on_new_matches = Column(Boolean, default=True)
    notify_on_high_match = Column(Boolean, default=True)
    notify_on_application_submitted = Column(Boolean, default=True)
    notify_on_interview_scheduled = Column(Boolean, default=True)
    daily_digest = Column(Boolean, default=True)
    weekly_summary = Column(Boolean, default=True)

    # Schedule
    search_frequency = Column(SQLEnum(SearchFrequency), default=SearchFrequency.DAILY)
    preferred_search_time = Column(String, default="09:00")  # HH:MM in user timezone
    timezone = Column(String, default="UTC")
    skip_weekends = Column(Boolean, default=False)

    # Rate limiting
    max_requests_per_minute = Column(Integer, default=10)
    max_requests_per_hour = Column(Integer, default=100)
    respect_robots_txt = Column(Boolean, default=True)

    # Data retention
    keep_job_history_days = Column(Integer, default=90)
    keep_application_history_days = Column(Integer, default=365)

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())


class SearchJob(Base):
    """Individual search job execution."""
    __tablename__ = "search_jobs"

    id = Column(Integer, primary_key=True, index=True)
    job_id = Column(String, unique=True, index=True, nullable=False)  # UUID
    user_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    config_id = Column(Integer, ForeignKey("autonomous_search_configs.id"), index=True, nullable=False)

    # Search parameters
    strategy = Column(SQLEnum(SearchStrategy), nullable=False, index=True)
    keywords = Column(JSON, nullable=True)
    locations = Column(JSON, nullable=True)
    job_types = Column(JSON, nullable=True)
    job_levels = Column(JSON, nullable=True)
    salary_min = Column(Integer, nullable=True)
    remote_only = Column(Boolean, default=False)
    company_filters = Column(JSON, nullable=True)  # Include/exclude companies

    # Execution
    status = Column(SQLEnum(SearchStatus), default=SearchStatus.ACTIVE, index=True)
    triggered_by = Column(String, default="schedule")  # schedule, manual, event, webhook
    trigger_data = Column(JSON, nullable=True)

    # Results
    jobs_found = Column(Integer, default=0)
    jobs_new = Column(Integer, default=0)
    jobs_matching = Column(Integer, default=0)  # Above min_match_score
    jobs_applied = Column(Integer, default=0)
    jobs_saved = Column(Integer, default=0)
    jobs_dismissed = Column(Integer, default=0)

    # Errors
    error_message = Column(Text, nullable=True)
    error_count = Column(Integer, default=0)
    last_error_at = Column(DateTime(timezone=True), nullable=True)

    # Sources searched
    sources_searched = Column(JSON, nullable=True)  # List of sources with counts
    sources_failed = Column(JSON, nullable=True)

    # Timing
    started_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    duration_ms = Column(Integer, nullable=True)
    next_scheduled_at = Column(DateTime(timezone=True), nullable=True, index=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    __table_args__ = (
        Index('ix_search_job_user_status', 'user_id', 'status'),
        Index('ix_search_job_next_scheduled', 'next_scheduled_at'),
    )


class SearchResult(Base):
    """Individual job result from a search job."""
    __tablename__ = "search_results"

    id = Column(Integer, primary_key=True, index=True)
    search_job_id = Column(Integer, ForeignKey("search_jobs.id"), index=True, nullable=False)
    normalized_job_id = Column(Integer, ForeignKey("normalized_jobs.id"), index=True, nullable=False)

    # Matching
    match_score = Column(Float, nullable=False)  # 0-100
    match_breakdown = Column(JSON, nullable=True)  # {skills: 80, experience: 70, location: 90, salary: 60}
    match_reasons = Column(JSON, nullable=True)  # List of reasons
    match_concerns = Column(JSON, nullable=True)  # List of concerns

    # Decision
    decision = Column(String, nullable=True)  # apply, save, dismiss, review
    decision_reason = Column(Text, nullable=True)
    decided_at = Column(DateTime(timezone=True), nullable=True)
    decided_by = Column(String, default="ai")  # ai, user

    # Actions taken
    cover_letter_generated = Column(Boolean, default=False)
    resume_tailored = Column(Boolean, default=False)
    application_submitted = Column(Boolean, default=False)
    application_id = Column(Integer, ForeignKey("applications.id"), nullable=True, index=True)

    # User feedback
    user_rating = Column(Integer, nullable=True)  # 1-5
    user_feedback = Column(Text, nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    __table_args__ = (
        UniqueConstraint('search_job_id', 'normalized_job_id', name='uq_search_result_job_normalized'),
        Index('ix_search_result_score', 'match_score'),
        Index('ix_search_result_decision', 'decision'),
    )


class ApplicationWorkflow(Base):
    """Automated application workflow tracking."""
    __tablename__ = "application_workflows"

    id = Column(Integer, primary_key=True, index=True)
    workflow_id = Column(String, unique=True, index=True, nullable=False)  # UUID
    user_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    search_result_id = Column(Integer, ForeignKey("search_results.id"), index=True, nullable=False)
    normalized_job_id = Column(Integer, ForeignKey("normalized_jobs.id"), index=True, nullable=False)

    # Workflow steps
    steps = Column(JSON, nullable=False)  # List of {step, status, input, output, error, started_at, completed_at}
    current_step = Column(Integer, default=0)
    total_steps = Column(Integer, nullable=False)

    # Status
    status = Column(String, default="pending")  # pending, running, completed, failed, paused, cancelled, awaiting_approval
    approval_required = Column(Boolean, default=True)
    approved_at = Column(DateTime(timezone=True), nullable=True)
    approved_by = Column(Integer, ForeignKey("users.id"), nullable=True)

    # Output
    application_id = Column(Integer, ForeignKey("applications.id"), nullable=True, index=True)
    cover_letter_id = Column(Integer, ForeignKey("cover_letters.id"), nullable=True)
    resume_version_id = Column(Integer, ForeignKey("resumes.id"), nullable=True)  # Tailored version

    # Error handling
    error_message = Column(Text, nullable=True)
    failed_step = Column(Integer, nullable=True)
    retry_count = Column(Integer, default=0)
    max_retries = Column(Integer, default=2)

    # Timing
    started_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    duration_ms = Column(Integer, nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())


class SearchAnalytics(Base):
    """Analytics for autonomous search performance."""
    __tablename__ = "search_analytics"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    date = Column(DateTime(timezone=True), index=True, nullable=False)  # Daily aggregation

    # Search volume
    searches_run = Column(Integer, default=0)
    jobs_discovered = Column(Integer, default=0)
    jobs_new = Column(Integer, default=0)
    jobs_matching = Column(Integer, default=0)

    # Application funnel
    applications_initiated = Column(Integer, default=0)
    applications_submitted = Column(Integer, default=0)
    applications_approved = Column(Integer, default=0)
    applications_rejected_by_user = Column(Integer, default=0)

    # Outcomes
    interviews_scheduled = Column(Integer, default=0)
    offers_received = Column(Integer, default=0)
    rejections_received = Column(Integer, default=0)

    # Quality
    avg_match_score = Column(Float, nullable=True)
    avg_application_quality = Column(Float, nullable=True)

    # By strategy
    strategy_breakdown = Column(JSON, nullable=True)  # {strategy: {searches, matches, applications}}

    # By source
    source_breakdown = Column(JSON, nullable=True)  # {source: {found, matching, applied}}

    # Errors
    total_errors = Column(Integer, default=0)
    error_rate = Column(Float, default=0.0)

    created_at = Column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (
        UniqueConstraint('user_id', 'date', name='uq_search_analytics_user_date'),
    )


class SearchSchedule(Base):
    """Scheduled search jobs (like cron jobs)."""
    __tablename__ = "search_schedules"

    id = Column(Integer, primary_key=True, index=True)
    schedule_id = Column(String, unique=True, index=True, nullable=False)  # UUID
    user_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    config_id = Column(Integer, ForeignKey("autonomous_search_configs.id"), index=True, nullable=False)

    # Schedule definition (cron-like)
    cron_expression = Column(String, nullable=True)  # Standard cron expression
    frequency = Column(SQLEnum(SearchFrequency), nullable=False)
    custom_interval_minutes = Column(Integer, nullable=True)  # For custom intervals

    # Search parameters (override config)
    strategy = Column(SQLEnum(SearchStrategy), nullable=True)
    keywords = Column(JSON, nullable=True)
    locations = Column(JSON, nullable=True)

    # Execution window
    active_from = Column(DateTime(timezone=True), nullable=True)
    active_until = Column(DateTime(timezone=True), nullable=True)
    timezone = Column(String, default="UTC")
    exclude_holidays = Column(Boolean, default=True)
    holiday_calendar = Column(String, default="US")  # Calendar to use

    # Status
    active = Column(Boolean, default=True)
    last_run_at = Column(DateTime(timezone=True), nullable=True)
    next_run_at = Column(DateTime(timezone=True), nullable=True, index=True)
    consecutive_failures = Column(Integer, default=0)
    max_consecutive_failures = Column(Integer, default=5)

    # Stats
    total_runs = Column(Integer, default=0)
    successful_runs = Column(Integer, default=0)
    failed_runs = Column(Integer, default=0)

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    __table_args__ = (
        Index('ix_search_schedule_next_run', 'next_run_at', 'active'),
    )


class SearchFeedback(Base):
    """User feedback on search results for learning."""
    __tablename__ = "search_feedback"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    search_result_id = Column(Integer, ForeignKey("search_results.id"), index=True, nullable=False)

    # Feedback
    rating = Column(Integer, nullable=False)  # 1-5
    feedback_type = Column(String, nullable=False)  # relevant, irrelevant, wrong_level, wrong_location, wrong_salary, duplicate, spam
    feedback_text = Column(Text, nullable=True)

    # Learning signals
    would_apply = Column(Boolean, nullable=True)
    reasons = Column(JSON, nullable=True)  # List of specific reasons

    # Context
    search_job_id = Column(Integer, ForeignKey("search_jobs.id"), index=True, nullable=False)
    strategy = Column(SQLEnum(SearchStrategy), nullable=False)

    created_at = Column(DateTime(timezone=True), server_default=func.now())