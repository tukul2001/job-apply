# Phase 19: Job Discovery Integrations Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Implement a unified job provider integration layer with API key management, job source configuration, background job sync, and job normalization for the AI Career Agent.

**Architecture:** Build on existing Job Discovery module patterns. Add new models (JobProvider, IntegrationCredential, JobSyncLog), create a provider interface with adapters for LinkedIn/Indeed/Glassdoor/HackerRank, implement encrypted credential storage, build configuration API endpoints, and add background sync with exponential backoff. Follow existing service patterns in `backend/app/services/integrations/`.

**Tech Stack:** FastAPI, SQLAlchemy, Pydantic, Alembic, httpx, cryptography (Fernet for encryption), APScheduler for background tasks.

**Spec:** User requirements in the task description.

---

## Global Constraints

- Use existing patterns from `backend/app/services/job_discovery/` for services
- Follow existing API patterns in `backend/app/api/v1/endpoints/job_discovery.py`
- Use existing model patterns from `backend/app/models/job_discovery.py`
- Encrypt API keys at rest using Fernet (cryptography library)
- Never hardcode credentials
- Support rate limiting per provider
- Background jobs use APScheduler or similar
- Tests in `backend/tests/test_integrations/`
- Documentation in `docs/PHASE_19_INTEGRATIONS.md`
- Follow existing schema patterns in `backend/app/schemas/job_discovery.py`

---

## Review Focus

| Input/Condition | Expected Behavior |
|-----------------|-------------------|
| Invalid/expired API key during sync | Graceful failure with error logged, exponential backoff, provider marked unhealthy |
| Duplicate job from multiple sources | Deduplicated by title+company+location hash, source_count incremented, confidence updated |
| Rate limit exceeded (429) | Auto-wait with Retry-After header, retry with exponential backoff, log warning |
| Provider API returns malformed data | Normalization handles missing fields gracefully, logs warning, continues processing |
| Background sync runs while manual sync in progress | Concurrent sync protection, manual sync takes priority, background skips if busy |

---

## File Structure Map

```
backend/
├── app/
│   ├── models/
│   │   └── integrations.py          # NEW: JobProvider, IntegrationCredential, JobSyncLog
│   ├── schemas/
│   │   └── integrations.py          # NEW: Pydantic schemas for integrations
│   ├── services/
│   │   └── integrations/
│   │       ├── __init__.py
│   │       ├── base.py              # NEW: BaseProvider interface
│   │       ├── linkedin.py          # NEW: LinkedIn adapter
│   │       ├── indeed.py            # NEW: Indeed adapter
│   │       ├── glassdoor.py         # NEW: Glassdoor adapter
│   │       ├── hackerrank.py        # NEW: HackerRank adapter
│   │       ├── credential_service.py # NEW: Encrypted credential management
│   │       ├── sync_service.py      # NEW: Background job sync with backoff
│   │       └── provider_factory.py  # NEW: Provider factory/registry
│   ├── api/v1/endpoints/
│   │   └── integrations.py          # NEW: Integration API endpoints
│   └── core/
│       └── security.py              # MODIFY: Add encryption utilities
├── alembic/versions/
│   └── <new_migration>.py           # NEW: Database migration
├── tests/
│   └── test_integrations/
│       ├── __init__.py
│       ├── test_base_provider.py
│       ├── test_linkedin_provider.py
│       ├── test_credential_service.py
│       ├── test_sync_service.py
│       └── test_integration_endpoints.py
└── docs/
    └── PHASE_19_INTEGRATIONS.md     # NEW: Documentation
```

---

## Task 1: Database Models & Migration

**Files:**
- Create: `backend/app/models/integrations.py`
- Create: `backend/alembic/versions/<timestamp>_add_integration_models.py`

**Interfaces:**
- Produces: `JobProvider`, `IntegrationCredential`, `JobSyncLog` SQLAlchemy models
- Consumed by: Task 2 (schemas), Task 3 (credential service), Task 4 (sync service), Task 5 (API endpoints)

### Steps

- [ ] **Step 1: Write the failing test**

