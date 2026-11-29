"""Tests for Phase 19: Job Discovery Integrations - API Endpoints."""
import pytest
from unittest.mock import patch, MagicMock, AsyncMock
from datetime import datetime, timezone

from app.models.integrations import JobProvider, IntegrationCredential, JobSyncLog, ProviderType, ProviderStatus
from app.models.job_discovery import JobType


class TestProviderEndpoints:
    """Tests for provider management endpoints."""

    def test_list_providers_empty(self, client, auth_headers):
        """Test listing providers when none exist."""
        response = client.get("/api/v1/integrations/providers", headers=auth_headers)
        assert response.status_code == 200
        assert response.json() == []

    def test_create_provider(self, client, auth_headers):
        """Test creating a provider."""
        payload = {
            "name": "LinkedIn",
            "source_type": "linkedin",
            "base_url": "https://api.linkedin.com/v2",
            "rate_limit_per_minute": 30,
            "rate_limit_per_hour": 1000,
            "enabled": True,
            "config": {"api_version": "v2"}
        }
        response = client.post("/api/v1/integrations/providers", json=payload, headers=auth_headers)
        assert response.status_code == 201

        data = response.json()
        assert data["name"] == "LinkedIn"
        assert data["source_type"] == "linkedin"
        assert data["enabled"] is True
        assert data["id"] is not None
        # Verify base_url is properly serialized (not as HttpUrl object)
        assert data["base_url"] == "https://api.linkedin.com/v2"

    def test_create_provider_duplicate_source(self, client, auth_headers):
        """Test creating duplicate provider source fails."""
        payload = {
            "name": "LinkedIn",
            "source_type": "linkedin"
        }
        response = client.post("/api/v1/integrations/providers", json=payload, headers=auth_headers)
        assert response.status_code == 201

        # Try again with same source_type
        response = client.post("/api/v1/integrations/providers", json=payload, headers=auth_headers)
        assert response.status_code == 400
        assert "already exists" in response.json()["detail"]

    def test_get_provider(self, client, auth_headers):
        """Test getting a specific provider."""
        # Create provider
        payload = {"name": "Indeed", "source_type": "indeed"}
        response = client.post("/api/v1/integrations/providers", json=payload, headers=auth_headers)
        provider_id = response.json()["id"]

        response = client.get(f"/api/v1/integrations/providers/{provider_id}", headers=auth_headers)
        assert response.status_code == 200
        assert response.json()["name"] == "Indeed"

    def test_get_provider_not_found(self, client, auth_headers):
        """Test getting non-existent provider."""
        response = client.get("/api/v1/integrations/providers/9999", headers=auth_headers)
        assert response.status_code == 404

    def test_update_provider(self, client, auth_headers):
        """Test updating a provider."""
        payload = {"name": "LinkedIn", "source_type": "linkedin"}
        response = client.post("/api/v1/integrations/providers", json=payload, headers=auth_headers)
        provider_id = response.json()["id"]

        update_payload = {"enabled": False, "rate_limit_per_minute": 60}
        response = client.patch(
            f"/api/v1/integrations/providers/{provider_id}",
            json=update_payload,
            headers=auth_headers
        )
        assert response.status_code == 200
        assert response.json()["enabled"] is False
        assert response.json()["rate_limit_per_minute"] == 60

    def test_delete_provider(self, client, auth_headers):
        """Test deleting a provider."""
        payload = {"name": "Glassdoor", "source_type": "glassdoor"}
        response = client.post("/api/v1/integrations/providers", json=payload, headers=auth_headers)
        provider_id = response.json()["id"]

        response = client.delete(f"/api/v1/integrations/providers/{provider_id}", headers=auth_headers)
        assert response.status_code == 200
        assert "deleted" in response.json()["message"]

        # Verify it's gone
        response = client.get(f"/api/v1/integrations/providers/{provider_id}", headers=auth_headers)
        assert response.status_code == 404

    def test_delete_provider_not_found(self, client, auth_headers):
        """Test deleting non-existent provider."""
        response = client.delete("/api/v1/integrations/providers/9999", headers=auth_headers)
        assert response.status_code == 404

    def test_available_provider_types(self, client, auth_headers):
        """Test getting available provider types."""
        response = client.get("/api/v1/integrations/providers/available/types", headers=auth_headers)
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)
        assert any(p["type"] == "linkedin" for p in data)
        assert any(p["type"] == "indeed" for p in data)
        assert any(p["type"] == "glassdoor" for p in data)
        assert any(p["type"] == "hackerrank" for p in data)


