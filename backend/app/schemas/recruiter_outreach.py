"""Pydantic schemas for Recruiter Outreach models."""
from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field, EmailStr
from enum import Enum

from app.models.recruiter_outreach import OutreachChannel, OutreachDirection, OutreachStatus, OutreachType


class RecruiterInteractionBase(BaseModel):
    company_contact_id: int
    job_id: Optional[int] = None
    channel: OutreachChannel
    direction: OutreachDirection
    outreach_type: OutreachType = OutreachType.INITIAL_CONTACT
    subject: Optional[str] = None
    body: Optional[str] = None
    attachments: Optional[List[Dict[str, Any]]] = None


class RecruiterInteractionCreate(RecruiterInteractionBase):
    pass


class RecruiterInteractionUpdate(BaseModel):
    subject: Optional[str] = None
    body: Optional[str] = None
    attachments: Optional[List[Dict[str, Any]]] = None
    status: Optional[OutreachStatus] = None
    sent_at: Optional[datetime] = None
    delivered_at: Optional[datetime] = None
    opened_at: Optional[datetime] = None
    replied_at: Optional[datetime] = None
    thread_id: Optional[str] = None
    in_reply_to_id: Optional[int] = None
    message_id: Optional[str] = None
    external_id: Optional[str] = None
    tracking_pixel_id: Optional[str] = None
    click_tracking_ids: Optional[List[str]] = None
    sentiment: Optional[str] = None
    intent: Optional[str] = None
    urgency: Optional[str] = None
    key_points: Optional[List[str]] = None
    action_items: Optional[List[str]] = None


class RecruiterInteractionResponse(RecruiterInteractionBase):
    id: int
    user_id: int
    status: OutreachStatus = OutreachStatus.DRAFT
    sent_at: Optional[datetime] = None
    delivered_at: Optional[datetime] = None
    opened_at: Optional[datetime] = None
    replied_at: Optional[datetime] = None
    thread_id: Optional[str] = None
    in_reply_to_id: Optional[int] = None
    message_id: Optional[str] = None
    external_id: Optional[str] = None
    tracking_pixel_id: Optional[str] = None
    click_tracking_ids: Optional[List[str]] = None
    sentiment: Optional[str] = None
    intent: Optional[str] = None
    urgency: Optional[str] = None
    key_points: Optional[List[str]] = None
    action_items: Optional[List[str]] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class OutreachSequenceBase(BaseModel):
    name: str
    description: Optional[str] = None
    target_contact_ids: Optional[List[int]] = None
    target_job_id: Optional[int] = None
    steps: List[Dict[str, Any]]
    max_steps: int = 5
    stop_on_reply: bool = True
    stop_on_bounce: bool = True
    timezone: str = "UTC"
    send_window_start: str = "09:00"
    send_window_end: str = "17:00"
    exclude_weekends: bool = True


class OutreachSequenceCreate(OutreachSequenceBase):
    pass


class OutreachSequenceUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    target_contact_ids: Optional[List[int]] = None
    target_job_id: Optional[int] = None
    steps: Optional[List[Dict[str, Any]]] = None
    max_steps: Optional[int] = None
    stop_on_reply: Optional[bool] = None
    stop_on_bounce: Optional[bool] = None
    timezone: Optional[str] = None
    send_window_start: Optional[str] = None
    send_window_end: Optional[str] = None
    exclude_weekends: Optional[bool] = None
    active: Optional[bool] = None


class OutreachSequenceResponse(OutreachSequenceBase):
    id: int
    user_id: int
    active: bool = True
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    total_contacts: int = 0
    sent_count: int = 0
    opened_count: int = 0
    replied_count: int = 0
    bounced_count: int = 0
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class OutreachSequenceStepBase(BaseModel):
    sequence_id: int
    company_contact_id: int
    step_number: int
    channel: OutreachChannel
    template_id: Optional[int] = None


