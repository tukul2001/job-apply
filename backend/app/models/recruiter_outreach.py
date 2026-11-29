"""Recruiter Outreach models for communication management and tracking."""
import enum
from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, JSON, Text, Boolean, Float, Enum as SQLEnum, UniqueConstraint, Index
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship

from app.core.database import Base


class OutreachChannel(str, enum.Enum):
    EMAIL = "email"
    LINKEDIN = "linkedin"
    PHONE = "phone"
    IN_PERSON = "in_person"
    PORTAL = "portal"
    OTHER = "other"


class OutreachDirection(str, enum.Enum):
    OUTBOUND = "outbound"
    INBOUND = "inbound"


class OutreachStatus(str, enum.Enum):
    DRAFT = "draft"
    SCHEDULED = "scheduled"
    SENT = "sent"
    DELIVERED = "delivered"
    OPENED = "opened"
    REPLIED = "replied"
    BOUNCED = "bounced"
    FAILED = "failed"
    ARCHIVED = "archived"


class OutreachType(str, enum.Enum):
    INITIAL_CONTACT = "initial_contact"
    FOLLOW_UP = "follow_up"
    RESUME_SHARE = "resume_share"
    INTERVIEW_REQUEST = "interview_request"
    THANK_YOU = "thank_you"
    REFERRAL_REQUEST = "referral_request"
    NETWORKING = "networking"
    STATUS_UPDATE = "status_update"
    OTHER = "other"


class RecruiterInteraction(Base):
    """Complete record of all interactions with a recruiter/contact."""
    __tablename__ = "recruiter_interactions"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    company_contact_id = Column(Integer, ForeignKey("company_contacts.id"), index=True, nullable=False)
    job_id = Column(Integer, ForeignKey("normalized_jobs.id"), index=True, nullable=True)

    # Interaction details
    channel = Column(SQLEnum(OutreachChannel), nullable=False)
    direction = Column(SQLEnum(OutreachDirection), nullable=False)
    outreach_type = Column(SQLEnum(OutreachType), default=OutreachType.INITIAL_CONTACT)

    # Content
    subject = Column(String, nullable=True)
    body = Column(Text, nullable=True)
    attachments = Column(JSON, nullable=True)  # List of attachment info

    # Tracking
    status = Column(SQLEnum(OutreachStatus), default=OutreachStatus.DRAFT, index=True)
    sent_at = Column(DateTime(timezone=True), nullable=True)
    delivered_at = Column(DateTime(timezone=True), nullable=True)
    opened_at = Column(DateTime(timezone=True), nullable=True)
    replied_at = Column(DateTime(timezone=True), nullable=True)

    # Threading
    thread_id = Column(String, nullable=True, index=True)  # For email threading
    in_reply_to_id = Column(Integer, ForeignKey("recruiter_interactions.id"), nullable=True, index=True)
    message_id = Column(String, nullable=True)  # Email Message-ID

    # Metadata
    external_id = Column(String, nullable=True)  # Provider-specific ID (Gmail, Outlook, LinkedIn)
    tracking_pixel_id = Column(String, nullable=True)  # For open tracking
    click_tracking_ids = Column(JSON, nullable=True)  # For link click tracking

    # AI Analysis
    sentiment = Column(String, nullable=True)  # positive, neutral, negative
    intent = Column(String, nullable=True)  # interested, not_interested, request_info, etc.
    urgency = Column(String, nullable=True)  # low, medium, high
    key_points = Column(JSON, nullable=True)  # Extracted key points
    action_items = Column(JSON, nullable=True)  # Identified action items

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    # Relationships
    in_reply_to = relationship("RecruiterInteraction", remote_side=[id], backref="replies")

    __table_args__ = (
        Index('ix_recruiter_interaction_user_contact', 'user_id', 'company_contact_id'),
        Index('ix_recruiter_interaction_thread', 'thread_id'),
        Index('ix_recruiter_interaction_status', 'status'),
        Index('ix_recruiter_interaction_sent', 'sent_at'),
    )


class OutreachSequence(Base):
    """Automated outreach sequences/campaigns."""
    __tablename__ = "outreach_sequences"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    name = Column(String, nullable=False)
    description = Column(Text, nullable=True)

    # Targeting
    target_contact_ids = Column(JSON, nullable=True)  # List of company_contact_ids
    target_job_id = Column(Integer, ForeignKey("normalized_jobs.id"), nullable=True, index=True)

    # Sequence config
    steps = Column(JSON, nullable=False)  # List of {step_number, channel, template_id, delay_days, conditions}
    max_steps = Column(Integer, default=5)
    stop_on_reply = Column(Boolean, default=True)
    stop_on_bounce = Column(Boolean, default=True)

    # Scheduling
    timezone = Column(String, default="UTC")
    send_window_start = Column(String, default="09:00")  # HH:MM
    send_window_end = Column(String, default="17:00")  # HH:MM
    exclude_weekends = Column(Boolean, default=True)

    # Status
    active = Column(Boolean, default=False)
    started_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)

    # Stats
    total_contacts = Column(Integer, default=0)
    sent_count = Column(Integer, default=0)
    opened_count = Column(Integer, default=0)
    replied_count = Column(Integer, default=0)
    bounced_count = Column(Integer, default=0)

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())