```python
# backend/tests/test_integrations/test_models.py
def test_integration_models_created(db_session):
    from app.models.integrations import JobProvider, IntegrationCredential, JobSyncLog
    
    # Test JobProvider
    provider = JobProvider(
        name="LinkedIn",
        source_type="linkedin",
        base_url="https://api.linkedin.com",
        rate_limit_per_minute=10,
        rate_limit_per_hour=100,
        enabled=True,
        config={"api_version": "v2"}
    )
    db_session.add(provider)
    db_session.commit()
    
    assert provider.id is not None
    assert provider.name == "LinkedIn"
    assert provider.enabled is True
    
    # Test IntegrationCredential
    from app.models.models import User
    user = User(email="test@test.com", hashed_password="hash")
    db_session.add(user)
    db_session.commit()
    
    cred = IntegrationCredential(
        user_id=user.id,
        provider_id=provider.id,
        credential_type="api_key",
        encrypted_value="encrypted_data",
        key_name="api_key"
    )
    db_session.add(cred)
    db_session.commit()
    
    assert cred.id is not None
    assert cred.user_id == user.id
    assert cred.provider_id == provider.id
    
    # Test JobSyncLog
    sync_log = JobSyncLog(
        provider_id=provider.id,
        status="completed",
        jobs_found=50,
        jobs_new=10,
        jobs_updated=5,
        error_message=None
    )
    db_session.add(sync_log)
    db_session.commit()
    
    assert sync_log.id is not None
    assert sync_log.status == "completed"
    assert sync_log.jobs_found == 50
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest backend/tests/test_integrations/test_models.py -v`
Expected: FAIL - module `app.models.integrations` not found

- [ ] **Step 3: Implement `backend/app/models/integrations.py`**

Create the three models with proper relationships, indexes, and constraints following existing patterns from `job_discovery.py`.

- [ ] **Step 4: Create Alembic migration**

Run: `cd backend && alembic revision --autogenerate -m "add_integration_models"`

- [ ] **Step 5: Run migration and verify**

Run: `cd backend && alembic upgrade head`
Run: `pytest backend/tests/test_integrations/test_models.py -v`
Expected: PASS

---

## Task 2: Pydantic Schemas for Integrations

**Files:**
- Create: `backend/app/schemas/integrations.py`
- Modify: `backend/app/schemas/__init__.py:78` (add imports)

**Interfaces:**
- Consumes: Models from Task 1
- Produces: Request/Response schemas for API endpoints
- Consumed by: Task 5 (API endpoints)

### Steps

- [ ] **Step 1: Write the failing test**

```python
# backend/tests/test_integrations/test_schemas.py
def test_integration_schemas():
    from app.schemas.integrations import (
        JobProviderCreate, JobProviderUpdate, JobProviderResponse,
        IntegrationCredentialCreate, IntegrationCredentialResponse,
        JobSyncLogResponse
    )
    
    # Test JobProviderCreate
    provider_in = JobProviderCreate(
        name="LinkedIn",
        source_type="linkedin",
        base_url="https://api.linkedin.com/v2",
        rate_limit_per_minute=10,
        rate_limit_per_hour=100,
        enabled=True,
        config={"api_version": "v2"}
    )
    assert provider_in.name == "LinkedIn"
    assert provider_in.source_type == "linkedin"
    
    # Test IntegrationCredentialCreate (no encrypted_value in request)
    cred_in = IntegrationCredentialCreate(
        provider_id=1,
        credential_type="api_key",
        key_name="api_key",
        value="secret_key_123"  # plaintext input, encrypted on server
    )
    assert cred_in.value == "secret_key_123"
    
    # Test JobSyncLogResponse
    from datetime import datetime
    sync_out = JobSyncLogResponse(
        id=1,
        provider_id=1,
        status="completed",
        jobs_found=50,
        jobs_new=10,
        jobs_updated=5,
        error_message=None,
        started_at=datetime.now(),
        completed_at=datetime.now(),
        created_at=datetime.now()
    )
    assert sync_out.jobs_found == 50
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest backend/tests/test_integrations/test_schemas.py -v`
Expected: FAIL - module `app.schemas.integrations` not found

- [ ] **Step 3: Implement `backend/app/schemas/integrations.py`**

Define all request/response schemas with proper validation, following patterns from `job_discovery.py`.

- [ ] **Step 4: Update `backend/app/schemas/__init__.py`**

Add exports for new schemas.

