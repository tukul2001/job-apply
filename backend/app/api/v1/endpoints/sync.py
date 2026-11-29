"""API endpoints for sync services (Notion, Gmail)."""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.models import User
from app.models.sync import NotionSyncConfig, GmailSyncConfig, SyncJob
from app.schemas.sync import (
    NotionSyncCreate,
    NotionSyncResponse,
    GmailSyncCreate,
    GmailSyncResponse,
    SyncJobResponse,
)
from app.services.auth.service import get_current_user
from app.services.sync.notion_service import NotionSyncService
from app.services.sync.gmail_service import GmailSyncService

router = APIRouter(prefix="/sync", tags=["sync"])


# ── Notion Sync ─────────────────────────────────────────────────────────

@router.post("/notion", response_model=NotionSyncResponse)
def configure_notion(
    payload: NotionSyncCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Configure Notion sync for user."""
    config = db.query(NotionSyncConfig).filter(NotionSyncConfig.user_id == user.id).first()
    if config is None:
        config = NotionSyncConfig(user_id=user.id)
        db.add(config)

    config.access_token = payload.access_token
    config.database_id = payload.database_id
    config.sync_enabled = payload.sync_enabled
    config.sync_frequency_minutes = payload.sync_frequency_minutes
    config.include_applied = payload.include_applied
    config.include_interview = payload.include_interview
    config.last_sync_status = "pending"

    db.commit()
    db.refresh(config)
    return config


@router.get("/notion", response_model=NotionSyncResponse)
def get_notion_config(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Get Notion sync configuration."""
    config = db.query(NotionSyncConfig).filter(NotionSyncConfig.user_id == user.id).first()
    if not config:
        return NotionSyncResponse(
            user_id=user.id,
            sync_enabled=False,
        )
    return config


@router.post("/notion/sync", response_model=SyncJobResponse)
async def sync_notion(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    force: bool = Query(False),
):
    """Sync jobs to Notion."""
    service = NotionSyncService(db)
    results = await service.sync_user_jobs(user.id, force=force)
    return results


@router.get("/notion/test")
async def test_notion(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Test Notion connection."""
    service = NotionSyncService(db)
    result = await service.test_connection(user.id)
    return {"success": result, "user_id": user.id}


# ── Gmail Sync ───────────────────────────────────────────────────────────

@router.post("/gmail", response_model=GmailSyncResponse)
def configure_gmail(
    payload: GmailSyncCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Configure Gmail sync for user."""
    config = db.query(GmailSyncConfig).filter(GmailSyncConfig.user_id == user.id).first()
    if config is None:
        config = GmailSyncConfig(user_id=user.id)
        db.add(config)

    config.refresh_token = payload.refresh_token
    config.access_token = payload.access_token
    config.sync_inbox = payload.sync_inbox
    config.sync_labels = payload.sync_labels
    config.label_ids = payload.label_ids
    config.query_filter = payload.query_filter
    config.sync_enabled = payload.sync_enabled
    config.sync_frequency_minutes = payload.sync_frequency_minutes
    config.last_sync_status = "pending"

    db.commit()
    db.refresh(config)
    return config


@router.get("/gmail", response_model=GmailSyncResponse)
def get_gmail_config(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Get Gmail sync configuration."""
    config = db.query(GmailSyncConfig).filter(GmailSyncConfig.user_id == user.id).first()
    if not config:
        return GmailSyncResponse(
            user_id=user.id,
            sync_enabled=False,
        )
    return config


@router.post("/gmail/sync", response_model=SyncJobResponse)
async def sync_gmail(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    force: bool = Query(False),
):
    """Sync emails from Gmail."""
    service = GmailSyncService(db)
    results = await service.sync_user_emails(user.id, force=force)
    return results


@router.get("/gmail/test")
async def test_gmail(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Test Gmail connection."""
    service = GmailSyncService(db)
    result = await service.test_connection(user.id)
    return {"success": result, "user_id": user.id}