class OutreachSequenceStep(Base):
    """Individual step execution in an outreach sequence."""
    __tablename__ = "outreach_sequence_steps"

    id = Column(Integer, primary_key=True, index=True)
    sequence_id = Column(Integer, ForeignKey("outreach_sequences.id"), index=True, nullable=False)
    company_contact_id = Column(Integer, ForeignKey("company_contacts.id"), index=True, nullable=False)

    # Step info
    step_number = Column(Integer, nullable=False)
    channel = Column(SQLEnum(OutreachChannel), nullable=False)
    template_id = Column(Integer, ForeignKey("outreach_templates.id"), nullable=True, index=True)

    # Execution
    status = Column(String, default="pending")  # pending, scheduled, sent, skipped, failed
    scheduled_at = Column(DateTime(timezone=True), nullable=True)
    sent_at = Column(DateTime(timezone=True), nullable=True)
    interaction_id = Column(Integer, ForeignKey("recruiter_interactions.id"), nullable=True, index=True)

    # Skip reasons
    skipped_reason = Column(String, nullable=True)  # replied, bounced, unsubscribed, manual
    error_message = Column(Text, nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())


class OutreachTemplate(Base):
    """Reusable outreach templates."""
    __tablename__ = "outreach_templates"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=True)
    name = Column(String, nullable=False)
    description = Column(Text, nullable=True)
    outreach_type = Column(SQLEnum(OutreachType), default=OutreachType.INITIAL_CONTACT)
    channel = Column(SQLEnum(OutreachChannel), default=OutreachChannel.EMAIL)

    # Template content with placeholders
    subject_template = Column(String, nullable=True)
    body_template = Column(Text, nullable=False)
    placeholders = Column(JSON, nullable=True)  # {field: {label, required, example}}

    # Defaults
    default_delay_days = Column(Integer, default=0)

    # Tracking
    usage_count = Column(Integer, default=0)
    open_rate = Column(Float, default=0.0)
    reply_rate = Column(Float, default=0.0)
    is_system = Column(Boolean, default=False)

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())


class OutreachAnalytics(Base):
    """Aggregated analytics for outreach performance."""
    __tablename__ = "outreach_analytics"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    date = Column(DateTime(timezone=True), index=True, nullable=False)  # Daily aggregation

    # Channel breakdown
    email_sent = Column(Integer, default=0)
    email_opened = Column(Integer, default=0)
    email_replied = Column(Integer, default=0)
    email_bounced = Column(Integer, default=0)
    linkedin_sent = Column(Integer, default=0)
    linkedin_replied = Column(Integer, default=0)

    # Type breakdown
    initial_sent = Column(Integer, default=0)
    followup_sent = Column(Integer, default=0)

    # Rates
    overall_open_rate = Column(Float, default=0.0)
    overall_reply_rate = Column(Float, default=0.0)

    # Top performers
    top_template_id = Column(Integer, nullable=True)
    top_contact_id = Column(Integer, nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (
        UniqueConstraint('user_id', 'date', name='uq_outreach_analytics_user_date'),
    )


class ContactRelationship(Base):
    """Relationship tracking with recruiters/contacts."""
    __tablename__ = "contact_relationships"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    company_contact_id = Column(Integer, ForeignKey("company_contacts.id"), index=True, nullable=False)

    # Relationship metrics
    relationship_strength = Column(Float, default=0.0)  # 0-100
    trust_level = Column(String, default="unknown")  # unknown, low, medium, high
    responsiveness = Column(String, default="unknown")  # unknown, slow, medium, fast

    # Interaction summary
    total_interactions = Column(Integer, default=0)
    outbound_count = Column(Integer, default=0)
    inbound_count = Column(Integer, default=0)
    last_interaction_at = Column(DateTime(timezone=True), nullable=True)
    last_inbound_at = Column(DateTime(timezone=True), nullable=True)
    last_outbound_at = Column(DateTime(timezone=True), nullable=True)

    # Outcomes
    interviews_scheduled = Column(Integer, default=0)
    referrals_given = Column(Integer, default=0)
    introductions_made = Column(Integer, default=0)
    jobs_referred = Column(Integer, default=0)

    # Notes
    personal_notes = Column(Text, nullable=True)
    tags = Column(JSON, nullable=True)  # List of tags

    # Preferences
    preferred_channel = Column(SQLEnum(OutreachChannel), nullable=True)
    preferred_time = Column(String, nullable=True)  # HH:MM in contact's timezone
    do_not_contact = Column(Boolean, default=False)
    unsubscribe_reason = Column(String, nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    __table_args__ = (
        UniqueConstraint('user_id', 'company_contact_id', name='uq_contact_relationship_user_contact'),
        Index('ix_contact_relationship_strength', 'relationship_strength'),
    )