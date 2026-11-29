"""Pydantic schemas for Job Integration models."""
from datetime import datetime
from typing import Optional, List, Dict, Any

from pydantic import BaseModel, Field, HttpUrl

from app.models.integrations import ProviderType


class JobProviderBase(BaseModel):
    """Base schema for JobProvider."""
    name: str = Field(..., max_length=100)
    source_type: ProviderType
    base_url: Optional[str] = Field(None, description="Base API URL as string")
    auth_type: str = Field(default="api_key")
    rate_limit_per_minute: int = Field(default=10, ge=1, le=1000)
    rate_limit_per_hour: int = Field(default=100, ge=1, le=10000)
    enabled: bool = True
    config: Optional[Dict[str, Any]] = None


class JobProviderCreate(JobProviderBase):
    """Schema for creating a JobProvider."""
    pass


class JobProviderUpdate(BaseModel):
    """Schema for updating a JobProvider."""
    name: Optional[str] = Field(None, max_length=100)
    base_url: Optional[str] = Field(None, description="Base API URL as string")
    auth_type: Optional[str] = None
    rate_limit_per_minute: Optional[int] = Field(None, ge=1, le=1000)
    rate_limit_per_hour: Optional[int] = Field(None, ge=1, le=10000)
    enabled: Optional[bool] = None
    config: Optional[Dict[str, Any]] = None


class JobProviderResponse(JobProviderBase):
    """Schema for JobProvider response."""
    id: int
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class IntegrationCredentialBase(BaseModel):
    """Base schema for IntegrationCredential."""
    provider_id: int = Field(..., description="ID of the job provider")
    credential_type: str = Field(..., description="Type of credential (e.g., api_key, oauth_token)")
    key_name: str = Field(..., max_length=50, description="Name of the credential field")


class IntegrationCredentialCreate(IntegrationCredentialBase):
    """Schema for creating an IntegrationCredential.

    Note: The 'value' field is the plaintext credential value that will be
    encrypted on the server side, so it's not included in the response.
    """
    value: str = Field(..., min_length=1)


class IntegrationCredentialUpdate(BaseModel):
    """Schema for updating an IntegrationCredential."""
    value: str = Field(..., min_length=1)


class IntegrationCredentialResponse(BaseModel):
    """Schema for IntegrationCredential response (without sensitive data)."""
    id: int
    provider_id: int
    user_id: int
    credential_type: str
    key_name: str
    # Note: encrypted_value is intentionally NOT returned in list/get operations
    # for security reasons. It may be included in create operations for testing.
    encrypted_value: Optional[str] = Field(None, description="Encrypted credential value (hidden by default for security)")
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class JobSyncLogBase(BaseModel):
    """Base schema for JobSyncLog."""
    provider_id: int
    search_params: Optional[Dict[str, Any]] = None


class JobSyncLogCreate(JobSyncLogBase):
    """Schema for creating a JobSyncLog (typically done automatically)."""
    pass


class JobSyncLogResponse(BaseModel):
    """Schema for JobSyncLog response."""
    id: int
    provider_id: int
    status: str
    jobs_found: int
    jobs_new: int
    jobs_updated: int
    jobs_skipped: int
    jobs_deduplicated: int
    error_message: Optional[str] = None
    stack_trace: Optional[str] = None
    sync_duration_ms: Optional[int] = None
    search_params: Optional[Dict[str, Any]] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    created_at: datetime

    class Config:
        from_attributes = True


class JobSyncHistoryResponse(BaseModel):
    """Schema for sync history list response."""
    total: int
    items: List[JobSyncLogResponse]


class ProviderHealthResponse(BaseModel):
    """Schema for provider health status."""
    provider_id: int
    provider_name: str
    source_type: ProviderType
    enabled: bool
    last_sync_status: Optional[str] = None
    last_sync_at: Optional[datetime] = None
    error_message: Optional[str] = None
    rate_limit_remaining: int = 0
    is_healthy: bool = True


class ProviderHealthListResponse(BaseModel):
    """Schema for overall health check response."""
    timestamp: datetime
    providers: List[ProviderHealthResponse]

    class Config:
        from_attributes = True


class ManualSyncRequest(BaseModel):
    """Schema for manual sync request parameters."""
    keywords: Optional[List[str]] = None
    location: Optional[str] = None
    job_types: Optional[List[str]] = None
    job_levels: Optional[List[str]] = None
    remote_only: Optional[bool] = None
    salary_min: Optional[int] = None
    salary_max: Optional[int] = None
    page: int = 1
    limit: int = 50


class ManualSyncResponse(BaseModel):
    """Schema for manual sync response."""
    job_id: int
    source_type: ProviderType
    status: str
    message: Optional[str] = None


class SyncProviderRequest(BaseModel):
    """Schema for syncing a specific provider."""
    provider_id: int
    search_params: Optional[Dict[str, Any]] = None


class SyncAllProvidersRequest(BaseModel):
    """Schema for syncing all providers."""
    search_params: Optional[Dict[str, Any]] = None


class ProviderSyncStats(BaseModel):
    """Schema for provider sync statistics."""
    provider_id: int
    total_syncs: int
    successful_syncs: int
    failed_syncs: int
    total_jobs_found: int
    total_jobs_new: int
    total_jobs_updated: int
    avg_sync_duration_ms: int
    last_sync_at: Optional[datetime] = None
    last_sync_status: Optional[str] = None