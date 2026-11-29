"""Models for Custom Template Registry - user-defined CV/cover letter templates."""
from sqlalchemy import Column, Integer, String, DateTime, JSON, Boolean, Text, ForeignKey
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship

from app.core.database import Base


class TemplateRegistry(Base):
    """Registry for user-defined templates (CV, cover letter, application)."""
    __tablename__ = "template_registry"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    name = Column(String, nullable=False)

    # Template type
    template_type = Column(String, nullable=False, index=True)  # cv, cover_letter, application

    # Template content
    # For CV templates: can be plain text, markdown, LaTeX, or HTML
    # For cover letters: Jinja2-compatible template with variable placeholders
    content_format = Column(String, default="text")  # text, markdown, latex, html, jinja2

    # Template data (content or base64-encoded for binary formats)
    content = Column(Text, nullable=False)

    # Default templates are system-provided
    is_default = Column(Boolean, default=False)

    # Variables/parameters this template supports
    supported_variables = Column(JSON, nullable=True)  # List of variable names

    # Metadata
    description = Column(String, nullable=True)
    preview_enabled = Column(Boolean, default=True)
    version = Column(String, default="1.0.0")
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    # Relationships
    user = relationship("User", back_populates="templates")

    __table_args__ = (
        {"sqlite_autoincrement": True},
    )


# Add relationship to User model
# User.templates = relationship("TemplateRegistry", back_populates="user")