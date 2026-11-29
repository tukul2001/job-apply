"""Job Discovery models for multi-source job aggregation and monitoring."""
import enum
from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, JSON, Text, Boolean, Float, UniqueConstraint, Index, Enum as SQLEnum
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship

from app.core.database import Base


class JobSource(str, enum.Enum):
    LINKEDIN = "linkedin"
    INDEED = "indeed"
    COMPANY_CAREERS = "company_careers"
    GLASSDOOR = "glassdoor"
    ZIPRECRUITER = "ziprecruiter"
    WELLFOUND = "wellfound"
    NAUKRI = "naukri"
    MANUAL = "manual"
    OTHER = "other"


class JobType(str, enum.Enum):
    FULL_TIME = "full_time"
    PART_TIME = "part_time"
    CONTRACT = "contract"
    INTERNSHIP = "internship"
    TEMPORARY = "temporary"
    VOLUNTEER = "volunteer"


class JobLevel(str, enum.Enum):
    ENTRY = "entry"
    JUNIOR = "junior"
    MID = "mid"
    SENIOR = "senior"
    LEAD = "lead"
    PRINCIPAL = "principal"
    DIRECTOR = "director"
    VP = "vp"
    CXO = "cxo"


class JobStatus(str, enum.Enum):
    ACTIVE = "active"
    EXPIRED = "expired"
    FILLED = "filled"
    ARCHIVED = "archived"
    DUPLICATE = "duplicate"


class DiscoveredJob(Base):
    """Raw job discovered from external sources before normalization."""
    __tablename__ = "discovered_jobs"

    id = Column(Integer, primary_key=True, index=True)
    source = Column(SQLEnum(JobSource), nullable=False, index=True)
    source_job_id = Column(String, index=True, nullable=False)  # Source-specific ID
    source_url = Column(String, nullable=False)

    # Raw extracted data
    raw_title = Column(String, nullable=False)
    raw_company = Column(String, nullable=False)
    raw_location = Column(String, nullable=True)
    raw_description = Column(Text, nullable=True)
    raw_requirements = Column(Text, nullable=True)
    raw_salary_min = Column(Integer, nullable=True)
    raw_salary_max = Column(Integer, nullable=True)
    raw_salary_currency = Column(String, default="USD")
    raw_job_type = Column(String, nullable=True)
    raw_job_level = Column(String, nullable=True)
    raw_posted_date = Column(DateTime(timezone=True), nullable=True)
    raw_expires_date = Column(DateTime(timezone=True), nullable=True)
    raw_data = Column(JSON, nullable=True)  # Full raw response

    # Processing status
    normalized = Column(Boolean, default=False)
    normalized_job_id = Column(Integer, ForeignKey("normalized_jobs.id"), nullable=True, index=True)
    duplicate_of_id = Column(Integer, ForeignKey("discovered_jobs.id"), nullable=True, index=True)

    # Metadata
    scraped_at = Column(DateTime(timezone=True), server_default=func.now())
    processed_at = Column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        UniqueConstraint('source', 'source_job_id', name='uq_discovered_job_source_id'),
        Index('ix_discovered_job_company', 'raw_company'),
        Index('ix_discovered_job_title', 'raw_title'),
        Index('ix_discovered_job_scraped', 'scraped_at'),
    )

    normalized_job = relationship("NormalizedJob", back_populates="discovered_jobs")
    duplicate_of = relationship("DiscoveredJob", remote_side=[id], backref="duplicates")


class NormalizedJob(Base):
    """Normalized, deduplicated job with unified schema."""
    __tablename__ = "normalized_jobs"

    id = Column(Integer, primary_key=True, index=True)

    # Core job info
    title = Column(String, nullable=False, index=True)
    company_name = Column(String, nullable=False, index=True)
    company_profile_id = Column(Integer, ForeignKey("company_profiles.id"), nullable=True, index=True)
    location = Column(String, nullable=True, index=True)
    remote_type = Column(String, nullable=True)  # onsite, hybrid, remote
    description = Column(Text, nullable=True)
    requirements = Column(Text, nullable=True)
    responsibilities = Column(Text, nullable=True)
    benefits = Column(Text, nullable=True)

    # Classification
    job_type = Column(SQLEnum(JobType), default=JobType.FULL_TIME, index=True)
    job_level = Column(SQLEnum(JobLevel), nullable=True, index=True)
    categories = Column(JSON, nullable=True)  # List of categories/tags
    skills_required = Column(JSON, nullable=True)  # List of skills
    skills_preferred = Column(JSON, nullable=True)

    # Compensation
    salary_min = Column(Integer, nullable=True)
    salary_max = Column(Integer, nullable=True)
    salary_currency = Column(String, default="USD")
    salary_period = Column(String, default="yearly")  # yearly, monthly, hourly
    equity = Column(String, nullable=True)

    # Application
    application_url = Column(String, nullable=True)
    application_email = Column(String, nullable=True)
    application_instructions = Column(Text, nullable=True)
    deadline = Column(DateTime(timezone=True), nullable=True)

    # Status & Metadata
    status = Column(SQLEnum(JobStatus), default=JobStatus.ACTIVE, index=True)
    posted_date = Column(DateTime(timezone=True), nullable=True, index=True)
    expires_date = Column(DateTime(timezone=True), nullable=True)
    source_count = Column(Integer, default=1)  # Number of sources this job was found on
    confidence_score = Column(Float, default=100.0)  # Normalization confidence 0-100

    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    last_synced_at = Column(DateTime(timezone=True), nullable=True)

    # Relationships
    company_profile = relationship("CompanyProfile", backref="normalized_jobs")
    discovered_jobs = relationship("DiscoveredJob", back_populates="normalized_job")
    job_matches = relationship("JobMatch", back_populates="job", cascade="all, delete-orphan")
    job_alerts = relationship("JobAlert", back_populates="job", cascade="all, delete-orphan")

    __table_args__ = (
        Index('ix_normalized_job_title_company', 'title', 'company_name'),
        Index('ix_normalized_job_location_type', 'location', 'job_type'),
        Index('ix_normalized_job_posted', 'posted_date'),
        Index('ix_normalized_job_status_active', 'status'),
    )


