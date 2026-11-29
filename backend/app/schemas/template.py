"""Pydantic schemas for Template Registry."""
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class TemplateBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    template_type: str  # cv, cover_letter, application
    content: str
    content_format: str = "text"  # text, markdown, latex, html, jinja2
    description: Optional[str] = None
    supported_variables: Optional[List[str]] = None

    class Config:
        from_attributes = True


class TemplateCreate(TemplateBase):
    pass


class TemplateUpdate(BaseModel):
    name: Optional[str] = None
    content: Optional[str] = None
    content_format: Optional[str] = None
    description: Optional[str] = None
    supported_variables: Optional[List[str]] = None
    is_active: Optional[bool] = None

    class Config:
        from_attributes = True


class TemplateResponse(TemplateBase):
    id: int
    user_id: int
    is_default: bool
    version: str
    is_active: bool
    created_at: str
    updated_at: Optional[str] = None

    class Config:
        from_attributes = True