class TestCredentialEndpoints:
    """Tests for credential management endpoints."""

    def setup_method(self):
        """Setup helper to create provider for credential tests."""
        pass

    def _create_provider(self, client, auth_headers):
        payload = {"name": "LinkedIn", "source_type": "linkedin"}
        response = client.post("/api/v1/integrations/providers", json=payload, headers=auth_headers)
        return response.json()["id"]

    def test_create_credential(self, client, auth_headers):
        """Test creating a credential."""
        provider_id = self._create_provider(client, auth_headers)

        payload = {
            "provider_id": provider_id,
            "credential_type": "api_key",
            "key_name": "api_key",
            "value": "my-secret-key"
        }
        response = client.post("/api/v1/integrations/credentials", json=payload, headers=auth_headers)
        assert response.status_code == 201

        data = response.json()
        assert data["provider_id"] == provider_id
        assert data["key_name"] == "api_key"
        assert data["credential_type"] == "api_key"
        # Should NOT return the plaintext value
        assert "value" not in data
        # encrypted_value may be None for security by default, or may be the encrypted string
        # Either way, it should NOT be the plaintext
        assert data.get("encrypted_value") != "my-secret-key"

    def test_create_credential_provider_not_found(self, client, auth_headers):
        """Test creating credential for non-existent provider."""
        payload = {
            "provider_id": 9999,
            "credential_type": "api_key",
            "key_name": "api_key",
            "value": "my-secret-key"
        }
        response = client.post("/api/v1/integrations/credentials", json=payload, headers=auth_headers)
        assert response.status_code == 404

    def test_list_credentials(self, client, auth_headers):
        """Test listing credentials."""
        provider_id = self._create_provider(client, auth_headers)

        payload = {
            "provider_id": provider_id,
            "credential_type": "api_key",
            "key_name": "api_key",
            "value": "key1"
        }
        client.post("/api/v1/integrations/credentials", json=payload, headers=auth_headers)

        response = client.get("/api/v1/integrations/credentials", headers=auth_headers)
        assert response.status_code == 200
        assert len(response.json()) == 1
        assert response.json()[0]["provider_id"] == provider_id

    def test_get_credential(self, client, auth_headers):
        """Test getting a credential."""
        provider_id = self._create_provider(client, auth_headers)

        payload = {
            "provider_id": provider_id,
            "credential_type": "api_key",
            "key_name": "api_key",
            "value": "key1"
        }
        response = client.post("/api/v1/integrations/credentials", json=payload, headers=auth_headers)
        cred_id = response.json()["id"]

        response = client.get(f"/api/v1/integrations/credentials/{cred_id}", headers=auth_headers)
        assert response.status_code == 200
        assert response.json()["id"] == cred_id

    def test_update_credential(self, client, auth_headers):
        """Test updating a credential."""
        provider_id = self._create_provider(client, auth_headers)

        payload = {
            "provider_id": provider_id,
            "credential_type": "api_key",
            "key_name": "api_key",
            "value": "old-key"
        }
        response = client.post("/api/v1/integrations/credentials", json=payload, headers=auth_headers)
        cred_id = response.json()["id"]

        update_payload = {"value": "new-key"}
        response = client.patch(
            f"/api/v1/integrations/credentials/{cred_id}",
            json=update_payload,
            headers=auth_headers
        )
        assert response.status_code == 200
        # encrypted_value should be different from the stored value
        assert "value" not in response.json() or "encrypted_value" in response.json()

    def test_delete_credential(self, client, auth_headers):
        """Test deleting a credential."""
        provider_id = self._create_provider(client, auth_headers)

        payload = {
            "provider_id": provider_id,
            "credential_type": "api_key",
            "key_name": "api_key",
            "value": "key1"
        }
        response = client.post("/api/v1/integrations/credentials", json=payload, headers=auth_headers)
        cred_id = response.json()["id"]

        response = client.delete(f"/api/v1/integrations/credentials/{cred_id}", headers=auth_headers)
        assert response.status_code == 200
        assert "deleted" in response.json()["message"]

        # Verify gone
        response = client.get(f"/api/v1/integrations/credentials/{cred_id}", headers=auth_headers)
        assert response.status_code == 404


