"""Tests for Phase 19: Job Discovery Integrations - Pydantic Schemas."""
import pytest
from datetime import datetime
from pydantic import ValidationError

from app.schemas.integrations import (
    JobProviderCreate, JobProviderUpdate, JobProviderResponse,
    IntegrationCredentialCreate, IntegrationCredentialUpdate, IntegrationCredentialResponse,
    JobSyncLogResponse, JobSyncHistoryResponse,
    ProviderHealthResponse, ProviderHealthListResponse,
    ManualSyncRequest, ManualSyncResponse,
)
from app.models.integrations import ProviderType


class TestJobProviderSchemas:
    """Tests for JobProvider schemas."""

    def test_job_provider_create_valid(self):
        """Test creating a valid JobProviderCreate."""
        provider = JobProviderCreate(
            name="LinkedIn",
            source_type=ProviderType.LINKEDIN,
            base_url="https://api.linkedin.com/v2",
            auth_type="api_key",
            rate_limit_per_minute=10,
            rate_limit_per_hour=100,
            enabled=True,
            config={"api_version": "v2"}
        )
        assert provider.name == "LinkedIn"
        assert provider.source_type == ProviderType.LINKEDIN
        assert str(provider.base_url) == "https://api.linkedin.com/v2"
        assert provider.rate_limit_per_minute == 10

    def test_job_provider_create_defaults(self):
        """Test JobProviderCreate with default values."""
        provider = JobProviderCreate(
            name="Indeed",
            source_type=ProviderType.INDEED
        )
        assert provider.auth_type == "api_key"
        assert provider.rate_limit_per_minute == 10
        assert provider.rate_limit_per_hour == 100
        assert provider.enabled is True
        assert provider.config is None

    def test_job_provider_create_validation_errors(self):
        """Test validation errors for JobProviderCreate."""
        # rate_limit_per_minute must be >= 1
        with pytest.raises(ValidationError):
            JobProviderCreate(
                name="Test",
                source_type=ProviderType.LINKEDIN,
                rate_limit_per_minute=0
            )

        # rate_limit_per_minute max 1000
        with pytest.raises(ValidationError):
            JobProviderCreate(
                name="Test",
                source_type=ProviderType.LINKEDIN,
                rate_limit_per_minute=1001
            )

        # rate_limit_per_hour max 10000
        with pytest.raises(ValidationError):
            JobProviderCreate(
                name="Test",
                source_type=ProviderType.LINKEDIN,
                rate_limit_per_hour=10001
            )

    def test_job_provider_update(self):
        """Test JobProviderUpdate schema."""
        update = JobProviderUpdate(
            enabled=False,
            rate_limit_per_minute=5
        )
        assert update.enabled is False
        assert update.rate_limit_per_minute == 5
        assert update.name is None
        assert update.base_url is None

    def test_job_provider_response(self):
        """Test JobProviderResponse schema."""
        now = datetime.now()
        provider = JobProviderResponse(
            id=1,
            name="LinkedIn",
            source_type=ProviderType.LINKEDIN,
            base_url="https://api.linkedin.com/v2",
            auth_type="api_key",
            rate_limit_per_minute=10,
            rate_limit_per_hour=100,
            enabled=True,
            config={"api_version": "v2"},
            created_at=now,
            updated_at=now
        )
        assert provider.id == 1
        assert provider.name == "LinkedIn"


class TestIntegrationCredentialSchemas:
    """Tests for IntegrationCredential schemas."""

    def test_integration_credential_create(self):
        """Test creating an IntegrationCredentialCreate."""
        cred = IntegrationCredentialCreate(
            provider_id=1,
            credential_type="api_key",
            key_name="api_key",
            value="secret_key_123"
        )
        assert cred.provider_id == 1
        assert cred.credential_type == "api_key"
        assert cred.key_name == "api_key"
        assert cred.value == "secret_key_123"

    def test_integration_credential_create_empty_value_fails(self):
        """Test that empty value fails validation."""
        with pytest.raises(ValidationError):
            IntegrationCredentialCreate(
                provider_id=1,
                credential_type="api_key",
                key_name="api_key",
                value=""
            )

    def test_integration_credential_update(self):
        """Test IntegrationCredentialUpdate schema."""
        update = IntegrationCredentialUpdate(value="new_secret_key")
        assert update.value == "new_secret_key"

    def test_integration_credential_response(self):
        """Test IntegrationCredentialResponse schema (no sensitive data)."""
        now = datetime.now()
        cred = IntegrationCredentialResponse(
            id=1,
            provider_id=1,
            user_id=1,
            credential_type="api_key",
            key_name="api_key",
            created_at=now,
            updated_at=now
        )
        assert cred.id == 1
        assert cred.credential_type == "api_key"
        # Note: value/encrypted_value is not in response


