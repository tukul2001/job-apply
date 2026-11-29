"""Integration models for job discovery providers and credentials."""
import enum
from datetime import datetime, timezone

from sqlalchemy import Column, Integer, String, DateTime, JSON, Boolean, Text, ForeignKey, UniqueConstraint, Index, Enum as SQLEnum
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship

from app.core.database import Base


class ProviderType(str, enum.Enum):
    """Supported job provider types."""
    LINKEDIN = "linkedin"
    INDEED = "indeed"
    GLASSDOOR = "glassdoor"
    HACKERRANK = "hackerrank"
    OTHER = "other"


class ProviderStatus(str, enum.Enum):
    """Provider enablement status."""
    ENABLED = "enabled"
    DISABLED = "disabled"
    ERROR = "error"


class JobProvider(Base):
    """Job provider configuration for external job board integrations."""
    __tablename__ = "job_providers"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False, index=True)  # Human-readable name
    source_type = Column(SQLEnum(ProviderType), nullable=False, unique=True, index=True)  # linkedin, indeed, etc.
    base_url = Column(String, nullable=True)  # Base API URL
    auth_type = Column(String, default="api_key")  # api_key, oauth2, bearer_token
    rate_limit_per_minute = Column(Integer, default=10)
    rate_limit_per_hour = Column(Integer, default=100)
    enabled = Column(Boolean, default=True, index=True)
    config = Column(JSON, nullable=True)  # Provider-specific configuration
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    # Relationships
    credentials = relationship("IntegrationCredential", back_populates="provider", cascade="all, delete-orphan")
    sync_logs = relationship("JobSyncLog", back_populates="provider", cascade="all, delete-orphan")

    __table_args__ = (
        Index('ix_jobprovider_name', 'name'),
        Index('ix_jobprovider_source_type', 'source_type'),
    )


class IntegrationCredential(Base):
    """Encrypted credentials for job provider API access."""
    __tablename__ = "integration_credentials"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    provider_id = Column(Integer, ForeignKey("job_providers.id"), nullable=False, index=True)
    credential_type = Column(String, nullable=False)  # api_key, oauth2_token, etc.
    key_name = Column(String, nullable=False)  # e.g., "api_key", "client_secret"
    encrypted_value = Column(Text, nullable=False)  # Fernet-encrypted value
    iv = Column(String, nullable=True)  # Initialization vector for encryption
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    # Relationships
    user = relationship("User", backref="integration_credentials")
    provider = relationship("JobProvider", back_populates="credentials")

    __table_args__ = (
        UniqueConstraint('user_id', provider_id, key_name, name='uq_credential_user_provider_key'),
        Index('ix_credential_user_id', 'user_id'),
        Index('ix_credential_provider_id', 'provider_id'),
    )


class JobSyncLog(Base):
    """Log of background job sync operations."""
    __tablename__ = "job_sync_logs"

    id = Column(Integer, primary_key=True, index=True)
    provider_id = Column(Integer, ForeignKey("job_providers.id"), nullable=False, index=True)
    status = Column(String, nullable=False)  # pending, running, completed, failed
    jobs_found = Column(Integer, default=0, nullable=False)
    jobs_new = Column(Integer, default=0, nullable=False)
    jobs_updated = Column(Integer, default=0, nullable=False)
    jobs_skipped = Column(Integer, default=0, nullable=False)
    jobs_deduplicated = Column(Integer, default=0, nullable=False)
    error_message = Column(Text, nullable=True)
    stack_trace = Column(Text, nullable=True)
    sync_duration_ms = Column(Integer, nullable=True)
    search_params = Column(JSON, nullable=True)  # Keywords, location, etc. used
    started_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # Relationships
    provider = relationship("JobProvider", back_populates="sync_logs")

    __table_args__ = (
        Index('ix_synclog_provider_id', 'provider_id'),
        Index('ix_synclog_status', 'status'),
        Index('ix_synclog_started_at', 'started_at'),
        Index('ix_synclog_created_at', 'created_at'),
    )