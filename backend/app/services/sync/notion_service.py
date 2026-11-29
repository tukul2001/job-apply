"""Notion sync service for two-way synchronization of job applications."""
from __future__ import annotations

import asyncio
import logging
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import HTTPException
from pydantic import HttpUrl
import httpx
from sqlalchemy.orm import Session

from app.models.sync import NotionSyncConfig, SyncJob
from app.models.job_discovery import NormalizedJob

logger = logging.getLogger(__name__)


class NotionSyncError(Exception):
    """Raised when Notion sync operations fail."""
    pass


class NotionSyncService:
    """Service for synchronizing job applications with Notion databases."""

    API_BASE = "https://api.notion.com/v1"
    API_VERSION = "2022-06-28"

    def __init__(self, db: Session):
        self.db = db

    def get_config(self, user_id: int) -> Optional[NotionSyncConfig]:
        """Get Notion sync configuration for a user."""
        return self.db.query(NotionSyncConfig).filter(
            NotionSyncConfig.user_id == user_id
        ).first()

    async def sync_user_jobs(
        self,
        user_id: int,
        force: bool = False,
    ) -> Dict[str, Any]:
        """Sync user's jobs to Notion.

        Args:
            user_id: User ID
            force: Force sync even if recently synced

        Returns:
            Sync results summary
        """
        config = self.get_config(user_id)
        if not config or not config.sync_enabled:
            raise HTTPException(status_code=400, detail="Notion sync not configured or disabled")

        if config.last_synced_at:
            age_minutes = (datetime.now(timezone.utc) - config.last_synced_at).total_seconds() / 60
            if age_minutes < config.sync_frequency_minutes and not force:
                return {
                    "status": "skipped",
                    "message": f"Last synced {age_minutes:.0f} minutes ago",
                }

        # Create sync job record
        sync_job = SyncJob(
            user_id=user_id,
            sync_type="notion",
            status="in_progress",
            started_at=datetime.now(timezone.utc),
        )
        self.db.add(sync_job)
        self.db.commit()

        try:
            # Get user's jobs
            jobs = self.db.query(NormalizedJob).filter(
                NormalizedJob.user_id == user_id,
            ).all()

            results = {
                "total_jobs": len(jobs),
                "synced": 0,
                "failed": 0,
                "details": [],
            }

            async with httpx.AsyncClient(timeout=30) as client:
                for job in jobs:
                    try:
                        await self._sync_job(client, config, job)
                        results["synced"] += 1
                        results["details"].append({"job_id": job.id, "status": "synced"})
                    except Exception as e:
                        results["failed"] += 1
                        results["details"].append({"job_id": job.id, "status": "failed", "error": str(e)})
                        logger.error(f"Failed to sync job {job.id}: {e}")

            sync_job.status = "completed"
            sync_job.completed_at = datetime.now(timezone.utc)
            sync_job.messages_synced = results["synced"]
            config.last_synced_at = datetime.now(timezone.utc)
            config.last_sync_status = "success"
            config.last_error = None

            results["status"] = "completed"
            results["sync_job_id"] = sync_job.id

        except Exception as e:
            sync_job.status = "failed"
            sync_job.error_message = str(e)
            sync_job.completed_at = datetime.now(timezone.utc)
            config.last_sync_status = "failed"
            config.last_error = str(e)
            results = {"status": "failed", "error": str(e)}

        finally:
            self.db.commit()

        return results

    async def _sync_job(
        self,
        client: httpx.AsyncClient,
        config: NotionSyncConfig,
        job: NormalizedJob,
    ) -> Dict[str, Any]:
        """Sync a single job to Notion."""
        headers = {
            "Authorization": f"Bearer {config.access_token}",
            "Notion-Version": self.API_VERSION,
            "Content-Type": "application/json",
        }

        # Check if page already exists
        existing_page = await self._find_existing_page(client, headers, job)

        if existing_page:
            # Update existing page
            return await self._update_page(client, headers, config, existing_page, job)
        else:
            # Create new page
            return await self._create_page(client, headers, config, job)

    async def _find_existing_page(
        self,
        client: httpx.AsyncClient,
        headers: Dict[str, str],
        job: NormalizedJob,
    ) -> Optional[str]:
        """Find existing Notion page for a job by URL."""
        if not config.database_id:
            return None

        query = {
            "property": "URL",
            "value": job.url,
            "operator": "equals",
        }

        response = await client.post(
            f"{self.API_BASE}/databases/{config.database_id}/query",
            headers=headers,
            json={"filter": {"property": "URL", "rich_text": query}},
        )

        if response.status_code == 200:
            results = response.json().get("results", [])
            if results:
                return results[0]["id"]

        return None

    async def _create_page(
        self,
        client: httpx.AsyncClient,
        headers: Dict[str, str],
        config: NotionSyncConfig,
        job: NormalizedJob,
    ) -> Dict[str, Any]:
        """Create a new Notion page for a job."""
        if not config.database_id:
            raise NotionSyncError("Database ID not configured")

        properties = {
            "Title": {
                "title": [{"text": {"content": job.title}}],
            },
            "Company": {
                "rich_text": [{"text": {"content": job.company_name or "Unknown"}}],
            },
            "URL": {
                "url": str(job.url),
            },
            "Status": {
                "select": {"name": "New"},
            },
        }

        body = {
            "parent": {"database_id": config.database_id},
            "properties": properties,
        }

        response = await client.post(
            f"{self.API_BASE}/pages",
            headers=headers,
            json=body,
        )

        if response.status_code == 200:
            return response.json()
        elif response.status_code == 400:
            # Try without URL if it's invalid
            del properties["URL"]
            response = await client.post(
                f"{self.API_BASE}/pages",
                headers=headers,
                json=body,
            )
            if response.status_code == 200:
                return response.json()

        response.raise_for_status()
        return response.json()

    async def _update_page(
        self,
        client: httpx.AsyncClient,
        headers: Dict[str, str],
        config: NotionSyncConfig,
        page_id: str,
        job: NormalizedJob,
    ) -> Dict[str, Any]:
        """Update an existing Notion page."""
        properties = {}

        # Update title and company
        properties["Title"] = {
            "title": [{"text": {"content": job.title}}],
        }
        properties["Company"] = {
            "rich_text": [{"text": {"content": job.company_name or "Unknown"}}],
        }

        response = await client.patch(
            f"{self.API_BASE}/pages/{page_id}",
            headers=headers,
            json={"properties": properties},
        )

        return response.json()

    async def test_connection(self, user_id: int) -> bool:
        """Test Notion connection for user."""
        config = self.get_config(user_id)
        if not config or not config.access_token:
            return False

        headers = {
            "Authorization": f"Bearer {config.access_token}",
            "Notion-Version": self.API_VERSION,
        }

        async with httpx.AsyncClient(timeout=10) as client:
            try:
                response = await client.get(
                    f"{self.API_BASE}/users/me",
                    headers=headers,
                )
                return response.status_code == 200
            except Exception:
                return False