"""Pydantic schemas for sync services."""
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


# ── Notion Sync ───────────────────────────────────────────────────────────

class NotionSyncBase(BaseModel):
    access_token: str
    database_id: Optional[str] = None
    sync_enabled: bool = True
    sync_frequency_minutes: int = 60
    include_applied: bool = True
    include_interview: bool = True


class NotionSyncCreate(NotionSyncBase):
    pass


class NotionSyncResponse(NotionSyncBase):
    id: int
    user_id: int
    last_synced_at: Optional[str] = None
    last_sync_status: Optional[str] = None
    last_error: Optional[str] = None
    created_at: str
    updated_at: Optional[str] = None

    class Config:
        from_attributes = True


# ── Gmail Sync ───────────────────────────────────────────────────────────

class GmailSyncBase(BaseModel):
    refresh_token: Optional[str] = None
    access_token: Optional[str] = None
    sync_inbox: bool = True
    sync_labels: Optional[List[str]] = None
    label_ids: Optional[List[str]] = None
    query_filter: str = "in:inbox"
    sync_enabled: bool = True
    sync_frequency_minutes: int = 60


class GmailSyncCreate(GmailSyncBase):
    pass


class GmailSyncResponse(GmailSyncBase):
    id: int
    user_id: int
    last_synced_at: Optional[str] = None
    last_sync_status: Optional[str] = None
    last_error: Optional[str] = None
    token_expires_at: Optional[str] = None
    created_at: str
    updated_at: Optional[str] = None

    class Config:
        from_attributes = True


# ── Sync Job ─────────────────────────────────────────────────────────────

class SyncJobResponse(BaseModel):
    id: Optional[int] = None
    user_id: int
    sync_type: str
    status: str
    started_at: Optional[str] = None
    completed_at: Optional[str] = None
    duration_ms: Optional[int] = None
    total_jobs: int = 0
    messages_synced: int = 0
    error_message: Optional[str] = None

    class Config:
        from_attributes = True