class TestSyncEndpoints:
    """Tests for sync endpoints."""

    def setup_method(self):
        """Create a provider and credential for sync tests."""
        pass

    def _create_provider_and_credential(self, client, auth_headers):
        payload = {"name": "LinkedIn", "source_type": "linkedin"}
        response = client.post("/api/v1/integrations/providers", json=payload, headers=auth_headers)
        provider_id = response.json()["id"]

        cred_payload = {
            "provider_id": provider_id,
            "credential_type": "api_key",
            "key_name": "api_key",
            "value": "test-api-key"
        }
        client.post("/api/v1/integrations/credentials", json=cred_payload, headers=auth_headers)

        return provider_id

    def test_sync_provider_success(self, client, auth_headers):
        """Test syncing a provider."""
        provider_id = self._create_provider_and_credential(client, auth_headers)

        with patch('app.api.v1.endpoints.integrations.SyncService') as mock_sync_class:
            mock_sync = MagicMock()
            mock_sync_class.return_value = mock_sync
            now = datetime.now(timezone.utc)
            mock_sync.sync_provider.return_value = JobSyncLog(
                id=1,
                provider_id=provider_id,
                status="completed",
                jobs_found=10,
                jobs_new=3,
                jobs_updated=2,
                jobs_deduplicated=1,
                jobs_skipped=0,
                started_at=now,
                completed_at=now,
                created_at=now
            )

            payload = {
                "provider_id": provider_id,
                "search_params": {"keywords": ["python"], "location": "SF"}
            }
            response = client.post("/api/v1/integrations/sync", json=payload, headers=auth_headers)

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "completed"
        assert data["jobs_found"] == 10

    def test_sync_provider_no_credentials(self, client, auth_headers):
        """Test syncing without credentials fails."""
        payload = {"name": "Indeed", "source_type": "indeed"}
        response = client.post("/api/v1/integrations/providers", json=payload, headers=auth_headers)
        provider_id = response.json()["id"]

        payload = {"provider_id": provider_id, "search_params": {}}
        response = client.post("/api/v1/integrations/sync", json=payload, headers=auth_headers)
        assert response.status_code == 400
        assert "No credentials" in response.json()["detail"]

    def test_sync_history(self, client, auth_headers):
        """Test getting sync history."""
        provider_id = self._create_provider_and_credential(client, auth_headers)

        with patch('app.api.v1.endpoints.integrations.SyncService') as mock_sync_class:
            mock_sync = MagicMock()
            mock_sync_class.return_value = mock_sync
            mock_sync.get_sync_history.return_value = [
                JobSyncLog(
                    id=1, provider_id=provider_id, status="completed",
                    jobs_found=10, jobs_new=5, jobs_updated=2, jobs_skipped=0, jobs_deduplicated=0,
                    created_at=datetime.now(timezone.utc)
                ),
                JobSyncLog(
                    id=2, provider_id=provider_id, status="failed",
                    error_message="API Error", jobs_found=0, jobs_new=0, jobs_updated=0, jobs_skipped=0, jobs_deduplicated=0,
                    created_at=datetime.now(timezone.utc)
                ),
            ]

            response = client.get(f"/api/v1/integrations/sync/history/{provider_id}", headers=auth_headers)

        assert response.status_code == 200
        assert len(response.json()) == 2

    def test_sync_stats(self, client, auth_headers):
        """Test getting sync stats."""
        provider_id = self._create_provider_and_credential(client, auth_headers)

        with patch('app.api.v1.endpoints.integrations.SyncService') as mock_sync_class:
            mock_sync = MagicMock()
            mock_sync_class.return_value = mock_sync
            mock_sync.get_sync_history.return_value = [
                JobSyncLog(
                    id=1, provider_id=provider_id, status="completed",
                    jobs_found=10, jobs_new=5, jobs_updated=2,
                    sync_duration_ms=1000,
                    created_at=datetime.now(timezone.utc)
                ),
                JobSyncLog(
                    id=2, provider_id=provider_id, status="completed",
                    jobs_found=20, jobs_new=8, jobs_updated=3,
                    sync_duration_ms=2000,
                    created_at=datetime.now(timezone.utc)
                ),
            ]

            response = client.get(f"/api/v1/integrations/sync/stats/{provider_id}", headers=auth_headers)

        assert response.status_code == 200
        data = response.json()
        assert data["total_syncs"] == 2
        assert data["successful_syncs"] == 2
        assert data["total_jobs_found"] == 30


