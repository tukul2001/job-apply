"""Cover Letter models for AI-powered cover letter generation and management."""
import enum
from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, JSON, Text, Boolean, Float, Enum as SQLEnum, UniqueConstraint, Index
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship

from app.core.database import Base


class CoverLetterTemplateType(str, enum.Enum):
    STANDARD = "standard"
    REFERRAL = "referral"
    COLD_OUTREACH = "cold_outreach"
    CAREER_CHANGE = "career_change"
    REENTRY = "reentry"
    EXECUTIVE = "executive"
    CREATIVE = "creative"
    TECHNICAL = "technical"
    INTERNSHIP = "internship"


class CoverLetterStatus(str, enum.Enum):
    DRAFT = "draft"
    GENERATED = "generated"
    REFINED = "refined"
    FINALIZED = "finalized"
    SENT = "sent"
    ARCHIVED = "archived"


class CoverLetterTone(str, enum.Enum):
    PROFESSIONAL = "professional"
    CONVERSATIONAL = "conversational"
    ENTHUSIASTIC = "enthusiastic"
    FORMAL = "formal"
    CONFIDENT = "confident"
    HUMBLE = "humble"


class CoverLetterV2(Base):
    """Cover letter with AI generation and versioning."""
    __tablename__ = "cover_letters_v2"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    job_id = Column(Integer, ForeignKey("normalized_jobs.id"), index=True, nullable=True)
    resume_id = Column(Integer, ForeignKey("resumes.id"), index=True, nullable=True)
    company_contact_id = Column(Integer, ForeignKey("company_contacts.id"), index=True, nullable=True)

    # Template & Style
    template_type = Column(SQLEnum(CoverLetterTemplateType), default=CoverLetterTemplateType.STANDARD)
    tone = Column(SQLEnum(CoverLetterTone), default=CoverLetterTone.PROFESSIONAL)
    custom_instructions = Column(Text, nullable=True)

    # Content
    subject = Column(String, nullable=True)
    greeting = Column(String, nullable=True)
    opening_paragraph = Column(Text, nullable=True)
    body_paragraphs = Column(JSON, nullable=True)  # List of paragraphs
    closing_paragraph = Column(Text, nullable=True)
    sign_off = Column(String, nullable=True)
    full_text = Column(Text, nullable=True)  # Complete rendered letter

    # Metadata
    status = Column(SQLEnum(CoverLetterStatus), default=CoverLetterStatus.DRAFT, index=True)
    word_count = Column(Integer, default=0)
    generation_model = Column(String, nullable=True)  # Model used for generation
    generation_prompt = Column(Text, nullable=True)  # Prompt used
    generation_tokens = Column(Integer, nullable=True)
    generation_time_ms = Column(Integer, nullable=True)

    # Quality scoring
    ats_score = Column(Float, nullable=True)  # ATS compatibility score 0-100
    relevance_score = Column(Float, nullable=True)  # Job relevance score 0-100
    personalization_score = Column(Float, nullable=True)  # Personalization score 0-100

    # Versioning
    version = Column(Integer, default=1)
    parent_version_id = Column(Integer, ForeignKey("cover_letters_v2.id"), nullable=True)

    # Tracking
    sent_at = Column(DateTime(timezone=True), nullable=True)
    sent_via = Column(String, nullable=True)  # email, linkedin, portal, manual
    response_received = Column(Boolean, default=False)
    response_type = Column(String, nullable=True)  # interview, rejection, info_request

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    # Relationships
    parent_version = relationship("CoverLetterV2", remote_side="CoverLetterV2.id", backref="versions")

    __table_args__ = (
        Index('ix_cover_letter_user_status', 'user_id', 'status'),
        Index('ix_cover_letter_job', 'job_id'),
    )


class CoverLetterTemplate(Base):
    """Reusable cover letter templates."""
    __tablename__ = "cover_letter_templates"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    name = Column(String, nullable=False)
    description = Column(Text, nullable=True)
    template_type = Column(SQLEnum(CoverLetterTemplateType), default=CoverLetterTemplateType.STANDARD)

    # Template structure with placeholders
    subject_template = Column(String, nullable=True)
    greeting_template = Column(String, nullable=True)
    opening_template = Column(Text, nullable=True)
    body_templates = Column(JSON, nullable=True)  # List of paragraph templates with placeholders
    closing_template = Column(Text, nullable=True)
    sign_off_template = Column(String, nullable=True)

    # Placeholders definition
    placeholders = Column(JSON, nullable=True)  # {field: {label, required, example}}

    # Defaults
    default_tone = Column(SQLEnum(CoverLetterTone), default=CoverLetterTone.PROFESSIONAL)
    is_default = Column(Boolean, default=False)
    is_system = Column(Boolean, default=False)  # System-provided templates

    usage_count = Column(Integer, default=0)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())


class CoverLetterSnippet(Base):
    """Reusable paragraph snippets for cover letters."""
    __tablename__ = "cover_letter_snippets"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    name = Column(String, nullable=False)
    category = Column(String, nullable=True)  # opening, body, closing, skills, experience
    content = Column(Text, nullable=False)
    placeholders = Column(JSON, nullable=True)  # List of placeholder names in content
    tags = Column(JSON, nullable=True)  # List of tags for filtering
    usage_count = Column(Integer, default=0)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())


class CoverLetterAnalysis(Base):
    """AI analysis of cover letter quality and effectiveness."""
    __tablename__ = "cover_letter_analyses"

    id = Column(Integer, primary_key=True, index=True)
    cover_letter_id = Column(Integer, ForeignKey("cover_letters.id"), index=True, nullable=False)

    # Detailed scores
    structure_score = Column(Float, nullable=True)
    keyword_score = Column(Float, nullable=True)
    tone_score = Column(Float, nullable=True)
    impact_score = Column(Float, nullable=True)
    clarity_score = Column(Float, nullable=True)
    ats_keywords_found = Column(JSON, nullable=True)
    ats_keywords_missing = Column(JSON, nullable=True)

    # Feedback
    strengths = Column(JSON, nullable=True)  # List of strengths
    weaknesses = Column(JSON, nullable=True)  # List of weaknesses
    suggestions = Column(JSON, nullable=True)  # List of improvement suggestions

    # Comparison
    vs_job_description = Column(JSON, nullable=True)  # Match analysis vs JD

    analyzed_at = Column(DateTime(timezone=True), server_default=func.now())
    analysis_model = Column(String, nullable=True)