- [ ] **Step 5: Run test to verify it passes**

Run: `pytest backend/tests/test_integrations/test_schemas.py -v`
Expected: PASS

---

## Task 3: Encryption Utilities & Credential Service

**Files:**
- Modify: `backend/app/core/security.py` (add encrypt/decrypt functions)
- Create: `backend/app/services/integrations/credential_service.py`

**Interfaces:**
- Consumes: Models from Task 1, encryption key from env
- Produces: `CredentialService` class with CRUD for encrypted credentials
- Consumed by: Task 4 (sync service), Task 5 (API endpoints)

### Steps

- [ ] **Step 1: Write the failing test**

```python
# backend/tests/test_integrations/test_credential_service.py
def test_credential_encryption(db_session):
    from app.services.integrations.credential_service import CredentialService
    from app.models.models import User
    from app.models.integrations import JobProvider
    
    user = User(email="test@test.com", hashed_password="hash")
    db_session.add(user)
    db_session.commit()
    
    provider = JobProvider(name="Test", source_type="linkedin", enabled=True)
    db_session.add(provider)
    db_session.commit()
    
    service = CredentialService(db_session)
    
    # Test create credential
    cred = service.create_credential(
        user_id=user.id,
        provider_id=provider.id,
        credential_type="api_key",
        key_name="api_key",
        value="secret_key_123"
    )
    assert cred.id is not None
    assert cred.encrypted_value != "secret_key_123"  # Should be encrypted
    
    # Test get decrypted value
    decrypted = service.get_decrypted_value(cred.id, user.id)
    assert decrypted == "secret_key_123"
    
    # Test list credentials (without decrypted values)
    creds = service.list_user_credentials(user.id)
    assert len(creds) == 1
    assert creds[0].encrypted_value != "secret_key_123"
    
    # Test update credential
    updated = service.update_credential(cred.id, user.id, value="new_secret")
    assert updated is not None
    decrypted = service.get_decrypted_value(cred.id, user.id)
    assert decrypted == "new_secret"
    
    # Test delete credential
    service.delete_credential(cred.id, user.id)
    creds = service.list_user_credentials(user.id)
    assert len(creds) == 0
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest backend/tests/test_integrations/test_credential_service.py -v`
Expected: FAIL - module not found

- [ ] **Step 3: Add encryption utilities to `backend/app/core/security.py`**

Add `encrypt_value(value: str) -> str` and `decrypt_value(encrypted: str) -> str` using Fernet with key from `ENCRYPTION_KEY` env var.

- [ ] **Step 4: Implement `backend/app/services/integrations/credential_service.py`**

Create `CredentialService` class with CRUD methods, using encryption utilities.

- [ ] **Step 5: Run test to verify it passes**

Run: `pytest backend/tests/test_integrations/test_credential_service.py -v`
Expected: PASS

---

## Task 4: Provider Interface & Adapters

**Files:**
- Create: `backend/app/services/integrations/base.py`
- Create: `backend/app/services/integrations/linkedin.py`
- Create: `backend/app/services/integrations/indeed.py`
- Create: `backend/app/services/integrations/glassdoor.py`
- Create: `backend/app/services/integrations/hackerrank.py`
- Create: `backend/app/services/integrations/provider_factory.py`

**Interfaces:**
- Consumes: BaseScraper patterns from job_discovery, CredentialService from Task 3
- Produces: `BaseProvider` abstract class, concrete adapters, `ProviderFactory`
- Consumed by: Task 6 (sync service), Task 5 (API endpoints)

### Steps

- [ ] **Step 1: Write the failing test**

