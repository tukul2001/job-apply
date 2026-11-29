"""Models for Portal Skill System - pluggable job entry sources."""
from sqlalchemy import Column, Integer, String, DateTime, JSON, Boolean, Text, ForeignKey
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship

from app.core.database import Base


class PortalSkill(Base):
    """A portal skill is a pluggable job entry source (scraper, API connector, etc.)."""
    __tablename__ = "portal_skills"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    name = Column(String, nullable=False)
    description = Column(Text, nullable=True)
    config = Column(JSON, nullable=False)  # Portal-specific configuration (selectors, params, etc.)

    # Portal type determines the implementation
    portal_type = Column(String, nullable=False, index=True)  # linkedin, indeed, notion, manual, etc.

    # Capability flags
    supports_search = Column(Boolean, default=True)
    supports_details = Column(Boolean, default=True)
    requires_auth = Column(Boolean, default=False)

    # Status
    is_active = Column(Boolean, default=True)
    last_synced_at = Column(DateTime(timezone=True), nullable=True)
    last_error = Column(String, nullable=True)

    # Metadata
    version = Column(String, default="1.0.0")
    tags = Column(JSON, nullable=True)  # List of user-defined tags
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    # Relationships
    user = relationship("User", back_populates="portal_skills")
    jobs = relationship("Job", back_populates="portal_skill", lazy="dynamic")

    __table_args__ = (
        {"sqlite_autoincrement": True},
    )