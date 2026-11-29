"""Pydantic schemas for Cover Letter models."""
from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field
from enum import Enum

from app.models.cover_letter import CoverLetterStatus, CoverLetterTone, CoverLetterTemplateType


class CoverLetterBase(BaseModel):
    job_id: Optional[int] = None
    resume_id: Optional[int] = None
    company_contact_id: Optional[int] = None
    template_type: CoverLetterTemplateType = CoverLetterTemplateType.STANDARD
    tone: CoverLetterTone = CoverLetterTone.PROFESSIONAL
    custom_instructions: Optional[str] = None
    subject: Optional[str] = None
    greeting: Optional[str] = None
    opening_paragraph: Optional[str] = None
    body_paragraphs: Optional[List[str]] = None
    closing_paragraph: Optional[str] = None
    sign_off: Optional[str] = None


class CoverLetterCreate(CoverLetterBase):
    pass


class CoverLetterUpdate(BaseModel):
    job_id: Optional[int] = None
    resume_id: Optional[int] = None
    company_contact_id: Optional[int] = None
    template_type: Optional[CoverLetterTemplateType] = None
    tone: Optional[CoverLetterTone] = None
    custom_instructions: Optional[str] = None
    subject: Optional[str] = None
    greeting: Optional[str] = None
    opening_paragraph: Optional[str] = None
    body_paragraphs: Optional[List[str]] = None
    closing_paragraph: Optional[str] = None
    sign_off: Optional[str] = None
    full_text: Optional[str] = None
    status: Optional[CoverLetterStatus] = None
    sent_via: Optional[str] = None
    response_received: Optional[bool] = None
    response_type: Optional[str] = None


class CoverLetterResponse(CoverLetterBase):
    id: int
    user_id: int
    full_text: Optional[str] = None
    status: CoverLetterStatus = CoverLetterStatus.DRAFT
    word_count: int = 0
    generation_model: Optional[str] = None
    generation_prompt: Optional[str] = None
    generation_tokens: Optional[int] = None
    generation_time_ms: Optional[int] = None
    ats_score: Optional[float] = None
    relevance_score: Optional[float] = None
    personalization_score: Optional[float] = None
    version: int = 1
    parent_version_id: Optional[int] = None
    sent_at: Optional[datetime] = None
    sent_via: Optional[str] = None
    response_received: bool = False
    response_type: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class CoverLetterTemplateBase(BaseModel):
    name: str
    description: Optional[str] = None
    template_type: CoverLetterTemplateType = CoverLetterTemplateType.STANDARD
    subject_template: Optional[str] = None
    greeting_template: Optional[str] = None
    opening_template: Optional[str] = None
    body_templates: Optional[List[Dict[str, Any]]] = None
    closing_template: Optional[str] = None
    sign_off_template: Optional[str] = None
    placeholders: Optional[Dict[str, Dict[str, Any]]] = None
    default_tone: CoverLetterTone = CoverLetterTone.PROFESSIONAL
    is_default: bool = False


class CoverLetterTemplateCreate(CoverLetterTemplateBase):
    pass


class CoverLetterTemplateUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    template_type: Optional[CoverLetterTemplateType] = None
    subject_template: Optional[str] = None
    greeting_template: Optional[str] = None
    opening_template: Optional[str] = None
    body_templates: Optional[List[Dict[str, Any]]] = None
    closing_template: Optional[str] = None
    sign_off_template: Optional[str] = None
    placeholders: Optional[Dict[str, Dict[str, Any]]] = None
    default_tone: Optional[CoverLetterTone] = None
    is_default: Optional[bool] = None


class CoverLetterTemplateResponse(CoverLetterTemplateBase):
    id: int
    user_id: int
    is_system: bool = False
    usage_count: int = 0
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class CoverLetterSnippetBase(BaseModel):
    name: str
    category: Optional[str] = None
    content: str
    placeholders: Optional[List[str]] = None
    tags: Optional[List[str]] = None


class CoverLetterSnippetCreate(CoverLetterSnippetBase):
    pass


class CoverLetterSnippetUpdate(BaseModel):
    name: Optional[str] = None
    category: Optional[str] = None
    content: Optional[str] = None
    placeholders: Optional[List[str]] = None
    tags: Optional[List[str]] = None


class CoverLetterSnippetResponse(CoverLetterSnippetBase):
    id: int
    user_id: int
    usage_count: int = 0
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class CoverLetterAnalysisBase(BaseModel):
    structure_score: Optional[float] = Field(None, ge=0, le=100)
    keyword_score: Optional[float] = Field(None, ge=0, le=100)
    tone_score: Optional[float] = Field(None, ge=0, le=100)
    impact_score: Optional[float] = Field(None, ge=0, le=100)
    clarity_score: Optional[float] = Field(None, ge=0, le=100)
    ats_keywords_found: Optional[List[str]] = None
    ats_keywords_missing: Optional[List[str]] = None
    strengths: Optional[List[str]] = None
    weaknesses: Optional[List[str]] = None
    suggestions: Optional[List[str]] = None
    vs_job_description: Optional[Dict[str, Any]] = None
    analysis_model: Optional[str] = None


class CoverLetterAnalysisCreate(CoverLetterAnalysisBase):
    cover_letter_id: int


class CoverLetterAnalysisResponse(CoverLetterAnalysisBase):
    id: int
    cover_letter_id: int
    analyzed_at: datetime

    class Config:
        from_attributes = True