"""Tests for Phase 19: Job Discovery Integrations - Database Models."""
import pytest
from datetime import datetime, timezone

from app.models.integrations import (
    JobProvider,
    IntegrationCredential,
    JobSyncLog,
    ProviderType,
    ProviderStatus,
)
from app.models.models import User


class TestJobProvider:
    """Tests for JobProvider model."""

    def test_job_provider_create(self, db_session):
        """Test creating a JobProvider."""
        provider = JobProvider(
            name="LinkedIn",
            source_type=ProviderType.LINKEDIN,
            base_url="https://api.linkedin.com/v2",
            auth_type="api_key",
            rate_limit_per_minute=10,
            rate_limit_per_hour=100,
            enabled=True,
            config={"api_version": "v2"}
        )
        db_session.add(provider)
        db_session.commit()

        assert provider.id is not None
        assert provider.name == "LinkedIn"
        assert provider.source_type == ProviderType.LINKEDIN
        assert provider.base_url == "https://api.linkedin.com/v2"
        assert provider.enabled is True
        assert provider.rate_limit_per_minute == 10
        assert provider.config == {"api_version": "v2"}

    def test_job_provider_disabled(self, db_session):
        """Test creating a disabled provider."""
        provider = JobProvider(
            name="Indeed",
            source_type=ProviderType.INDEED,
            enabled=False
        )
        db_session.add(provider)
        db_session.commit()

        assert provider.enabled is False
        assert provider.id is not None

    def test_job_provider_unique_source_type(self, db_session):
        """Test that source_type must be unique."""
        provider1 = JobProvider(name="LinkedIn", source_type=ProviderType.LINKEDIN)
        db_session.add(provider1)
        db_session.commit()

        provider2 = JobProvider(name="Another LinkedIn", source_type=ProviderType.LINKEDIN)
        db_session.add(provider2)

        with pytest.raises(Exception):  # IntegrityError
            db_session.commit()


class TestIntegrationCredential:
    """Tests for IntegrationCredential model."""

    def test_integration_credential_create(self, db_session):
        """Test creating an IntegrationCredential."""
        user = User(email="cred_test@test.com", hashed_password="hash123")
        provider = JobProvider(name="LinkedIn", source_type=ProviderType.LINKEDIN)
        db_session.add_all([user, provider])
        db_session.commit()

        cred = IntegrationCredential(
            user_id=user.id,
            provider_id=provider.id,
            credential_type="api_key",
            key_name="api_key",
            encrypted_value="encrypted_data_placeholder"
        )
        db_session.add(cred)
        db_session.commit()

        assert cred.id is not None
        assert cred.user_id == user.id
        assert cred.provider_id == provider.id
        assert cred.credential_type == "api_key"
        assert cred.key_name == "api_key"
        assert cred.encrypted_value == "encrypted_data_placeholder"

    def test_integration_credential_user_provider_unique(self, db_session):
        """Test that user_id + provider_id + key_name must be unique."""
        user = User(email="cred_test2@test.com", hashed_password="hash123")
        provider = JobProvider(name="LinkedIn", source_type=ProviderType.LINKEDIN)
        db_session.add_all([user, provider])
        db_session.commit()

        cred1 = IntegrationCredential(
            user_id=user.id,
            provider_id=provider.id,
            credential_type="api_key",
            key_name="api_key",
            encrypted_value="encrypted_1"
        )
        cred2 = IntegrationCredential(
            user_id=user.id,
            provider_id=provider.id,
            credential_type="oauth_token",
            key_name="api_key",  # Same key_name
            encrypted_value="encrypted_2"
        )
        db_session.add_all([cred1, cred2])

        with pytest.raises(Exception):  # IntegrityError
            db_session.commit()


class TestJobSyncLog:
    """Tests for JobSyncLog model."""

    def test_job_sync_log_create(self, db_session):
        """Test creating a JobSyncLog."""
        provider = JobProvider(name="LinkedIn", source_type=ProviderType.LINKEDIN)
        db_session.add(provider)
        db_session.commit()

        sync_log = JobSyncLog(
            provider_id=provider.id,
            status="completed",
            jobs_found=50,
            jobs_new=10,
            jobs_updated=5,
            jobs_skipped=2,
            jobs_deduplicated=3,
            error_message=None,
            started_at=datetime.now(timezone.utc),
            completed_at=datetime.now(timezone.utc)
        )
        db_session.add(sync_log)
        db_session.commit()

        assert sync_log.id is not None
        assert sync_log.provider_id == provider.id
        assert sync_log.status == "completed"
        assert sync_log.jobs_found == 50
        assert sync_log.jobs_new == 10
        assert sync_log.jobs_updated == 5
        assert sync_log.jobs_skipped == 2
        assert sync_log.jobs_deduplicated == 3

    def test_job_sync_log_failed(self, db_session):
        """Test creating a failed sync log."""
        provider = JobProvider(name="Indeed", source_type=ProviderType.INDEED)
        db_session.add(provider)
        db_session.commit()

        sync_log = JobSyncLog(
            provider_id=provider.id,
            status="failed",
            jobs_found=0,
            error_message="API rate limit exceeded",
            stack_trace="Traceback (most recent call last)..."
        )
        db_session.add(sync_log)
        db_session.commit()

        assert sync_log.status == "failed"
        assert sync_log.error_message == "API rate limit exceeded"
        assert sync_log.stack_trace is not None

    def test_job_sync_log_search_params(self, db_session):
        """Test sync log with search parameters."""
        provider = JobProvider(name="Glassdoor", source_type=ProviderType.GLASSDOOR)
        db_session.add(provider)
        db_session.commit()

        sync_log = JobSyncLog(
            provider_id=provider.id,
            status="completed",
            jobs_found=25,
            jobs_new=15,
            sync_duration_ms=4523,
            search_params={"keywords": ["python"], "location": "San Francisco", "remote_only": True}
        )
        db_session.add(sync_log)
        db_session.commit()

        assert sync_log.search_params == {"keywords": ["python"], "location": "San Francisco", "remote_only": True}
        assert sync_log.sync_duration_ms == 4523