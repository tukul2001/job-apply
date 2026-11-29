"""Email Intelligence models for Gmail/Outlook integration, classification, and parsing."""
import enum
from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, JSON, Text, Boolean, Float, Enum as SQLEnum, LargeBinary, UniqueConstraint, Index
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship

from app.core.database import Base


class EmailProvider(str, enum.Enum):
    GMAIL = "gmail"
    OUTLOOK = "outlook"
    IMAP = "imap"
    EXCHANGE = "exchange"


class EmailFolder(str, enum.Enum):
    INBOX = "inbox"
    SENT = "sent"
    DRAFTS = "drafts"
    SPAM = "spam"
    TRASH = "trash"
    ARCHIVE = "archive"
    IMPORTANT = "important"
    STARRED = "starred"


class EmailClassification(str, enum.Enum):
    JOB_APPLICATION_CONFIRMATION = "job_application_confirmation"
    INTERVIEW_INVITATION = "interview_invitation"
    INTERVIEW_SCHEDULING = "interview_scheduling"
    INTERVIEW_REMINDER = "interview_reminder"
    INTERVIEW_CANCELLATION = "interview_cancellation"
    REJECTION = "rejection"
    OFFER = "offer"
    RECRUITER_OUTREACH = "recruiter_outreach"
    REFERRAL = "referral"
    NETWORKING = "networking"
    COMPANY_NEWS = "company_news"
    JOB_ALERT = "job_alert"
    NEWSLETTER = "newsletter"
    SPAM = "spam"
    PERSONAL = "personal"
    OTHER = "other"
    UNKNOWN = "unknown"


class EmailSyncStatus(str, enum.Enum):
    PENDING = "pending"
    SYNCING = "syncing"
    COMPLETED = "completed"
    FAILED = "failed"
    PARTIAL = "partial"


