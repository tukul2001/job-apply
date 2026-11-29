"""Pydantic schemas for Email Intelligence models."""
from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field, EmailStr
from enum import Enum

from app.models.email_intelligence import EmailProvider, EmailFolder, EmailClassification, EmailSyncStatus


class EmailAccountBase(BaseModel):
    provider: EmailProvider
    email_address: EmailStr
    display_name: Optional[str] = None
    sync_enabled: bool = True
    sync_folders: Optional[List[str]] = None
    sync_frequency_minutes: int = 15
    auto_classify: bool = True
    auto_extract_job_info: bool = True
    auto_create_interactions: bool = True


class EmailAccountCreate(EmailAccountBase):
    access_token: str
    refresh_token: Optional[str] = None
    token_expires_at: Optional[datetime] = None
    scopes: Optional[List[str]] = None


class EmailAccountUpdate(BaseModel):
    provider: Optional[EmailProvider] = None
    email_address: Optional[EmailStr] = None
    display_name: Optional[str] = None
    sync_enabled: Optional[bool] = None
    sync_folders: Optional[List[str]] = None
    sync_frequency_minutes: Optional[int] = None
    auto_classify: Optional[bool] = None
    auto_extract_job_info: Optional[bool] = None
    auto_create_interactions: Optional[bool] = None
    active: Optional[bool] = None


class EmailAccountResponse(EmailAccountBase):
    id: int
    user_id: int
    last_sync_at: Optional[datetime] = None
    last_sync_status: EmailSyncStatus = EmailSyncStatus.PENDING
    last_sync_error: Optional[str] = None
    emails_synced_total: int = 0
    active: bool = True
    connection_error: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class EmailMessageBase(BaseModel):
    message_id: str
    thread_id: Optional[str] = None
    in_reply_to: Optional[str] = None
    references: Optional[List[str]] = None
    folder: EmailFolder = EmailFolder.INBOX
    subject: Optional[str] = None
    from_address: EmailStr
    from_name: Optional[str] = None
    to_addresses: Optional[List[Dict[str, str]]] = None
    cc_addresses: Optional[List[Dict[str, str]]] = None
    bcc_addresses: Optional[List[Dict[str, str]]] = None
    reply_to: Optional[str] = None
    body_text: Optional[str] = None
    body_html: Optional[str] = None
    snippet: Optional[str] = None
    has_attachments: bool = False
    attachments: Optional[List[Dict[str, Any]]] = None
    sent_at: Optional[datetime] = None
    received_at: Optional[datetime] = None
    is_read: bool = False
    is_starred: bool = False
    is_important: bool = False
    labels: Optional[List[str]] = None
    classification: EmailClassification = EmailClassification.UNKNOWN
    classification_confidence: float = 0.0
    classification_model: Optional[str] = None
    extracted_company: Optional[str] = None
    extracted_job_title: Optional[str] = None
    extracted_job_id: Optional[str] = None
    extracted_interview_info: Optional[Dict[str, Any]] = None
    extracted_application_info: Optional[Dict[str, Any]] = None
    extracted_contact_info: Optional[Dict[str, Any]] = None
    linked_job_id: Optional[int] = None
    linked_application_id: Optional[int] = None
    linked_interaction_id: Optional[int] = None
    linked_company_contact_id: Optional[int] = None


class EmailMessageCreate(EmailMessageBase):
    email_account_id: int


class EmailMessageUpdate(BaseModel):
    folder: Optional[EmailFolder] = None
    subject: Optional[str] = None
    is_read: Optional[bool] = None
    is_starred: Optional[bool] = None
    is_important: Optional[bool] = None
    labels: Optional[List[str]] = None
    classification: Optional[EmailClassification] = None
    classification_confidence: Optional[float] = None
    classification_model: Optional[str] = None
    extracted_company: Optional[str] = None
    extracted_job_title: Optional[str] = None
    extracted_job_id: Optional[str] = None
    extracted_interview_info: Optional[Dict[str, Any]] = None
    extracted_application_info: Optional[Dict[str, Any]] = None
    extracted_contact_info: Optional[Dict[str, Any]] = None
    linked_job_id: Optional[int] = None
    linked_application_id: Optional[int] = None
    linked_interaction_id: Optional[int] = None
    linked_company_contact_id: Optional[int] = None
    processed: Optional[bool] = None
    processing_error: Optional[str] = None


