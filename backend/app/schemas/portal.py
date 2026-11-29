"""Pydantic schemas for Portal Skill System."""
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class PortalSkillBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    description: Optional[str] = None
    portal_type: str  # linkedin, indeed, notion, manual, etc.
    config: Optional[Dict[str, Any]] = None

    # Capability flags
    supports_search: bool = True
    supports_details: bool = True
    requires_auth: bool = False

    # Status
    is_active: bool = True

    # Metadata
    tags: Optional[List[str]] = None

    class Config:
        from_attributes = True


class PortalSkillCreate(PortalSkillBase):
    pass


class PortalSkillResponse(PortalSkillBase):
    id: int
    user_id: int
    version: str
    created_at: str
    updated_at: Optional[str] = None

    class Config:
        from_attributes = True