```python
# backend/tests/test_integrations/test_base_provider.py
import pytest
from unittest.mock import AsyncMock, MagicMock
from app.services.integrations.base import BaseProvider, ProviderConfig
from app.services.integrations.linkedin import LinkedInProvider
from app.services.integrations.indeed import IndeedProvider
from app.models.integrations import JobProvider

def test_base_provider_interface():
    """Test that BaseProvider defines required interface."""
    # Verify abstract methods exist
    assert hasattr(BaseProvider, 'search_jobs')
    assert hasattr(BaseProvider, 'get_job_details')
    assert hasattr(BaseProvider, 'test_connection')
    
    # Verify ProviderConfig exists
    config = ProviderConfig(
        api_key="test_key",
        base_url="https://api.test.com",
        rate_limit_per_minute=10,
        rate_limit_per_hour=100
    )
    assert config.api_key == "test_key"

def test_linkedin_provider_initialization():
    """Test LinkedIn provider can be instantiated."""
    config = ProviderConfig(api_key="test_key", base_url="https://api.linkedin.com/v2")
    provider = LinkedInProvider(config)
    assert provider.config == config
    assert provider.source_name == "linkedin"

def test_indeed_provider_initialization():
    """Test Indeed provider can be instantiated."""
    config = ProviderConfig(api_key="test_key", base_url="https://api.indeed.com/ads")
    provider = IndeedProvider(config)
    assert provider.config == config
    assert provider.source_name == "indeed"

def test_provider_factory():
    """Test ProviderFactory creates correct provider."""
    from app.services.integrations.provider_factory import ProviderFactory
    
    factory = ProviderFactory()
    
    # Register providers
    factory.register("linkedin", LinkedInProvider)
    factory.register("indeed", IndeedProvider)
    
    config = ProviderConfig(api_key="test")
    linkedin = factory.create("linkedin", config)
    assert isinstance(linkedin, LinkedInProvider)
    
    indeed = factory.create("indeed", config)
    assert isinstance(indeed, IndeedProvider)
    
    # Unknown provider raises error
    with pytest.raises(ValueError):
        factory.create("unknown", config)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest backend/tests/test_integrations/test_base_provider.py -v`
Expected: FAIL - modules not found

- [ ] **Step 3: Implement `backend/app/services/integrations/base.py`**

Define `ProviderConfig` dataclass, `BaseProvider` abstract class with:
- `search_jobs(keywords, location, job_type, job_level, remote_only, page, limit) -> List[NormalizedJobData]`
- `get_job_details(job_url) -> NormalizedJobData`
- `test_connection() -> bool`
- Rate limiting logic (reuse from BaseScraper)
- HTTP client with retries

- [ ] **Step 4: Implement provider adapters**

Create `LinkedInProvider`, `IndeedProvider`, `GlassdoorProvider`, `HackerRankProvider` in separate files. Each implements the abstract methods. For now, return mock data structures (actual API integration requires real API keys).

- [ ] **Step 5: Implement `backend/app/services/integrations/provider_factory.py`**

Create `ProviderFactory` class with register/create methods.

- [ ] **Step 6: Run test to verify it passes**

Run: `pytest backend/tests/test_integrations/test_base_provider.py -v`
Expected: PASS

---

## Task 5: Background Sync Service

**Files:**
- Create: `backend/app/services/integrations/sync_service.py`

**Interfaces:**
- Consumes: Models from Task 1, CredentialService from Task 3, ProviderFactory from Task 4, JobNormalizer from job_discovery
- Produces: `SyncService` class with sync methods and background task support
- Consumed by: Task 6 (API endpoints for manual sync), APScheduler for periodic runs

### Steps

- [ ] **Step 1: Write the failing test**

