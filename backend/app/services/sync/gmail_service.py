"""Gmail sync service for application tracking and email processing."""
from __future__ import annotations

import asyncio
import logging
import base64
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import HTTPException
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import Flow
from googleapiclient.discovery import build
from sqlalchemy.orm import Session

from app.models.sync import GmailSyncConfig, SyncJob
from app.models.email_intelligence import EmailMessage

logger = logging.getLogger(__name__)

SCOPES = [
    "https://www.googleapis.com/auth/gmail.readonly",
    "https://www.googleapis.com/auth/gmail.modify",
]


class GmailSyncError(Exception):
    """Raised when Gmail sync operations fail."""
    pass


class GmailSyncService:
    """Service for synchronizing job applications with Gmail."""

    def __init__(self, db: Session):
        self.db = db

    def get_config(self, user_id: int) -> Optional[GmailSyncConfig]:
        """Get Gmail sync configuration for a user."""
        return self.db.query(GmailSyncConfig).filter(
            GmailSyncConfig.user_id == user_id
        ).first()

    def get_auth_url(self, user_id: int, redirect_uri: str) -> str:
        """Get OAuth2 authorization URL for Gmail.

        Args:
            user_id: User ID
            redirect_uri: OAuth2 redirect URI

        Returns:
            Authorization URL
        """
        config = self.get_config(user_id)
        if config is None:
            config = GmailSyncConfig(user_id=user_id)
            self.db.add(config)
            self.db.commit()

        # Get client ID from environment or config
        client_id = "YOUR_CLIENT_ID"  # Should be configurable
        client_secret = "YOUR_CLIENT_SECRET"

        flow = Flow.from_client_config(
            {
                "installed": {
                    "client_id": client_id,
                    "client_secret": client_secret,
                    "redirect_uris": [redirect_uri],
                }
            },
            scopes=SCOPES,
        )
        auth_url, _ = flow.authorization_url(prompt='consent')
        return auth_url

    def exchange_code(self, user_id: int, code: str) -> Dict[str, Any]:
        """Exchange OAuth2 authorization code for tokens.

        Args:
            user_id: User ID
            code: Authorization code

        Returns:
            Token information
        """
        config = self.get_config(user_id)
        if config is None:
            raise HTTPException(status_code=404, detail="Config not found")

        # Get client ID from environment or config
        client_id = "YOUR_CLIENT_ID"
        client_secret = "YOUR_CLIENT_SECRET"
        redirect_uri = "YOUR_REDIRECT_URI"

        flow = Flow.from_client_config(
            {
                "installed": {
                    "client_id": client_id,
                    "client_secret": client_secret,
                    "redirect_uris": [redirect_uri],
                }
            },
            scopes=SCOPES,
        )
        flow.fetch_token(code=code)

        config.refresh_token = flow.credentials.refresh_token
        config.access_token = flow.credentials.token
        config.token_expires_at = datetime.now(timezone.utc)
        self.db.commit()

        return {"status": "success", "user_id": user_id}

    def _get_gmail_service(self, config: GmailSyncConfig) -> Any:
        """Get authenticated Gmail API service."""
        creds = Credentials(
            token=config.access_token,
            refresh_token=config.refresh_token,
            token_uri="https://oauth2.googleapis.com/token",
            client_id="YOUR_CLIENT_ID",
            client_secret="YOUR_CLIENT_SECRET",
        )

        # Refresh token if expired
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())

        return build("gmail", "v1", credentials=creds)

    async def sync_user_emails(
        self,
        user_id: int,
        force: bool = False,
    ) -> Dict[str, Any]:
        """Sync user's Gmail messages.

        Args:
            user_id: User ID
            force: Force sync even if recently synced

        Returns:
            Sync results summary
        """
        config = self.get_config(user_id)
        if not config or not config.sync_enabled:
            raise HTTPException(status_code=400, detail="Gmail sync not configured or disabled")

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
            sync_type="gmail",
            status="in_progress",
            started_at=datetime.now(timezone.utc),
        )
        self.db.add(sync_job)
        self.db.commit()

        try:
            service = self._get_gmail_service(config)

            results = {
                "total_messages": 0,
                "synced": 0,
                "failed": 0,
                "details": [],
            }

            # Get messages from inbox and configured labels
            query_parts = ["in:inbox"]
            if config.labels:
                query_parts.extend([f"label:{label}" for label in config.labels])
            query = " OR ".join(query_parts)

            # List messages
            message_list = service.users().messages().list(
                userId="me",
                q=query if query != "in:inbox OR " else "in:inbox",
                maxResults=100,
            ).execute()

            messages = message_list.get("messages", [])
            results["total_messages"] = len(messages)

            for msg in messages:
                try:
                    await self._process_message(service, user_id, msg)
                    results["synced"] += 1
                    results["details"].append({"message_id": msg["id"], "status": "synced"})
                except Exception as e:
                    results["failed"] += 1
                    results["details"].append({
                        "message_id": msg["id"],
                        "status": "failed",
                        "error": str(e)
                    })
                    logger.error(f"Failed to process message {msg['id']}: {e}")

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

    async def _process_message(
        self,
        service: Any,
        user_id: int,
        message_data: Dict[str, Any],
    ) -> EmailMessage:
        """Process a single Gmail message and store it."""
        msg = service.users().messages().get(
            userId="me",
            id=message_data["id"],
            format="full",
        ).execute()

        # Extract headers
        headers = {h["name"]: h["value"] for h in msg.get("payload", {}).get("headers", [])}

        # Get snippet or body
        snippet = msg.get("snippet", "")

        # Create email message record
        email_msg = EmailMessage(
            user_id=user_id,
            message_id=msg["id"],
            thread_id=msg.get("threadId"),
            from_email=headers.get("From", ""),
            to_email=headers.get("To", ""),
            subject=headers.get("Subject", ""),
            snippet=snippet,
            received_at=datetime.now(timezone.utc),
        )
        self.db.add(email_msg)
        self.db.commit()
        self.db.refresh(email_msg)

        return email_msg

    async def test_connection(self, user_id: int) -> bool:
        """Test Gmail connection for user."""
        config = self.get_config(user_id)
        if not config or not config.access_token:
            return False

        try:
            service = self._get_gmail_service(config)
            service.users().profile().get(userId="me").execute()
            return True
        except Exception:
            return False