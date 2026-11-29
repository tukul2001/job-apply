"""Company Intelligence models for HR contact discovery and recruiter intelligence."""
import enum
from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, JSON, Text, Boolean, Float, UniqueConstraint, Index
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship

from app.core.database import Base


class VerificationLevel(str, enum.Enum):
    SOURCE_VERIFIED = "source_verified"
    FORMAT_VALID = "format_valid"
    DOMAIN_CHECKED = "domain_checked"
    MAILBOX_UNCONFIRMED = "mailbox_unconfirmed"
    DELIVERY_CONFIRMED = "delivery_confirmed"
    UNVERIFIED = "unverified"
    INVALID = "invalid"


class VerificationMethod(str, enum.Enum):
    DNS_MX = "dns_mx"
    PUBLISHED_SOURCE = "published_source"
    PATTERN_INFERRED = "pattern_inferred"
    USER_CONFIRMED = "user_confirmed"
    BOUNCE_TRACKING = "bounce_tracking"


class ContactSourceType(str, enum.Enum):
    CAREERS_PAGE = "careers_page"
    COMPANY_WEBSITE = "company_website"
    PUBLIC_DIRECTORY = "public_directory"
    LINKEDIN = "linkedin"
    OTHER = "other"


class ResearchStatus(str, enum.Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class SeniorityLevel(str, enum.Enum):
    JUNIOR = "junior"
    MID = "mid"
    SENIOR = "senior"
    LEAD = "lead"
    DIRECTOR = "director"
    VP = "vp"
    CXO = "cxo"


class CompanySize(str, enum.Enum):
    SIZE_1_10 = "1-10"
    SIZE_11_50 = "11-50"
    SIZE_51_200 = "51-200"
    SIZE_201_500 = "201-500"
    SIZE_501_1000 = "501-1000"
    SIZE_1001_5000 = "1001-5000"
    SIZE_5000_PLUS = "5000+"


class OutreachTemplateType(str, enum.Enum):
    APPLICATION_INTRO = "application_intro"
    RESUME_SHARE = "resume_share"
    FOLLOW_UP = "follow_up"
    CONNECTION_REQUEST = "connection_request"
    INTERVIEW_FOLLOWUP = "interview_followup"
    REFERRAL_REQUEST = "referral_request"
    HIRING_MANAGER_INTRO = "hiring_manager_intro"


class DraftStatus(str, enum.Enum):
    DRAFT = "draft"
    SENT = "sent"
    ARCHIVED = "archived"


class CompanyProfile(Base):
    """Company profile with research metadata."""
    __tablename__ = "company_profiles"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, unique=True, index=True, nullable=False)
    official_website = Column(String, nullable=True)
    careers_page_url = Column(String, nullable=True)
    linkedin_url = Column(String, nullable=True)
    company_size = Column(String, nullable=True)  # CompanySize enum values
    industry = Column(String, nullable=True)
    description = Column(Text, nullable=True)
    headquarters_location = Column(String, nullable=True)
    founded_year = Column(Integer, nullable=True)

    # Research metadata
    research_status = Column(String, default=ResearchStatus.PENDING.value)
    last_researched_at = Column(DateTime(timezone=True), nullable=True)
    research_error = Column(Text, nullable=True)

    # Recruitment channels
    careers_email = Column(String, nullable=True)
    recruitment_emails = Column(JSON, nullable=True)  # List of email aliases found
    contact_form_url = Column(String, nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    # Relationships
    contacts = relationship("CompanyContact", back_populates="company", cascade="all, delete-orphan")
    job_relationships = relationship("JobCompanyRelationship", back_populates="company", cascade="all, delete-orphan")
    research_jobs = relationship("ContactResearchJob", back_populates="company")


class CompanyContact(Base):
    """HR/Recruiter contact discovered for a company."""
    __tablename__ = "company_contacts"

    id = Column(Integer, primary_key=True, index=True)
    company_profile_id = Column(Integer, ForeignKey("company_profiles.id"), index=True, nullable=False)

    # Identity
    full_name = Column(String, nullable=False)
    job_title = Column(String, nullable=False)
    department = Column(String, nullable=True)
    seniority_level = Column(String, nullable=True)  # SeniorityLevel enum values

    # Contact info
    professional_email = Column(String, nullable=True, index=True)
    email_verification_status = Column(String, default=VerificationLevel.UNVERIFIED.value)
    verification_details = Column(JSON, nullable=True)
    last_verified_at = Column(DateTime(timezone=True), nullable=True)
    linkedin_url = Column(String, nullable=True)

    # Source attribution
    source_url = Column(String, nullable=False)
    source_type = Column(String, nullable=False)  # ContactSourceType enum values
    confidence_score = Column(Float, default=0.0)  # 0-100
    is_verified = Column(Boolean, default=False)

    # Metadata
    raw_extracted_data = Column(JSON, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    # Relationships
    company = relationship("CompanyProfile", back_populates="contacts")
    recruiter_profile = relationship("RecruiterProfile", back_populates="contact", uselist=False, cascade="all, delete-orphan")
    sources = relationship("ContactSource", back_populates="contact", cascade="all, delete-orphan")
    verification_history = relationship("ContactVerificationHistory", back_populates="contact", cascade="all, delete-orphan")
    job_relationships = relationship("JobContactRelationship", back_populates="contact", cascade="all, delete-orphan")
    outreach_drafts = relationship("OutreachEmailDraft", back_populates="contact", cascade="all, delete-orphan")

    # Composite indexes for deduplication
    __table_args__ = (
        Index('ix_company_contact_name_company_title', 'full_name', 'company_profile_id', 'job_title'),
        Index('ix_company_contact_email_company', 'professional_email', 'company_profile_id'),
        Index('ix_company_contact_linkedin', 'linkedin_url'),
    )


class RecruiterProfile(Base):
    """Enriched profile for recruiter-specific information."""
    __tablename__ = "recruiter_profiles"

    id = Column(Integer, primary_key=True, index=True)
    company_contact_id = Column(Integer, ForeignKey("company_contacts.id"), unique=True, index=True, nullable=False)

    specialization = Column(String, nullable=True)  # technical, executive, campus, general, healthcare, etc.
    years_experience = Column(Integer, nullable=True)
    notable_companies = Column(JSON, nullable=True)  # List of company names
    recruitment_focus = Column(JSON, nullable=True)  # List of tech stacks/roles
    response_rate_estimate = Column(String, nullable=True)  # low, medium, high
    preferred_contact_method = Column(String, nullable=True)  # email, linkedin, phone

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    contact = relationship("CompanyContact", back_populates="recruiter_profile")


class JobCompanyRelationship(Base):
    """Links jobs to company profiles (many-to-one)."""
    __tablename__ = "job_company_relationships"

    id = Column(Integer, primary_key=True, index=True)
    job_id = Column(Integer, ForeignKey("jobs.id"), unique=True, index=True, nullable=False)
    company_profile_id = Column(Integer, ForeignKey("company_profiles.id"), index=True, nullable=False)
    matched_by = Column(String, default="auto")  # auto, manual
    confidence = Column(Float, default=0.0)  # 0-100
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    company = relationship("CompanyProfile", back_populates="job_relationships")

    # Alias for backward compatibility
    company_profile = property(lambda self: self.company)


class JobContactRelationship(Base):
    """Links contacts to specific jobs with relevance scoring."""
    __tablename__ = "job_contact_relationships"

    id = Column(Integer, primary_key=True, index=True)
    job_id = Column(Integer, ForeignKey("jobs.id"), index=True, nullable=False)
    company_contact_id = Column(Integer, ForeignKey("company_contacts.id"), index=True, nullable=False)
    relevance_score = Column(Float, default=0.0)  # 0-100
    relevance_reason = Column(Text, nullable=True)
    is_primary_contact = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    contact = relationship("CompanyContact", back_populates="job_relationships")

    __table_args__ = (
        Index('ix_job_contact_job_contact', 'job_id', 'company_contact_id', unique=True),
    )


class ContactSource(Base):
    """Audit trail for contact discovery sources."""
    __tablename__ = "contact_sources"

    id = Column(Integer, primary_key=True, index=True)
    company_contact_id = Column(Integer, ForeignKey("company_contacts.id"), index=True, nullable=False)
    source_url = Column(String, nullable=False)
    source_type = Column(String, nullable=False)  # ContactSourceType enum values
    extracted_data = Column(JSON, nullable=True)
    extraction_method = Column(String, nullable=True)  # scraper, api, manual
    extracted_at = Column(DateTime(timezone=True), server_default=func.now())

    contact = relationship("CompanyContact", back_populates="sources")


class ContactVerificationHistory(Base):
    """History of email verification attempts."""
    __tablename__ = "contact_verification_history"

    id = Column(Integer, primary_key=True, index=True)
    company_contact_id = Column(Integer, ForeignKey("company_contacts.id"), index=True, nullable=False)
    verification_level = Column(String, nullable=False)  # VerificationLevel enum values
    verification_method = Column(String, nullable=False)  # VerificationMethod enum values
    details = Column(JSON, nullable=True)  # {mx_records: [...], dnssec: true, pattern: "first.last", ...}
    verified_at = Column(DateTime(timezone=True), server_default=func.now())
    verified_by = Column(String, default="system")  # system, user

    contact = relationship("CompanyContact", back_populates="verification_history")


class OutreachEmailDraft(Base):
    """Saved outreach email drafts."""
    __tablename__ = "outreach_email_drafts"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    job_id = Column(Integer, ForeignKey("jobs.id"), index=True, nullable=True)
    company_contact_id = Column(Integer, ForeignKey("company_contacts.id"), index=True, nullable=True)
    resume_id = Column(Integer, ForeignKey("resumes.id"), index=True, nullable=True)

    template_type = Column(String, nullable=False)  # OutreachTemplateType enum values
    subject = Column(String, nullable=False)
    body = Column(Text, nullable=False)
    status = Column(String, default=DraftStatus.DRAFT.value)
    sent_at = Column(DateTime(timezone=True), nullable=True)

    # Context snapshot for audit
    context_snapshot = Column(JSON, nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    contact = relationship("CompanyContact", back_populates="outreach_drafts")


class ContactResearchJob(Base):
    """Background research job tracking."""
    __tablename__ = "contact_research_jobs"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    company_profile_id = Column(Integer, ForeignKey("company_profiles.id"), index=True, nullable=True)
    company_name = Column(String, nullable=False)
    job_id = Column(Integer, ForeignKey("jobs.id"), index=True, nullable=True)

    status = Column(String, default=ResearchStatus.PENDING.value)
    result_summary = Column(JSON, nullable=True)
    error_message = Column(Text, nullable=True)

    started_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    company = relationship("CompanyProfile", back_populates="research_jobs")