```python
# backend/tests/test_integrations/test_sync_service.py
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from datetime import datetime, timezone
from app.services.integrations.sync_service import SyncService
from app.models.integrations import JobProvider, JobSyncLog
from app.models.job_discovery import NormalizedJob, JobSource, JobType, JobLevel, JobStatus

def test_sync_service_initialization(db_session):
    """Test SyncService can be created."""
    service = SyncService(db_session)
    assert service.db == db_session

@patch('app.services.integrations.sync_service.ProviderFactory')
def test_sync_provider_success(mock_factory, db_session):
    """Test successful provider sync."""
    from app.services.integrations.base import NormalizedJobData
    
    # Setup provider
    provider = JobProvider(
        id=1,
        name="LinkedIn",
        source_type="linkedin",
        enabled=True,
        rate_limit_per_minute=10,
        rate_limit_per_hour=100
    )
    db_session.add(provider)
    db_session.commit()
    
    # Mock provider
    mock_provider = AsyncMock()
    mock_provider.search_jobs.return_value = [
        NormalizedJobData(
            source_job_id="job_1",
            source_url="https://linkedin.com/job/1",
            title="Software Engineer",
            company_name="Test Corp",
            location="San Francisco, CA",
            remote_type="remote",
            job_type=JobType.FULL_TIME,
            job_level=JobLevel.SENIOR,
            salary_min=120000,
            salary_max=180000,
            description="Python, React, AWS",
            skills_required=["python", "react", "aws"]
        )
    ]
    mock_factory.create.return_value = mock_provider
    
    service = SyncService(db_session)
    service.provider_factory = mock_factory
    
    # Run sync
    result = service.sync_provider(provider_id=1, search_params={"keywords": ["python"]})
    
    assert result.status == "completed"
    assert result.jobs_found == 1
    assert result.jobs_new == 1
    
    # Check sync log created
    sync_log = db_session.query(JobSyncLog).first()
    assert sync_log is not None
    assert sync_log.status == "completed"
    assert sync_log.jobs_found == 1

@patch('app.services.integrations.sync_service.ProviderFactory')
def test_sync_provider_rate_limit_handling(mock_factory, db_session):
    """Test sync handles rate limiting with exponential backoff."""
    import httpx
    from app.services.integrations.base import NormalizedJobData
    
    provider = JobProvider(
        id=1, name="LinkedIn", source_type="linkedin", enabled=True,
        rate_limit_per_minute=10, rate_limit_per_hour=100
    )
    db_session.add(provider)
    db_session.commit()
    
    # Mock provider that raises 429 then succeeds
    mock_provider = AsyncMock()
    mock_provider.search_jobs.side_effect = [
        httpx.HTTPStatusError("Rate limited", request=MagicMock(), response=MagicMock(status_code=429, headers={"Retry-After": "1"})),
        [NormalizedJobData(source_job_id="job_1", source_url="https://test.com/1", title="Engineer", company_name="Test")]
    ]
    mock_factory.create.return_value = mock_provider
    
    service = SyncService(db_session)
    service.provider_factory = mock_factory
    service.max_retries = 2
    
    result = service.sync_provider(provider_id=1, search_params={})
    
    # Should retry and eventually succeed
    assert result.status == "completed"
    assert mock_provider.search_jobs.call_count == 2

def test_sync_provider_not_enabled(db_session):
    """Test sync skips disabled provider."""
    provider = JobProvider(
        id=1, name="LinkedIn", source_type="linkedin", enabled=False,
        rate_limit_per_minute=10, rate_limit_per_hour=100
    )
    db_session.add(provider)
    db_session.commit()
    
    service = SyncService(db_session)
    result = service.sync_provider(provider_id=1, search_params={})
    
    assert result.status == "skipped"
    assert "disabled" in result.error_message.lower()

def test_get_sync_history(db_session):
    """Test retrieving sync history."""
    provider = JobProvider(id=1, name="Test", source_type="linkedin", enabled=True)
    db_session.add(provider)
    db_session.commit()
    
    # Add sync logs
    log1 = JobSyncLog(provider_id=1, status="completed", jobs_found=10, jobs_new=5, created_at=datetime.now(timezone.utc))
    log2 = JobSyncLog(provider_id=1, status="failed", jobs_found=0, jobs_new=0, error_message="API Error", created_at=datetime.now(timezone.utc))
    db_session.add_all([log1, log2])
    db_session.commit()
    
    service = SyncService(db_session)
    history = service.get_sync_history(provider_id=1, limit=10)
    
    assert len(history) == 2
    assert history[0].status == "failed"  # Most recent first
    assert history[1].status == "completed"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest backend/tests/test_integrations/test_sync_service.py -v`
Expected: FAIL - module not found

- [ ] **Step 3: Implement `backend/app/services/integrations/sync_service.py`**

