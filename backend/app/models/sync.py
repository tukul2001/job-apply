"""Models for sync services - Notion, Gmail, etc."""
from sqlalchemy import Column, Integer, String, DateTime, JSON, Boolean, Text, ForeignKey
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship

from app.core.database import Base


class NotionSyncConfig(Base):
    """Configuration for Notion integration."""
    __tablename__ = "notion_sync_configs"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, unique=True)
    access_token = Column(String, nullable=True)  # Encrypted at rest
    database_id = Column(String, nullable=True)  # Jobs database ID
    last_synced_at = Column(DateTime(timezone=True), nullable=True)
    sync_enabled = Column(Boolean, default=False)

    # Sync settings
    sync_frequency_minutes = Column(Integer, default=60)
    include_applied = Column(Boolean, default=True)
    include_interview = Column(Boolean, default=True)

    # Metadata
    error_message = Column(String, nullable=True)
    last_sync_status = Column(String, nullable=True)  # success, failed, in_progress
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    user = relationship("User", back_populates="notion_config")


class GmailSyncConfig(Base):
    """Configuration for Gmail integration."""
    __tablename__ = "gmail_sync_configs"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, unique=True)
    refresh_token = Column(String, nullable=True)  # Encrypted at rest

    # Sync settings
    sync_inbox = Column(Boolean, default=True)
    sync_labels = Column(JSON, nullable=True)  # Labels to sync: ["applications", "interviews"]

    # Gmail-specific
    label_ids = Column(JSON, nullable=True)  # Gmail label IDs to watch
    query_filter = Column(String, default="label:inbox has:attachment")  # Gmail search query

    # Status
    last_synced_at = Column(DateTime(timezone=True), nullable=True)
    last_error = Column(String, nullable=True)
    sync_enabled = Column(Boolean, default=False)

    # Token refresh
    token_expires_at = Column(DateTime(timezone=True), nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    user = relationship("User", back_populates="gmail_config")


class SyncJob(Base):
    """Record of a sync operation (Notion, Gmail, etc.)."""
    __tablename__ = "sync_jobs"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    sync_type = Column(String, nullable=False)  # notion, gmail

    # Sync details
    job_ids_processed = Column(JSON, nullable=True)  # IDs of jobs/applications synced
    messages_synced = Column(Integer, default=0)

    # Status
    status = Column(String, default="pending")  # pending, in_progress, completed, failed
    started_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    error_message = Column(String, nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    user = relationship("User", back_populates="sync_jobs")

    __table_args__ = (
        {"sqlite_autoincrement": True},
    )