class TestJobSyncLogSchemas:
    """Tests for JobSyncLog schemas."""

    def test_job_sync_log_response(self):
        """Test JobSyncLogResponse schema."""
        now = datetime.now()
        sync_log = JobSyncLogResponse(
            id=1,
            provider_id=1,
            status="completed",
            jobs_found=50,
            jobs_new=10,
            jobs_updated=5,
            jobs_skipped=2,
            jobs_deduplicated=3,
            error_message=None,
            stack_trace=None,
            sync_duration_ms=4523,
            search_params={"keywords": ["python"]},
            started_at=now,
            completed_at=now,
            created_at=now
        )
        assert sync_log.jobs_found == 50
        assert sync_log.jobs_new == 10
        assert sync_log.status == "completed"

    def test_job_sync_log_response_failed(self):
        """Test JobSyncLogResponse for failed sync."""
        now = datetime.now()
        sync_log = JobSyncLogResponse(
            id=2,
            provider_id=1,
            status="failed",
            jobs_found=0,
            jobs_new=0,
            jobs_updated=0,
            jobs_skipped=0,
            jobs_deduplicated=0,
            error_message="API rate limit exceeded",
            stack_trace="Traceback...",
            sync_duration_ms=100,
            search_params={},
            started_at=now,
            completed_at=now,
            created_at=now
        )
        assert sync_log.status == "failed"
        assert sync_log.error_message == "API rate limit exceeded"


class TestManualSyncSchemas:
    """Tests for ManualSync schemas."""

    def test_manual_sync_request_defaults(self):
        """Test ManualSyncRequest with default values."""
        req = ManualSyncRequest()
        assert req.keywords is None
        assert req.location is None
        assert req.page == 1
        assert req.limit == 50

    def test_manual_sync_request_with_params(self):
        """Test ManualSyncRequest with search parameters."""
        req = ManualSyncRequest(
            keywords=["python", "django"],
            location="San Francisco",
            job_types=["full_time"],
            job_levels=["senior"],
            remote_only=True,
            salary_min=120000,
            page=1,
            limit=20
        )
        assert req.keywords == ["python", "django"]
        assert req.location == "San Francisco"
        assert req.remote_only is True

    def test_manual_sync_response(self):
        """Test ManualSyncResponse schema."""
        resp = ManualSyncResponse(
            job_id=1,
            source_type=ProviderType.LINKEDIN,
            status="completed",
            message="Successfully synced 25 jobs"
        )
        assert resp.job_id == 1
        assert resp.source_type == ProviderType.LINKEDIN
        assert resp.status == "completed"


class TestProviderHealthSchemas:
    """Tests for ProviderHealth schemas."""

    def test_provider_health_response(self):
        """Test ProviderHealthResponse schema."""
        now = datetime.now()
        health = ProviderHealthResponse(
            provider_id=1,
            provider_name="LinkedIn",
            source_type=ProviderType.LINKEDIN,
            enabled=True,
            last_sync_status="completed",
            last_sync_at=now,
            error_message=None,
            rate_limit_remaining=100,
            is_healthy=True
        )
        assert health.provider_name == "LinkedIn"
        assert health.is_healthy is True

    def test_provider_health_unhealthy(self):
        """Test ProviderHealthResponse for unhealthy provider."""
        health = ProviderHealthResponse(
            provider_id=1,
            provider_name="Indeed",
            source_type=ProviderType.INDEED,
            enabled=True,
            last_sync_status="failed",
            error_message="Authentication failed",
            rate_limit_remaining=0,
            is_healthy=False
        )
        assert health.is_healthy is False
        assert health.error_message == "Authentication failed"


class TestProviderHealthListResponse:
    """Tests for ProviderHealthListResponse schema."""

    def test_provider_health_list_response(self):
        """Test ProviderHealthListResponse schema."""
        now = datetime.now()
        health1 = ProviderHealthResponse(
            provider_id=1,
            provider_name="LinkedIn",
            source_type=ProviderType.LINKEDIN,
            enabled=True,
            is_healthy=True
        )
        health2 = ProviderHealthResponse(
            provider_id=2,
            provider_name="Indeed",
            source_type=ProviderType.INDEED,
            enabled=False,
            is_healthy=False
        )
        response = ProviderHealthListResponse(
            timestamp=now,
            providers=[health1, health2]
        )
        assert response.timestamp == now
        assert len(response.providers) == 2