Create `SyncService` class with:
- `sync_provider(provider_id, search_params)` - main sync method
- `sync_all_providers(search_params)` - sync all enabled providers
- Exponential backoff for retries (configurable max retries)
- Rate limit handling with Retry-After header
- JobNormalizer integration for deduplication
- JobSyncLog creation for each sync attempt
- `get_sync_history(provider_id, limit)` - retrieve sync logs

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest backend/tests/test_integrations/test_sync_service.py -v`
Expected: PASS

---

## Task 6: Integration API Endpoints

**Files:**
- Create: `backend/app/api/v1/endpoints/integrations.py`
- Modify: `backend/app/api/v1/api.py` (add router)

**Interfaces:**
- Consumes: Schemas from Task 2, CredentialService from Task 3, SyncService from Task 4, JobProvider model from Task 1
- Produces: REST API endpoints for integrations management

### Steps

- [ ] **Step 1: Write the failing test**

```python
# backend/tests/test_integrations/test_integration_endpoints.py
def test_list_job_sources(client, auth_headers, db_session):
    """Test GET /api/v1/integrations/job-sources"""
    from app.models.integrations import JobProvider
    
    provider = JobProvider(name="LinkedIn", source_type="linkedin", enabled=True)
    db_session.add(provider)
    db_session.commit()
    
    res = client.get("/api/v1/integrations/job-sources", headers=auth_headers)
    assert res.status_code == 200
    data = res.json()
    assert len(data) == 1
    assert data[0]["name"] == "LinkedIn"

def test_create_job_source(client, auth_headers, db_session):
    """Test POST /api/v1/integrations/job-sources"""
    payload = {
        "name": "LinkedIn",
        "source_type": "linkedin",
        "base_url": "https://api.linkedin.com/v2",
        "rate_limit_per_minute": 10,
        "rate_limit_per_hour": 100,
        "enabled": True,
        "config": {"api_version": "v2"}
    }
    res = client.post("/api/v1/integrations/job-sources", json=payload, headers=auth_headers)
    assert res.status_code == 201
    data = res.json()
    assert data["name"] == "LinkedIn"
    assert data["enabled"] is True

def test_update_job_source(client, auth_headers, db_session):
    """Test PUT /api/v1/integrations/job-sources/{id}"""
    from app.models.integrations import JobProvider
    
    provider = JobProvider(name="LinkedIn", source_type="linkedin", enabled=True)
    db_session.add(provider)
    db_session.commit()
    
    payload = {"enabled": False, "rate_limit_per_minute": 5}
    res = client.put(f"/api/v1/integrations/job-sources/{provider.id}", json=payload, headers=auth_headers)
    assert res.status_code == 200
    data = res.json()
    assert data["enabled"] is False
    assert data["rate_limit_per_minute"] == 5

def test_delete_job_source(client, auth_headers, db_session):
    """Test DELETE /api/v1/integrations/job-sources/{id}"""
    from app.models.integrations import JobProvider
    
    provider = JobProvider(name="LinkedIn", source_type="linkedin", enabled=True)
    db_session.add(provider)
    db_session.commit()
    
    res = client.delete(f"/api/v1/integrations/job-sources/{provider.id}", headers=auth_headers)
    assert res.status_code == 200
    
    # Verify deleted
    res = client.get("/api/v1/integrations/job-sources", headers=auth_headers)
    assert len(res.json()) == 0

def test_configure_provider_credentials(client, auth_headers, db_session):
    """Test POST /api/v1/integrations/job-sources/{id}/credentials"""
    from app.models.integrations import JobProvider
    
    provider = JobProvider(name="LinkedIn", source_type="linkedin", enabled=True)
    db_session.add(provider)
    db_session.commit()
    
    payload = {
        "credential_type": "api_key",
        "key_name": "api_key",
        "value": "secret_key_123"
    }
    res = client.post(f"/api/v1/integrations/job-sources/{provider.id}/credentials", json=payload, headers=auth_headers)
    assert res.status_code == 201
    data = res.json()
    assert data["credential_type"] == "api_key"
    assert data["key_name"] == "api_key"
    # Value should NOT be returned
    assert "value" not in data

def test_list_provider_credentials(client, auth_headers, db_session):
    """Test GET /api/v1/integrations/job-sources/{id}/credentials"""
    from app.models.integrations import JobProvider, IntegrationCredential
    from app.core.security import encrypt_value
    
    provider = JobProvider(name="LinkedIn", source_type="linkedin", enabled=True)
    db_session.add(provider)
    db_session.commit()
    
    # Add credential directly
    cred = IntegrationCredential(
        user_id=1, provider_id=provider.id,
        credential_type="api_key", key_name="api_key",
        encrypted_value=encrypt_value("secret")
    )
    db_session.add(cred)
    db_session.commit()
    
    res = client.get(f"/api/v1/integrations/job-sources/{provider.id}/credentials", headers=auth_headers)
    assert res.status_code == 200
    data = res.json()
    assert len(data) == 1
    assert data[0]["credential_type"] == "api_key"