class OutreachSequenceStepCreate(OutreachSequenceStepBase):
    pass


class OutreachSequenceStepUpdate(BaseModel):
    status: Optional[str] = None
    template_id: Optional[int] = None
    scheduled_at: Optional[datetime] = None
    sent_at: Optional[datetime] = None
    interaction_id: Optional[int] = None
    skipped_reason: Optional[str] = None
    error_message: Optional[str] = None


class OutreachSequenceStepResponse(OutreachSequenceStepBase):
    id: int
    status: str = "pending"
    scheduled_at: Optional[datetime] = None
    sent_at: Optional[datetime] = None
    interaction_id: Optional[int] = None
    skipped_reason: Optional[str] = None
    error_message: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class OutreachTemplateBase(BaseModel):
    name: str
    description: Optional[str] = None
    outreach_type: OutreachType = OutreachType.INITIAL_CONTACT
    channel: OutreachChannel = OutreachChannel.EMAIL
    subject_template: Optional[str] = None
    body_template: str
    placeholders: Optional[Dict[str, Dict[str, Any]]] = None
    default_delay_days: int = 0


class OutreachTemplateCreate(OutreachTemplateBase):
    pass


class OutreachTemplateUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    outreach_type: Optional[OutreachType] = None
    channel: Optional[OutreachChannel] = None
    subject_template: Optional[str] = None
    body_template: Optional[str] = None
    placeholders: Optional[Dict[str, Dict[str, Any]]] = None
    default_delay_days: Optional[int] = None


class OutreachTemplateResponse(OutreachTemplateBase):
    id: int
    user_id: int
    usage_count: int = 0
    open_rate: float = 0.0
    reply_rate: float = 0.0
    is_system: bool = False
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class OutreachAnalyticsBase(BaseModel):
    date: datetime
    email_sent: int = 0
    email_opened: int = 0
    email_replied: int = 0
    email_bounced: int = 0
    linkedin_sent: int = 0
    linkedin_replied: int = 0
    initial_sent: int = 0
    followup_sent: int = 0
    overall_open_rate: float = 0.0
    overall_reply_rate: float = 0.0
    top_template_id: Optional[int] = None
    top_contact_id: Optional[int] = None


class OutreachAnalyticsResponse(OutreachAnalyticsBase):
    id: int
    user_id: int
    created_at: datetime

    class Config:
        from_attributes = True


class ContactRelationshipBase(BaseModel):
    company_contact_id: int
    relationship_strength: float = Field(default=0.0, ge=0, le=100)
    trust_level: str = "unknown"
    responsiveness: str = "unknown"
    personal_notes: Optional[str] = None
    tags: Optional[List[str]] = None
    preferred_channel: Optional[OutreachChannel] = None
    preferred_time: Optional[str] = None
    do_not_contact: bool = False
    unsubscribe_reason: Optional[str] = None


class ContactRelationshipCreate(ContactRelationshipBase):
    pass


class ContactRelationshipUpdate(BaseModel):
    relationship_strength: Optional[float] = Field(None, ge=0, le=100)
    trust_level: Optional[str] = None
    responsiveness: Optional[str] = None
    personal_notes: Optional[str] = None
    tags: Optional[List[str]] = None
    preferred_channel: Optional[OutreachChannel] = None
    preferred_time: Optional[str] = None
    do_not_contact: Optional[bool] = None
    unsubscribe_reason: Optional[str] = None


class ContactRelationshipResponse(ContactRelationshipBase):
    id: int
    user_id: int
    total_interactions: int = 0
    outbound_count: int = 0
    inbound_count: int = 0
    last_interaction_at: Optional[datetime] = None
    last_inbound_at: Optional[datetime] = None
    last_outbound_at: Optional[datetime] = None
    interviews_scheduled: int = 0
    referrals_given: int = 0
    introductions_made: int = 0
    jobs_referred: int = 0
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True