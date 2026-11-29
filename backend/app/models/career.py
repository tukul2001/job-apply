from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Text, JSON
from sqlalchemy.sql import func
from app.core.database import Base


class CoverLetter(Base):
    __tablename__ = "cover_letters"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    job_id = Column(Integer, ForeignKey("normalized_jobs.id"), index=True, nullable=False)
    resume_id = Column(Integer, ForeignKey("resumes.id"), index=True, nullable=True)
    body = Column(Text, nullable=False)
    source = Column(String, default="deterministic")  # deterministic | llm:<provider>
    notes = Column(String)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