def test_manual_sync(client, auth_headers, db_session):
    """Test POST /api/v1/integrations/job-sources/{id}/sync"""
    from app.models.integrations import JobProvider
    
    provider = JobProvider(name="LinkedIn", source_type="linkedin", enabled=True)
    db_session.add(provider)
    db_session.commit()
    
    res = client.post(f"/api/v1/integrations/job-sources/{provider.id}/sync", 
                      json={"keywords": ["python"], "location": "San Francisco"}, 
                      headers=auth_headers)
    assert res.status_code == 200
    data = res.json()
    assert "job_id" in data or "status" in data

def test_health_check(client, auth_headers, db_session):
    """Test GET /api/v1/integrations/health"""
    from app.models.integrations import JobProvider
    
    provider = JobProvider(name="LinkedIn", source_type="linkedin", enabled=True)
    db_session.add(provider)
    db_session.commit()
    
    res = client.get("/api/v1/integrations/health", headers=auth_headers)
    assert res.status_code == 200
    data = res.json()
    assert "providers" in data
    assert len(data["providers"]) == 1
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest backend/tests/test_integrations/test_integration_endpoints.py -v`
Expected: FAIL - endpoints not found

- [ ] **Step 3: Implement `backend/app/api/v1/endpoints/integrations.py`**

Create router with endpoints:
- `GET /job-sources` - list configured providers
- `POST /job-sources` - create provider config
- `PUT /job-sources/{id}` - update provider config
- `DELETE /job-sources/{id}` - delete provider config
- `POST /job-sources/{id}/credentials` - add/update credential
- `GET /job-sources/{id}/credentials` - list credentials (no values)
- `DELETE /job-sources/{id}/credentials/{cred_id}` - delete credential
- `POST /job-sources/{id}/sync` - manual sync trigger
- `GET /health` - provider health status

- [ ] **Step 4: Update `backend/app/api/v1/api.py`**

Add `api_router.include_router(integrations.router, prefix="/integrations", tags=["integrations"])`

- [ ] **Step 5: Run test to verify it passes**

Run: `pytest backend/tests/test_integrations/test_integration_endpoints.py -v`
Expected: PASS

---

## Task 7: Background Scheduler Integration

**Files:**
- Modify: `backend/app/main.py` (add scheduler startup/shutdown)
- Create: `backend/app/services/integrations/scheduler.py`

**Interfaces:**
- Consumes: SyncService from Task 4, APScheduler
- Produces: Background job scheduler for periodic sync

### Steps

- [ ] **Step 1: Write the failing test**

```python
# backend/tests/test_integrations/test_scheduler.py
def test_scheduler_startup(db_session):
    """Test scheduler can be created and configured."""
    from app.services.integrations.scheduler import IntegrationScheduler
    
    scheduler = IntegrationScheduler(db_session)
    assert scheduler is not None