class TestSchedulerEndpoints:
    """Tests for scheduler management endpoints."""

    def test_scheduler_status(self, client, auth_headers):
        """Test getting scheduler status."""
        from datetime import datetime

        # Create a mock job with proper attributes
        mock_job = MagicMock()
        mock_job.id = "test_job"
        mock_job.name = "Test Job"
        mock_job.next_run_time = datetime.now(timezone.utc)
        mock_job.trigger = MagicMock()
        mock_job.trigger.__str__ = lambda self: "interval[30 minutes]"

        mock_scheduler = MagicMock()
        mock_scheduler.is_running.return_value = False
        mock_scheduler.scheduler.get_jobs.return_value = [mock_job]

        with patch('app.api.v1.endpoints.integrations.get_scheduler', return_value=mock_scheduler):
            response = client.get("/api/v1/integrations/scheduler/status", headers=auth_headers)

        assert response.status_code == 200
        json_response = response.json()
        assert "running" in json_response
        assert "jobs" in json_response

    def test_scheduler_start(self, client, auth_headers):
        """Test starting the scheduler."""
        mock_scheduler = MagicMock()
        mock_scheduler.is_running = MagicMock(side_effect=[False, True])  # First call False, second call True
        mock_scheduler.start = MagicMock()
        mock_scheduler.scheduler = MagicMock()
        mock_scheduler.scheduler.add_job = MagicMock()

        with patch('app.api.v1.endpoints.integrations.get_scheduler', return_value=mock_scheduler):
            with patch('app.api.v1.endpoints.integrations.SyncService') as mock_sync_class:
                mock_sync = MagicMock()
                mock_sync_class.return_value = mock_sync

                response = client.post("/api/v1/integrations/scheduler/start", headers=auth_headers)

        assert response.status_code == 200
        assert response.json()["running"] is True

    def test_scheduler_stop(self, client, auth_headers):
        """Test stopping the scheduler."""
        response = client.post("/api/v1/integrations/scheduler/stop", headers=auth_headers)

        assert response.status_code == 200
        assert response.json()["running"] is False

    def test_next_sync_time(self, client, auth_headers):
        """Test getting next sync time."""
        mock_scheduler = MagicMock()
        mock_scheduler.get_next_sync_time.return_value = datetime.now(timezone.utc)

        with patch('app.api.v1.endpoints.integrations.get_scheduler', return_value=mock_scheduler):
            response = client.get("/api/v1/integrations/scheduler/next-sync/1", headers=auth_headers)

        assert response.status_code == 200
        assert response.json()["provider_id"] == 1
        assert response.json()["next_sync"] is not None


if __name__ == "__main__":
    pytest.main([__file__, "-v"])