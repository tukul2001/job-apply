"""Tests for Phase 19: Job Discovery Integrations - Scheduler."""
import pytest
from unittest.mock import MagicMock, patch, AsyncMock, PropertyMock
from datetime import datetime, timezone
from apscheduler.job import Job
from sqlalchemy.orm import Session

from app.services.integrations.scheduler import IntegrationScheduler
from app.models.integrations import JobProvider, JobSyncLog, ProviderType, ProviderStatus


class TestIntegrationScheduler:
    """Tests for IntegrationScheduler."""

    def test_scheduler_creation(self):
        """Test creating scheduler."""
        db = MagicMock(spec=Session)
        scheduler = IntegrationScheduler(db)
        assert scheduler.db == db
        assert scheduler.sync_service is not None
        assert scheduler.scheduler is not None
        assert scheduler._running is False

    def test_start_and_stop(self):
        """Test starting and stopping the scheduler."""
        db = MagicMock(spec=Session)
        scheduler = IntegrationScheduler(db)

        # Mock the scheduler to avoid actually starting APScheduler
        with patch.object(scheduler.scheduler, 'start') as mock_start, \
             patch.object(scheduler.scheduler, 'shutdown') as mock_shutdown, \
             patch.object(scheduler.scheduler, 'add_job') as mock_add_job:

            scheduler.start()
            assert scheduler._running is True
            mock_start.assert_called_once()
            # Should add 2 jobs: periodic sync + cleanup
            assert mock_add_job.call_count == 2

            scheduler.stop()
            assert scheduler._running is False
            mock_shutdown.assert_called_once()

    def test_start_already_running(self):
        """Test starting when already running."""
        db = MagicMock(spec=Session)
        scheduler = IntegrationScheduler(db)
        scheduler._running = True

        with patch.object(scheduler.scheduler, 'start') as mock_start:
            scheduler.start()
            mock_start.assert_not_called()

    def test_add_provider_sync_job(self):
        """Test adding a provider sync job."""
        db = MagicMock(spec=Session)
        scheduler = IntegrationScheduler(db)

        # Create a mock provider using MagicMock to avoid model instantiation
        provider = MagicMock()
        provider.id = 1
        provider.name = "LinkedIn"
        provider.source_type = ProviderType.LINKEDIN
        provider.enabled = True
        provider.config = {"sync_frequency_hours": 12}

        with patch.object(scheduler.scheduler, 'add_job') as mock_add_job:
            scheduler.add_provider_sync_job(provider)

        mock_add_job.assert_called_once()
        args, kwargs = mock_add_job.call_args
        assert kwargs['id'] == 'sync_1'
        assert kwargs['name'] == 'Sync LinkedIn'

    def test_add_provider_sync_job_disabled(self):
        """Test not scheduling disabled provider."""
        db = MagicMock(spec=Session)
        scheduler = IntegrationScheduler(db)

        provider = MagicMock()
        provider.id = 1
        provider.name = "LinkedIn"
        provider.source_type = ProviderType.LINKEDIN
        provider.enabled = False

        with patch.object(scheduler.scheduler, 'add_job') as mock_add_job:
            scheduler.add_provider_sync_job(provider)

        mock_add_job.assert_not_called()

    def test_add_provider_sync_job_default_frequency(self):
        """Test default sync frequency when not in config."""
        db = MagicMock(spec=Session)
        scheduler = IntegrationScheduler(db)

        provider = MagicMock()
        provider.id = 1
        provider.name = "LinkedIn"
        provider.source_type = ProviderType.LINKEDIN
        provider.enabled = True
        provider.config = {}

        with patch.object(scheduler.scheduler, 'add_job') as mock_add_job:
            scheduler.add_provider_sync_job(provider)

        assert mock_add_job.call_count == 1

    def test_remove_provider_sync_job(self):
        """Test removing provider sync job."""
        db = MagicMock(spec=Session)
        scheduler = IntegrationScheduler(db)

        with patch.object(scheduler.scheduler, 'remove_job') as mock_remove:
            scheduler.remove_provider_sync_job(1)

        mock_remove.assert_called_once_with('sync_1')

    def test_remove_provider_sync_job_not_found(self):
        """Test removing non-existent job doesn't crash."""
        db = MagicMock(spec=Session)
        scheduler = IntegrationScheduler(db)

        with patch.object(scheduler.scheduler, 'remove_job', side_effect=Exception("Job not found")):
            scheduler.remove_provider_sync_job(999)  # Should not raise

    def test_is_running(self):
        """Test is_running."""
        db = MagicMock(spec=Session)
        scheduler = IntegrationScheduler(db)
        assert scheduler.is_running() is False
        scheduler._running = True
        assert scheduler.is_running() is True

    def test_get_next_sync_time(self):
        """Test getting next sync time."""
        db = MagicMock(spec=Session)
        scheduler = IntegrationScheduler(db)

        mock_job = MagicMock(spec=Job)
        mock_job.next_run_time = datetime.now(timezone.utc)

        with patch.object(scheduler.scheduler, 'get_job', return_value=mock_job):
            next_time = scheduler.get_next_sync_time(1)

        assert next_time is not None

    def test_get_next_sync_time_no_job(self):
        """Test getting next sync time when no job scheduled."""
        db = MagicMock(spec=Session)
        scheduler = IntegrationScheduler(db)

        with patch.object(scheduler.scheduler, 'get_job', return_value=None):
            next_time = scheduler.get_next_sync_time(999)

        assert next_time is None

    def test_reschedule_provider(self):
        """Test rescheduling provider."""
        db = MagicMock(spec=Session)
        scheduler = IntegrationScheduler(db)

        provider = MagicMock()
        provider.id = 1
        provider.name = "LinkedIn"
        provider.source_type = ProviderType.LINKEDIN
        provider.enabled = True
        provider.config = {"sync_frequency_hours": 6}

        with patch.object(scheduler.scheduler, 'remove_job') as mock_remove, \
             patch.object(scheduler.scheduler, 'add_job') as mock_add:
            scheduler.reschedule_provider(provider)

        mock_remove.assert_called_once_with('sync_1')
        mock_add.assert_called_once()

    def test_sync_all_enabled_providers(self, db_session):
        """Test syncing all enabled providers."""
        scheduler = IntegrationScheduler(db_session)

        # Create a real provider in the database
        provider = JobProvider(
            name="LinkedIn",
            source_type=ProviderType.LINKEDIN,
            enabled=True,
            config={}
        )
        db_session.add(provider)
        db_session.commit()
        db_session.refresh(provider)

        # Mock the provider lookup to return our provider
        mock_query = MagicMock()
        mock_query.filter.return_value.all.return_value = [provider]
        db_session.query = MagicMock(return_value=mock_query)

        # Mock sync provider
        mock_log = MagicMock()
        mock_log.provider_id = provider.id
        mock_log.status = "completed"

        with patch.object(scheduler.sync_service, 'sync_provider', return_value=mock_log) as mock_sync, \
             patch('app.services.integrations.credential_service.CredentialService') as mock_cred_class:

            mock_cred = MagicMock()
            mock_cred_class.return_value = mock_cred
            mock_cred.list_user_credentials.return_value = [MagicMock(id=1, provider_id=provider.id, user_id=1)]

            import asyncio
            asyncio.run(scheduler._sync_all_enabled_providers())

        mock_sync.assert_called_once()

    def test_sync_provider_async(self, db_session):
        """Test async provider sync."""
        scheduler = IntegrationScheduler(db_session)

        # Create a real provider in the database
        provider = JobProvider(
            name="LinkedIn",
            source_type=ProviderType.LINKEDIN,
            enabled=True,
            config={}
        )
        db_session.add(provider)
        db_session.commit()
        db_session.refresh(provider)

        # Mock the provider lookup to return our provider
        mock_query = MagicMock()
        mock_query.filter.return_value.first.return_value = provider
        db_session.query = MagicMock(return_value=mock_query)

        # Mock credentials
        cred = MagicMock()
        cred.id = 1
        cred.provider_id = provider.id
        cred.user_id = 1

        mock_log = MagicMock()
        mock_log.provider_id = provider.id
        mock_log.status = "completed"

        with patch('app.services.integrations.credential_service.CredentialService') as mock_cred_class, \
             patch.object(scheduler.sync_service, 'sync_provider', return_value=mock_log) as mock_sync:

            mock_cred = MagicMock()
            mock_cred_class.return_value = mock_cred
            mock_cred.list_user_credentials.return_value = [cred]
            mock_cred.get_decrypted_value.return_value = "decrypted-key"

            import asyncio
            asyncio.run(scheduler._sync_provider_async(provider.id))

        mock_sync.assert_called_once()

    def test_cleanup_old_sync_logs(self, db_session):
        """Test cleaning up old sync logs."""

        scheduler = IntegrationScheduler(db_session)

        # Mock the execute and commit methods
        mock_execute = MagicMock()
        mock_commit = MagicMock()
        db_session.execute = mock_execute
        db_session.commit = mock_commit

        import asyncio
        asyncio.run(scheduler._cleanup_old_sync_logs())

        mock_execute.assert_called_once()
        mock_commit.assert_called_once()


if __name__ == "__main__":
    pytest.main([__file__, "-v"])