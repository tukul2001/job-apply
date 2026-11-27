import enum

from sqlalchemy import Boolean, Column, DateTime, Float, ForeignKey, Integer, String, JSON, Text
from sqlalchemy.sql import func

from app.core.database import Base


class ResumeStatus(str, enum.Enum):
    DRAFT = "DRAFT"
    PUBLISHED = "PUBLISHED"
    ARCHIVED = "ARCHIVED"


class Resume(Base):
    __tablename__ = "resumes"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True)
    title = Column(String, nullable=False)
    filename = Column(String, nullable=False)
    file_path = Column(String, nullable=False)  # storage-relative, never user-visible
    file_size = Column(Integer, default=0)
    status = Column(String, default=ResumeStatus.DRAFT.value)
    parsed_text = Column(Text, nullable=True)  # cached extraction
    parsed_skills = Column(JSON, nullable=True)  # deterministic skill scan
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())


class ResumeVersion(Base):
    """Immutable snapshots of a resume so tailoring experiments never mutate originals."""
    __tablename__ = "resume_versions"
    id = Column(Integer, primary_key=True, index=True)
    resume_id = Column(Integer, ForeignKey("resumes.id"), index=True)
    version = Column(Integer, nullable=False)
    content_text = Column(Text, nullable=True)
    content_json = Column(JSON, nullable=True)  # structured sections
    note = Column(String, nullable=True)  # e.g. "tailored for <job title>"
    created_at = Column(DateTime(timezone=True), server_default=func.now())
