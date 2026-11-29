"""Tests for Phase 19: Job Discovery Integrations - Sync Service."""
import asyncio
import pytest
from unittest.mock import AsyncMock, MagicMock, patch, PropertyMock
from datetime import datetime, timezone
from typing import List, Optional

from sqlalchemy.orm import Session

from app.services.integrations.sync_service import SyncService
from app.services.integrations.base import BaseProvider, ProviderConfig, NormalizedJobData
from app.services.integrations.provider_factory import ProviderFactory
from app.models.integrations import JobProvider, JobSyncLog, ProviderType, ProviderStatus
from app.models.job_discovery import (
    DiscoveredJob, NormalizedJob, JobSource, JobType, JobLevel, JobStatus
)
from app.models.company_intelligence import CompanyProfile
from app.models.models import User


class TestSyncService:
    """Tests for SyncService."""

    def test_sync_service_creation(self, db_session):
        """Test creating SyncService."""
        service = SyncService(db_session)
        assert service.db == db_session
        assert service.max_retries == 3
        assert service.base_retry_delay == 1.0

    def test_sync_provider_not_found(self, db_session):
        """Test syncing non-existent provider."""
        service = SyncService(db_session)
        with pytest.raises(ValueError, match="Provider 999 not found"):
            service.sync_provider(999)

    def test_sync_provider_disabled(self, db_session):
        """Test syncing disabled provider returns skipped log."""
        # Create a disabled provider in the database
        provider = JobProvider(
            name="LinkedIn",
            source_type=ProviderType.LINKEDIN,
            enabled=False,
            config={}
        )
        db_session.add(provider)
        db_session.commit()
        db_session.refresh(provider)

        service = SyncService(db_session)
        sync_log = service.sync_provider(provider.id, credentials={"api_key": "test"})

        assert sync_log.status == "skipped"

    def test_sync_provider_no_api_key(self, db_session):
        """Test syncing without API key fails with failed status."""
        # Create an enabled provider in the database
        provider = JobProvider(
            name="LinkedIn",
            source_type=ProviderType.LINKEDIN,
            enabled=True,
            base_url="https://api.linkedin.com/v2",
            config={}
        )
        db_session.add(provider)
        db_session.commit()
        db_session.refresh(provider)

        service = SyncService(db_session)

        # The service catches the exception and returns a failed sync_log
        sync_log = service.sync_provider(provider.id, credentials={})

        assert sync_log.status == "failed"
        assert "API key not provided" in sync_log.error_message

    def test_sync_provider_success(self, db_session):
        """Test successful provider sync."""
        # Create a company profile for FK reference
        company = CompanyProfile(name="Tech Corp")
        db_session.add(company)
        db_session.commit()

        # Setup provider in database
        provider = JobProvider(
            name="LinkedIn",
            source_type=ProviderType.LINKEDIN,
            enabled=True,
            base_url="https://api.linkedin.com/v2",
            config={}
        )
        db_session.add(provider)
        db_session.commit()
        db_session.refresh(provider)

        # Create mock jobs
        mock_jobs = [
            NormalizedJobData(
                source_job_id="job_1",
                source_url="https://linkedin.com/job/1",
                title="Software Engineer",
                company_name="Tech Corp",
                location="San Francisco, CA",
                job_type=JobType.FULL_TIME,
                job_level=JobLevel.SENIOR,
                skills_required=["python", "aws"]
            )
        ]

        # Create mock provider with sync search_jobs
        mock_provider = MagicMock()
        mock_provider.search_jobs = MagicMock(return_value=mock_jobs)
        mock_provider._wait_for_rate_limit = MagicMock()
        mock_provider.source_name = "linkedin"

        mock_factory = MagicMock()
        mock_factory.create.return_value = mock_provider

        service = SyncService(db_session, provider_factory=mock_factory)

        sync_log = service.sync_provider(
            provider_id=provider.id,
            search_params={"keywords": ["python"], "location": "San Francisco"},
            credentials={"api_key": "test-key"}
        )

        assert sync_log.status == "completed"
        assert sync_log.jobs_found == 1
        assert sync_log.jobs_new == 1
        assert sync_log.provider_id == provider.id

    def test_sync_provider_with_duplicates(self, db_session):
        """Test sync with duplicate jobs."""
        # Create a company profile
        company = CompanyProfile(name="Tech Corp")
        db_session.add(company)
        db_session.commit()

        # Create provider in database
        provider = JobProvider(
            name="Indeed",
            source_type=ProviderType.INDEED,
            enabled=True,
            base_url="https://api.indeed.com",
            config={}
        )
        db_session.add(provider)
        db_session.commit()
        db_session.refresh(provider)

        # Create mock jobs
        mock_jobs = [
            NormalizedJobData(
                source_job_id="job_1",
                source_url="https://indeed.com/job/1",
                title="Software Engineer",
                company_name="Tech Corp",
                location="San Francisco, CA"
            )
        ]

        # Create mock provider
        mock_provider = MagicMock()
        mock_provider.search_jobs = MagicMock(return_value=mock_jobs)
        mock_provider._wait_for_rate_limit = MagicMock()
        mock_provider.source_name = "indeed"

        mock_factory = MagicMock()
        mock_factory.create.return_value = mock_provider

        # Create existing normalized job
        existing_job = NormalizedJob(
            title="Software Engineer",
            company_name="Tech Corp",
            location="San Francisco, CA",
            status=JobStatus.ACTIVE
        )
        db_session.add(existing_job)
        db_session.flush()

        service = SyncService(db_session, provider_factory=mock_factory)

        sync_log = service.sync_provider(
            provider_id=provider.id,
            search_params={},
            credentials={"api_key": "test"}
        )

        assert sync_log.status == "completed"
        assert sync_log.jobs_found == 1
        assert sync_log.jobs_deduplicated == 1

    def test_sync_provider_rate_limit_retry(self, db_session):
        """Test sync retries on rate limit."""
        provider = JobProvider(
            name="Glassdoor",
            source_type=ProviderType.GLASSDOOR,
            enabled=True,
            base_url="https://api.glassdoor.com",
            config={}
        )
        db_session.add(provider)
        db_session.commit()
        db_session.refresh(provider)

        mock_jobs = [
            NormalizedJobData(
                source_job_id="job_1",
                source_url="https://glassdoor.com/job/1",
                title="Engineer",
                company_name="Tech Corp",
                location="NYC"
            )
        ]

        mock_provider = MagicMock()
        call_count = [0]
        def search_side_effect(*args, **kwargs):
            call_count[0] += 1
            if call_count[0] == 1:
                raise Exception("429 Rate limit exceeded")
            return mock_jobs
        mock_provider.search_jobs = MagicMock(side_effect=search_side_effect)
        mock_provider._wait_for_rate_limit = MagicMock()
        mock_provider.source_name = "glassdoor"

        mock_factory = MagicMock()
        mock_factory.create.return_value = mock_provider

        company = CompanyProfile(name="Tech Corp")
        db_session.add(company)
        db_session.commit()

        service = SyncService(db_session, provider_factory=mock_factory)

        with patch('time.sleep'):
            sync_log = service.sync_provider(
                provider_id=provider.id,
                search_params={},
                credentials={"api_key": "test"}
            )

        assert sync_log.status == "completed"

    def test_sync_provider_auth_error_no_retry(self, db_session):
        """Test auth errors (401/403) don't retry."""
        provider = JobProvider(
            name="LinkedIn",
            source_type=ProviderType.LINKEDIN,
            enabled=True,
            base_url="https://api.linkedin.com/v2",
            config={}
        )
        db_session.add(provider)
        db_session.commit()
        db_session.refresh(provider)

        mock_provider = MagicMock()
        mock_provider.search_jobs = MagicMock(side_effect=Exception("401 Unauthorized"))
        mock_provider._wait_for_rate_limit = MagicMock()
        mock_provider.source_name = "linkedin"

        mock_factory = MagicMock()
        mock_factory.create.return_value = mock_provider

        service = SyncService(db_session, provider_factory=mock_factory)

        sync_log = service.sync_provider(
            provider_id=provider.id,
            search_params={},
            credentials={"api_key": "bad-key"}
        )

        assert sync_log.status == "failed"
        assert "401 Unauthorized" in sync_log.error_message

    def test_sync_provider_max_retries_exceeded(self, db_session):
        """Test sync fails after max retries."""
        provider = JobProvider(
            name="HackerRank",
            source_type=ProviderType.HACKERRANK,
            enabled=True,
            base_url="https://api.hackerrank.com",
            config={}
        )
        db_session.add(provider)
        db_session.commit()
        db_session.refresh(provider)

        mock_provider = MagicMock()
        mock_provider.search_jobs = MagicMock(side_effect=Exception("Persistent error"))
        mock_provider._wait_for_rate_limit = MagicMock()
        mock_provider.source_name = "hackerrank"

        mock_factory = MagicMock()
        mock_factory.create.return_value = mock_provider

        service = SyncService(db_session, provider_factory=mock_factory)

        with patch('time.sleep'):
            sync_log = service.sync_provider(
                provider_id=provider.id,
                search_params={},
                credentials={"api_key": "test"}
            )

        assert sync_log.status == "failed"
        assert "Persistent error" in sync_log.error_message

    def test_sync_all_providers(self, db_session):
        """Test syncing all providers for a user."""
        # Create user
        user = User(email="test_sync_all@test.com", hashed_password="hash123")
        db_session.add(user)
        db_session.commit()

        # Create providers in database
        provider1 = JobProvider(name="LinkedIn", source_type=ProviderType.LINKEDIN, enabled=True, config={})
        provider2 = JobProvider(name="Indeed", source_type=ProviderType.INDEED, enabled=True, config={})
        provider3 = JobProvider(name="Disabled", source_type=ProviderType.GLASSDOOR, enabled=False, config={})

        db_session.add_all([provider1, provider2, provider3])
        db_session.commit()
        db_session.refresh(provider1)
        db_session.refresh(provider2)
        db_session.refresh(provider3)

        service = SyncService(db_session)

        with patch('app.services.integrations.credential_service.CredentialService') as mock_cred_class:
            mock_cred = MagicMock()
            mock_cred_class.return_value = mock_cred

            # Return credentials for first two providers, none for third
            def get_credential_side_effect(user_id, provider_id):
                if provider_id == provider1.id:
                    return "key1"
                elif provider_id == provider2.id:
                    return "key2"
                return None

            mock_cred.get_provider_credential.side_effect = get_credential_side_effect

            with patch.object(service, 'sync_provider') as mock_sync:
                mock_sync.side_effect = [
                    JobSyncLog(provider_id=provider1.id, status="completed", jobs_found=10, jobs_new=5),
                    JobSyncLog(provider_id=provider2.id, status="completed", jobs_found=5, jobs_new=2),
                ]

                results = service.sync_all_providers(user_id=user.id)

        # Only enabled providers with credentials should sync
        assert len(results) == 2

    def test_get_sync_history(self, db_session):
        """Test getting sync history."""
        provider = JobProvider(name="LinkedIn", source_type=ProviderType.LINKEDIN, enabled=True, config={})
        db_session.add(provider)
        db_session.commit()
        db_session.refresh(provider)

        # Create test logs
        log1 = JobSyncLog(provider_id=provider.id, status="completed", jobs_found=10, jobs_new=5)
        log2 = JobSyncLog(provider_id=provider.id, status="failed")
        log3 = JobSyncLog(provider_id=provider.id, status="completed")

        db_session.add_all([log1, log2, log3])
        db_session.commit()

        service = SyncService(db_session)
        result = service.get_sync_history(provider.id, limit=10)

        assert len(result) == 3

    def test_calculate_backoff(self):
        """Test exponential backoff calculation."""
        db = MagicMock()
        service = SyncService(db)

        backoff_0 = service._calculate_backoff(0)
        backoff_1 = service._calculate_backoff(1)
        backoff_2 = service._calculate_backoff(2)

        # Should increase exponentially with jitter
        assert backoff_1 >= backoff_0 * 0.5  # At minimum, should be larger than base
        # backoff_2 should be significantly larger
        assert backoff_2 >= backoff_1


if __name__ == "__main__":
    pytest.main([__file__, "-v"])