class JobAlert(Base):
    """User-defined job alerts with notification preferences."""
    __tablename__ = "job_alerts"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    name = Column(String, nullable=False)

    # Search criteria
    keywords = Column(JSON, nullable=True)  # List of keywords
    companies = Column(JSON, nullable=True)  # List of company names
    locations = Column(JSON, nullable=True)  # List of locations
    job_types = Column(JSON, nullable=True)  # List of JobType values
    job_levels = Column(JSON, nullable=True)  # List of JobLevel values
    salary_min = Column(Integer, nullable=True)
    remote_only = Column(Boolean, default=False)
    exclude_keywords = Column(JSON, nullable=True)
    exclude_companies = Column(JSON, nullable=True)

    # Notification settings
    frequency = Column(String, default="daily")  # instant, daily, weekly
    notify_email = Column(Boolean, default=True)
    notify_in_app = Column(Boolean, default=True)
    last_sent_at = Column(DateTime(timezone=True), nullable=True)

    # Status
    active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    # Relationship to NormalizedJob (optional - for linking to specific job)
    job_id = Column(Integer, ForeignKey("normalized_jobs.id"), nullable=True, index=True)
    job = relationship("NormalizedJob", back_populates="job_alerts")


class JobMatch(Base):
    """AI-powered job-candidate matching with scoring and reasoning."""
    __tablename__ = "job_matches"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    job_id = Column(Integer, ForeignKey("normalized_jobs.id"), index=True, nullable=False)

    # Matching scores
    overall_score = Column(Float, nullable=False)  # 0-100
    skills_match_score = Column(Float, nullable=True)
    experience_match_score = Column(Float, nullable=True)
    location_match_score = Column(Float, nullable=True)
    salary_match_score = Column(Float, nullable=True)
    culture_match_score = Column(Float, nullable=True)

    # Reasoning
    match_reasons = Column(JSON, nullable=True)  # List of reasons
    gaps = Column(JSON, nullable=True)  # Identified gaps
    recommendations = Column(JSON, nullable=True)  # Improvement suggestions

    # Decision
    decision = Column(String, nullable=True)  # apply, skip, save, review
    decision_reason = Column(Text, nullable=True)
    decided_at = Column(DateTime(timezone=True), nullable=True)
    decided_by = Column(String, default="ai")  # ai, user

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    job = relationship("NormalizedJob", back_populates="job_matches")

    __table_args__ = (
        UniqueConstraint('user_id', 'job_id', name='uq_job_match_user_job'),
        Index('ix_job_match_user_score', 'user_id', 'overall_score'),
        Index('ix_job_match_decision', 'decision'),
    )


class ScrapingJob(Base):
    """Background scraping job tracking."""
    __tablename__ = "scraping_jobs"

    id = Column(Integer, primary_key=True, index=True)
    source = Column(SQLEnum(JobSource), nullable=False, index=True)
    search_params = Column(JSON, nullable=True)  # Keywords, location, etc.
    status = Column(String, default="pending")  # pending, running, completed, failed
    jobs_found = Column(Integer, default=0)
    jobs_new = Column(Integer, default=0)
    jobs_updated = Column(Integer, default=0)
    error_message = Column(Text, nullable=True)
    started_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class JobMonitorConfig(Base):
    """Configuration for monitoring specific companies/jobs."""
    __tablename__ = "job_monitor_configs"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    company_profile_id = Column(Integer, ForeignKey("company_profiles.id"), nullable=True, index=True)
    company_name = Column(String, nullable=True, index=True)
    career_page_url = Column(String, nullable=True)
    check_frequency_hours = Column(Integer, default=24)
    last_checked_at = Column(DateTime(timezone=True), nullable=True)
    notify_on_new = Column(Boolean, default=True)
    notify_on_change = Column(Boolean, default=True)
    active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())