def test_scheduler_adds_job(db_session):
    """Test scheduler adds periodic sync job."""
    from app.services.integrations.scheduler import IntegrationScheduler
    from app.models.integrations import JobProvider
    from apscheduler.job import Job
    
    provider = JobProvider(name="LinkedIn", source_type="linkedin", enabled=True, config={"sync_frequency_hours": 6})
    db_session.add(provider)
    db_session.commit()
    
    scheduler = IntegrationScheduler(db_session)
    scheduler.add_provider_sync_job(provider)
    
    jobs = scheduler.scheduler.get_jobs()
    assert len(jobs) == 1
    assert isinstance(jobs[0], Job)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest backend/tests/test_integrations/test_scheduler.py -v`
Expected: FAIL - module not found

- [ ] **Step 3: Implement `backend/app/services/integrations/scheduler.py`**

Create `IntegrationScheduler` class that:
- Uses APScheduler BackgroundScheduler
- Adds periodic jobs for each enabled provider based on `config.sync_frequency_hours`
- Handles job removal when provider disabled
- Graceful startup/shutdown

- [ ] **Step 4: Update `backend/app/main.py`**

Add scheduler initialization in lifespan startup, shutdown in lifespan shutdown.

- [ ] **Step 5: Run test to verify it passes**

Run: `pytest backend/tests/test_integrations/test_scheduler.py -v`
Expected: PASS

---

## Task 8: Documentation

**Files:**
- Create: `docs/PHASE_19_INTEGRATIONS.md`

**Interfaces:**
- Consumes: All previous tasks
- Produces: User-facing documentation

### Steps

- [ ] **Step 1: Write documentation**

Create comprehensive documentation covering:
- Architecture overview
- Database models
- API endpoints with examples
- Provider configuration guide
- Credential management
- Background sync configuration
- Rate limiting behavior
- Extending with new providers

- [ ] **Step 2: Verify documentation renders**

Check markdown formatting and completeness.

---

## Task 9: Integration Tests & Verification

**Files:**
- Modify: `backend/tests/test_integrations/` (add integration test file)

### Steps

- [ ] **Step 1: Write end-to-end integration test**

```python
# backend/tests/test_integrations/test_e2e.py
def test_full_integration_flow(client, auth_headers, db_session):
    """Test complete flow: configure provider -> add credentials -> sync -> verify jobs."""
    # 1. Create provider
    res = client.post("/api/v1/integrations/job-sources", json={
        "name": "LinkedIn", "source_type": "linkedin", "enabled": True,
        "rate_limit_per_minute": 10, "rate_limit_per_hour": 100
    }, headers=auth_headers)
    assert res.status_code == 201
    provider_id = res.json()["id"]
    
    # 2. Add credentials
    res = client.post(f"/api/v1/integrations/job-sources/{provider_id}/credentials", json={
        "credential_type": "api_key", "key_name": "api_key", "value": "test_key"
    }, headers=auth_headers)
    assert res.status_code == 201
    
    # 3. Manual sync
    res = client.post(f"/api/v1/integrations/job-sources/{provider_id}/sync", json={
        "keywords": ["python"], "location": "San Francisco"
    }, headers=auth_headers)
    assert res.status_code == 200
    
    # 4. Verify jobs were created (normalized)
    res = client.get("/api/v1/job-discovery/jobs", headers=auth_headers)
    assert res.status_code == 200
    # Jobs should be present from mock provider
    
    # 5. Check sync history
    res = client.get(f"/api/v1/integrations/job-sources/{provider_id}/sync-history", headers=auth_headers)
    assert res.status_code == 200
```

- [ ] **Step 2: Run all integration tests**

Run: `pytest backend/tests/test_integrations/ -v`
Expected: All PASS

- [ ] **Step 3: Run full test suite**

Run: `pytest backend/tests/ -v --tb=short`
Expected: All existing tests still PASS

---

## Execution Order Summary

| Task | Dependencies | Estimated Time |
|------|--------------|----------------|
| 1. Database Models & Migration | None | 30 min |
| 2. Pydantic Schemas | Task 1 | 20 min |
| 3. Encryption & Credential Service | Task 1 | 45 min |
| 4. Provider Interface & Adapters | Task 1 | 60 min |
| 5. Background Sync Service | Tasks 1,3,4 | 45 min |
| 6. API Endpoints | Tasks 1,2,3,5 | 45 min |
| 7. Background Scheduler | Task 5 | 30 min |
| 8. Documentation | All | 20 min |
| 9. Integration Tests | All | 30 min |

**Total Estimated:** ~5.5 hours

---

## Notes for Implementer

1. **Reuse existing patterns**: The codebase has established patterns in `job_discovery/` for scrapers, normalizers, and aggregators. Follow those patterns exactly.

2. **Encryption key**: The `ENCRYPTION_KEY` environment variable must be set (32-byte base64-encoded key for Fernet). Generate with: `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`

3. **Provider adapters**: For now, implement the interface with mock data. Real API integration requires actual API keys and is out of scope for this phase.

4. **Rate limiting**: Reuse the rate limiting logic from `BaseScraper` in `job_discovery/scrapers/base.py`.

5. **Deduplication**: Use the existing `JobNormalizer.find_duplicate()` and `merge_jobs()` methods.

6. **Background tasks**: APScheduler is already in requirements (check `backend/requirements.txt`).

7. **Tests**: Use the existing test fixtures (`db_session`, `client`, `auth_headers`) from `tests/conftest.py`.

8. **Commits**: Commit after each task with descriptive messages following the project convention.