class EmailAccount(Base):
    """User's connected email accounts."""
    __tablename__ = "email_accounts"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)

    # Account info
    provider = Column(SQLEnum(EmailProvider), nullable=False, index=True)
    email_address = Column(String, nullable=False, index=True)
    display_name = Column(String, nullable=True)

    # OAuth tokens (encrypted)
    access_token_encrypted = Column(LargeBinary, nullable=True)
    refresh_token_encrypted = Column(LargeBinary, nullable=True)
    token_expires_at = Column(DateTime(timezone=True), nullable=True)
    scopes = Column(JSON, nullable=True)  # Granted OAuth scopes

    # Sync settings
    sync_enabled = Column(Boolean, default=True)
    sync_folders = Column(JSON, nullable=True)  # List of folders to sync
    sync_frequency_minutes = Column(Integer, default=15)
    last_sync_at = Column(DateTime(timezone=True), nullable=True)
    last_sync_status = Column(SQLEnum(EmailSyncStatus), default=EmailSyncStatus.PENDING)
    last_sync_error = Column(Text, nullable=True)
    emails_synced_total = Column(Integer, default=0)

    # Classification settings
    auto_classify = Column(Boolean, default=True)
    auto_extract_job_info = Column(Boolean, default=True)
    auto_create_interactions = Column(Boolean, default=True)

    # Status
    active = Column(Boolean, default=True)
    connection_error = Column(Text, nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    __table_args__ = (
        UniqueConstraint('user_id', 'email_address', name='uq_email_account_user_email'),
    )


class EmailMessage(Base):
    """Synced email messages with classification and extracted data."""
    __tablename__ = "email_messages"

    id = Column(Integer, primary_key=True, index=True)
    email_account_id = Column(Integer, ForeignKey("email_accounts.id"), index=True, nullable=False)

    # Message identifiers
    message_id = Column(String, nullable=False, index=True)  # Email Message-ID header
    thread_id = Column(String, nullable=True, index=True)  # Gmail thread ID or Outlook conversation ID
    in_reply_to = Column(String, nullable=True)  # In-Reply-To header
    references = Column(JSON, nullable=True)  # References header

    # Basic fields
    folder = Column(SQLEnum(EmailFolder), default=EmailFolder.INBOX, index=True)
    subject = Column(String, nullable=True)
    from_address = Column(String, nullable=False, index=True)
    from_name = Column(String, nullable=True)
    to_addresses = Column(JSON, nullable=True)  # List of {email, name}
    cc_addresses = Column(JSON, nullable=True)
    bcc_addresses = Column(JSON, nullable=True)
    reply_to = Column(String, nullable=True)

    # Content
    body_text = Column(Text, nullable=True)
    body_html = Column(Text, nullable=True)
    snippet = Column(String, nullable=True)  # Preview snippet

    # Attachments
    has_attachments = Column(Boolean, default=False)
    attachments = Column(JSON, nullable=True)  # List of {filename, mime_type, size, content_id}

    # Dates
    sent_at = Column(DateTime(timezone=True), nullable=True, index=True)
    received_at = Column(DateTime(timezone=True), nullable=True, index=True)

    # Flags
    is_read = Column(Boolean, default=False, index=True)
    is_starred = Column(Boolean, default=False)
    is_important = Column(Boolean, default=False)
    labels = Column(JSON, nullable=True)  # Gmail labels or Outlook categories

    # Classification
    classification = Column(SQLEnum(EmailClassification), default=EmailClassification.UNKNOWN, index=True)
    classification_confidence = Column(Float, default=0.0)
    classification_model = Column(String, nullable=True)
    classified_at = Column(DateTime(timezone=True), nullable=True)

    # Extracted job information
    extracted_company = Column(String, nullable=True, index=True)
    extracted_job_title = Column(String, nullable=True)
    extracted_job_id = Column(String, nullable=True)  # Job posting ID if mentioned
    extracted_interview_info = Column(JSON, nullable=True)  # {date, time, location, type, interviewers}
    extracted_application_info = Column(JSON, nullable=True)  # {company, role, status, reference_number}
    extracted_contact_info = Column(JSON, nullable=True)  # {name, email, phone, title, company}

    # Linked entities
    linked_job_id = Column(Integer, ForeignKey("normalized_jobs.id"), nullable=True, index=True)
    linked_application_id = Column(Integer, ForeignKey("applications.id"), nullable=True, index=True)
    linked_interaction_id = Column(Integer, ForeignKey("recruiter_interactions.id"), nullable=True, index=True)
    linked_company_contact_id = Column(Integer, ForeignKey("company_contacts.id"), nullable=True, index=True)

    # Processing
    processed = Column(Boolean, default=False)
    processed_at = Column(DateTime(timezone=True), nullable=True)
    processing_error = Column(Text, nullable=True)

    # Raw data (for debugging)
    raw_headers = Column(JSON, nullable=True)
    raw_size = Column(Integer, nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    __table_args__ = (
        UniqueConstraint('email_account_id', 'message_id', name='uq_email_message_account_message'),
        Index('ix_email_message_thread', 'thread_id'),
        Index('ix_email_message_classification', 'classification'),
        Index('ix_email_message_received', 'received_at'),
        Index('ix_email_message_from', 'from_address'),
    )


class EmailClassificationRule(Base):
    """User-defined rules for email classification."""
    __tablename__ = "email_classification_rules"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    name = Column(String, nullable=False)
    description = Column(Text, nullable=True)

    # Conditions (all must match)
    from_contains = Column(JSON, nullable=True)  # List of strings to match in from
    from_domain = Column(JSON, nullable=True)  # List of domains
    subject_contains = Column(JSON, nullable=True)  # List of strings in subject
    body_contains = Column(JSON, nullable=True)  # List of strings in body
    has_attachments = Column(Boolean, nullable=True)

    # Actions
    classification = Column(SQLEnum(EmailClassification), nullable=False)
    apply_label = Column(String, nullable=True)
    mark_read = Column(Boolean, default=False)
    mark_important = Column(Boolean, default=False)
    forward_to = Column(String, nullable=True)
    create_interaction = Column(Boolean, default=False)

    # Priority (higher runs first)
    priority = Column(Integer, default=0)
    active = Column(Boolean, default=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())


class EmailSyncLog(Base):
    """Log of email sync operations."""
    __tablename__ = "email_sync_logs"

    id = Column(Integer, primary_key=True, index=True)
    email_account_id = Column(Integer, ForeignKey("email_accounts.id"), index=True, nullable=False)

    # Sync details
    status = Column(SQLEnum(EmailSyncStatus), nullable=False)
    folders_synced = Column(JSON, nullable=True)
    messages_fetched = Column(Integer, default=0)
    messages_new = Column(Integer, default=0)
    messages_updated = Column(Integer, default=0)
    messages_deleted = Column(Integer, default=0)
    errors = Column(JSON, nullable=True)  # List of errors

    # Timing
    started_at = Column(DateTime(timezone=True), server_default=func.now())
    completed_at = Column(DateTime(timezone=True), nullable=True)
    duration_ms = Column(Integer, nullable=True)

    # Cursor for incremental sync
    sync_cursor = Column(String, nullable=True)  # Provider-specific cursor/token


class EmailTemplate(Base):
    """Email templates for quick replies."""
    __tablename__ = "email_templates"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    name = Column(String, nullable=False)
    description = Column(Text, nullable=True)

    # Template content
    subject_template = Column(String, nullable=True)
    body_template = Column(Text, nullable=False)
    placeholders = Column(JSON, nullable=True)  # {field: {label, required, example}}

    # Context
    for_classification = Column(SQLEnum(EmailClassification), nullable=True)
    is_default = Column(Boolean, default=False)

    usage_count = Column(Integer, default=0)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())


class CalendarEvent(Base):
    """Calendar events synced from Google/Outlook calendar."""
    __tablename__ = "calendar_events"

    id = Column(Integer, primary_key=True, index=True)
    email_account_id = Column(Integer, ForeignKey("email_accounts.id"), index=True, nullable=False)

    # Event identifiers
    event_id = Column(String, nullable=False, index=True)  # Provider event ID
    ical_uid = Column(String, nullable=True, index=True)

    # Basic info
    summary = Column(String, nullable=False)
    description = Column(Text, nullable=True)
    location = Column(String, nullable=True)
    conference_link = Column(String, nullable=True)  # Meet, Teams, Zoom link

    # Time
    start_time = Column(DateTime(timezone=True), nullable=False, index=True)
    end_time = Column(DateTime(timezone=True), nullable=False)
    timezone = Column(String, default="UTC")
    all_day = Column(Boolean, default=False)
    recurrence_rule = Column(String, nullable=True)  # RRULE

    # Attendees
    organizer_email = Column(String, nullable=True)
    organizer_name = Column(String, nullable=True)
    attendees = Column(JSON, nullable=True)  # List of {email, name, status, required}

    # Status
    status = Column(String, default="confirmed")  # confirmed, tentative, cancelled
    transparency = Column(String, default="opaque")  # opaque, transparent

    # Linking
    linked_interaction_id = Column(Integer, ForeignKey("recruiter_interactions.id"), nullable=True, index=True)
    linked_job_id = Column(Integer, ForeignKey("normalized_jobs.id"), nullable=True, index=True)
    linked_application_id = Column(Integer, ForeignKey("applications.id"), nullable=True, index=True)

    # Metadata
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    synced_at = Column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        UniqueConstraint('email_account_id', 'event_id', name='uq_calendar_event_account_event'),
        Index('ix_calendar_event_start', 'start_time'),
    )