class EmailMessageResponse(EmailMessageBase):
    id: int
    email_account_id: int
    classified_at: Optional[datetime] = None
    processed: bool = False
    processed_at: Optional[datetime] = None
    processing_error: Optional[str] = None
    raw_headers: Optional[Dict[str, Any]] = None
    raw_size: Optional[int] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class EmailClassificationRuleBase(BaseModel):
    name: str
    description: Optional[str] = None
    from_contains: Optional[List[str]] = None
    from_domain: Optional[List[str]] = None
    subject_contains: Optional[List[str]] = None
    body_contains: Optional[List[str]] = None
    has_attachments: Optional[bool] = None
    classification: EmailClassification
    apply_label: Optional[str] = None
    mark_read: bool = False
    mark_important: bool = False
    forward_to: Optional[str] = None
    create_interaction: bool = False
    priority: int = 0
    active: bool = True


class EmailClassificationRuleCreate(EmailClassificationRuleBase):
    pass


class EmailClassificationRuleUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    from_contains: Optional[List[str]] = None
    from_domain: Optional[List[str]] = None
    subject_contains: Optional[List[str]] = None
    body_contains: Optional[List[str]] = None
    has_attachments: Optional[bool] = None
    classification: Optional[EmailClassification] = None
    apply_label: Optional[str] = None
    mark_read: Optional[bool] = None
    mark_important: Optional[bool] = None
    forward_to: Optional[str] = None
    create_interaction: Optional[bool] = None
    priority: Optional[int] = None
    active: Optional[bool] = None


class EmailClassificationRuleResponse(EmailClassificationRuleBase):
    id: int
    user_id: int
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class EmailSyncLogBase(BaseModel):
    email_account_id: int
    status: EmailSyncStatus
    folders_synced: Optional[List[str]] = None
    messages_fetched: int = 0
    messages_new: int = 0
    messages_updated: int = 0
    messages_deleted: int = 0
    errors: Optional[List[str]] = None
    sync_cursor: Optional[str] = None


class EmailSyncLogCreate(EmailSyncLogBase):
    pass


class EmailSyncLogResponse(EmailSyncLogBase):
    id: int
    started_at: datetime
    completed_at: Optional[datetime] = None
    duration_ms: Optional[int] = None

    class Config:
        from_attributes = True


class EmailTemplateBase(BaseModel):
    name: str
    description: Optional[str] = None
    subject_template: Optional[str] = None
    body_template: str
    placeholders: Optional[Dict[str, Dict[str, Any]]] = None
    for_classification: Optional[EmailClassification] = None
    is_default: bool = False


class EmailTemplateCreate(EmailTemplateBase):
    pass


class EmailTemplateUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    subject_template: Optional[str] = None
    body_template: Optional[str] = None
    placeholders: Optional[Dict[str, Dict[str, Any]]] = None
    for_classification: Optional[EmailClassification] = None
    is_default: Optional[bool] = None


class EmailTemplateResponse(EmailTemplateBase):
    id: int
    user_id: int
    usage_count: int = 0
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class CalendarEventBase(BaseModel):
    event_id: str
    ical_uid: Optional[str] = None
    summary: str
    description: Optional[str] = None
    location: Optional[str] = None
    conference_link: Optional[str] = None
    start_time: datetime
    end_time: datetime
    timezone: str = "UTC"
    all_day: bool = False
    recurrence_rule: Optional[str] = None
    organizer_email: Optional[str] = None
    organizer_name: Optional[str] = None
    attendees: Optional[List[Dict[str, Any]]] = None
    status: str = "confirmed"
    transparency: str = "opaque"
    linked_interaction_id: Optional[int] = None
    linked_job_id: Optional[int] = None
    linked_application_id: Optional[int] = None


class CalendarEventCreate(CalendarEventBase):
    email_account_id: int


class CalendarEventUpdate(BaseModel):
    summary: Optional[str] = None
    description: Optional[str] = None
    location: Optional[str] = None
    conference_link: Optional[str] = None
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    timezone: Optional[str] = None
    all_day: Optional[bool] = None
    recurrence_rule: Optional[str] = None
    organizer_email: Optional[str] = None
    organizer_name: Optional[str] = None
    attendees: Optional[List[Dict[str, Any]]] = None
    status: Optional[str] = None
    transparency: Optional[str] = None
    linked_interaction_id: Optional[int] = None
    linked_job_id: Optional[int] = None
    linked_application_id: Optional[int] = None


class CalendarEventResponse(CalendarEventBase):
    id: int
    email_account_id: int
    created_at: datetime
    updated_at: datetime
    synced_at: Optional[datetime] = None

    class Config:
        from_attributes = True