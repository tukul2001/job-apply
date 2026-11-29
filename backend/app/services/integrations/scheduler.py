"""Background scheduler for periodic job synchronization."""
import asyncio
import logging
from datetime import datetime, timezone, timedelta
from typing import Optional

from sqlalchemy.orm import Session

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.interval import IntervalTrigger
from apscheduler.triggers.cron import CronTrigger

from app.models.integrations import JobProvider
from app.services.integrations.sync_service import SyncService

logger = logging.getLogger(__name__)


class IntegrationScheduler:
    """Scheduler for periodic provider synchronization."""

    def __init__(self, db: Session):
        self.db = db
        self.sync_service = SyncService(db)
        self.scheduler = AsyncIOScheduler()
        self._running = False

    def start(self) -> None:
        """Start the scheduler."""
        if self._running:
            logger.warning("Scheduler already running")
            return

        # Add job for periodic sync
        self.scheduler.add_job(
            self._sync_all_enabled_providers,
            trigger=IntervalTrigger(minutes=30),
            id='periodic_sync',
            name='Periodic Job Sync',
            replace_existing=True
        )

        # Add job for cleanup
        self.scheduler.add_job(
            self._cleanup_old_sync_logs,
            trigger=CronTrigger(hour=2, minute=0),  # Daily at 2 AM
            id='cleanup_sync_logs',
            name='Cleanup Old Sync Logs',
            replace_existing=True
        )

        self.scheduler.start()
        self._running = True
        logger.info("Integration scheduler started")

    def stop(self) -> None:
        """Stop the scheduler."""
        if not self._running:
            return

        self.scheduler.shutdown()
        self._running = False
        logger.info("Integration scheduler stopped")

    def add_provider_sync_job(self, provider: JobProvider) -> None:
        """Schedule a sync job for a specific provider.

        Args:
            provider: The provider to schedule
        """
        if not provider.enabled:
            logger.info(f"Provider {provider.name} is disabled, not scheduling sync")
            return

        # Get sync frequency from config or use default
        sync_hours = 6  # Default: every 6 hours
        if provider.config and isinstance(provider.config, dict):
            sync_hours = provider.config.get("sync_frequency_hours", 6)

        job_id = f"sync_{provider.id}"

        self.scheduler.add_job(
            self._sync_provider,
            trigger=IntervalTrigger(hours=sync_hours),
            args=[provider.id],
            id=job_id,
            name=f"Sync {provider.name}",
            replace_existing=True
        )

        logger.info(f"Scheduled sync job for {provider.name} every {sync_hours} hours")

    def remove_provider_sync_job(self, provider_id: int) -> None:
        """Remove the sync job for a provider."""
        job_id = f"sync_{provider_id}"
        try:
            self.scheduler.remove_job(job_id)
            logger.info(f"Removed sync job for provider {provider_id}")
        except Exception as e:
            logger.warning(f"Could not remove sync job for provider {provider_id}: {e}")

    async def _sync_all_enabled_providers(self) -> None:
        """Sync all enabled providers that have credentials configured."""
        logger.info("Starting periodic sync of all enabled providers")

        providers = self.db.query(JobProvider).filter(JobProvider.enabled == True).all()

        for provider in providers:
            try:
                # Check if we have credentials
                from app.services.integrations.credential_service import CredentialService
                cred_service = CredentialService(self.db)

                # Try to get credentials for any user
                creds = cred_service.list_user_credentials(1)  # Just check existence
                if not creds:
                    logger.info(f"No credentials for {provider.name}, skipping")
                    continue

                await self._sync_provider_async(provider.id)
            except Exception as e:
                logger.error(f"Error syncing provider {provider.name}: {e}")

        logger.info("Completed periodic sync")

    async def _sync_provider_async(self, provider_id: int) -> None:
        """Sync a specific provider asynchronously."""
        from app.services.integrations.credential_service import CredentialService

        # Get first available credential
        providers = self.db.query(JobProvider).filter(JobProvider.id == provider_id).first()
        if not providers:
            return

        cred_service = CredentialService(self.db)
        creds = cred_service.list_user_credentials(1)  # Use first user with credentials

        if creds:
            api_key = None
            for cred in creds:
                if cred.provider_id == provider_id:
                    api_key = cred_service.get_decrypted_value(cred.id, cred.user_id)
                    break

            if api_key:
                self.sync_service.sync_provider(
                    provider_id,
                    search_params={},
                    credentials={"api_key": api_key}
                )

    def _sync_provider(self, provider_id: int) -> None:
        """Sync a provider (sync wrapper for APScheduler)."""
        logger.info(f"Syncing provider {provider_id}")

        # Run in thread pool since sync_service is sync
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            loop.run_until_complete(self._sync_provider_async(provider_id))
        finally:
            loop.close()

    async def _cleanup_old_sync_logs(self) -> None:
        """Remove sync logs older than 30 days."""
        logger.info("Cleaning up old sync logs")

        cutoff = datetime.now(timezone.utc) - timedelta(days=30)

        from sqlalchemy import delete
        from app.models.integrations import JobSyncLog

        self.db.execute(
            delete(JobSyncLog).where(JobSyncLog.created_at < cutoff)
        )
        self.db.commit()

        logger.info("Cleanup completed")

    def is_running(self) -> bool:
        """Check if the scheduler is running."""
        return self._running

    def get_next_sync_time(self, provider_id: int) -> Optional[datetime]:
        """Get the next scheduled sync time for a provider."""
        job = self.scheduler.get_job(f"sync_{provider_id}")
        if job:
            return job.next_run_time
        return None

    def reschedule_provider(self, provider: JobProvider) -> None:
        """Reschedule a provider's sync job with updated frequency."""
        self.remove_provider_sync_job(provider.id)
        self.add_provider_sync_job(provider)