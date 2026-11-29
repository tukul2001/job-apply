# Phase 19: Job Discovery Integrations

## Overview

Phase 19 implements the Job Discovery Integrations layer for the AI Career Agent. This provides a unified interface for connecting to external job APIs (LinkedIn, Indeed, Glassdoor, HackerRank) with secure credential storage, background synchronization, and deduplication.

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    Integration Layer                          │
├─────────────────────────────────────────────────────────────┤
│  API Endpoints (/api/v1/integrations)                        │
├─────────────────────────────────────────────────────────────┤
│  SyncService          │  CredentialService  │  Scheduler    │
├─────────────────────────────────────────────────────────────┤
│              ProviderFactory                                 │
├─────────────────────────────────────────────────────────────┤
│  BaseProvider (abstract)                                     │
├──────────┬──────────┬────────────┬────────────┬────────────┤
│ LinkedIn │  Indeed  │ Glassdoor  │ HackerRank │  Custom    │
└──────────┴──────────┴────────────┴────────────┴────────────┘
```

## Components

### 1. Database Models (`app/models/integrations.py`)

- **JobProvider**: Configuration for each job source (LinkedIn, Indeed, etc.)
- **IntegrationCredential**: Encrypted API keys per user per provider
- **JobSyncLog**: Audit trail of all sync operations

### 2. Schemas (`app/schemas/integrations.py`)

Pydantic models for request/response validation:
- Provider CRUD schemas
- Credential CRUD schemas (never returns decrypted values)
- Sync request/response schemas
- Statistics schemas

### 3. Encryption (`app/core/security.py`)

- **encrypt_value()**: Fernet encryption for sensitive data
- **decrypt_value()**: Decryption for internal use only
- Uses `FERNET_KEY` from environment (32-byte base64-encoded key)

### 4. Credential Service (`app/services/integrations/credential_service.py`)

- Creates/updates/deletes encrypted credentials
- `create_credential()`: Encrypts and stores API key
- `get_decrypted_value()`: Retrieves decrypted value (internal only)
- `get_provider_credential()`: Gets credential for a specific provider

### 5. Provider Interface (`app/services/integrations/base.py`)

- **BaseProvider**: Abstract base class with:
  - Rate limiting (per-minute and per-hour)
  - Exponential backoff retry logic
  - HTTP client with timeout/retry configuration
  - Abstract methods: `search_jobs()`, `get_job_details()`

- **ProviderConfig**: Configuration dataclass
- **NormalizedJobData**: Standardized job data structure

### 6. Provider Adapters (`app/services/integrations/*.py`)

All adapters inherit from BaseProvider:
- **LinkedInProvider**: LinkedIn Jobs API
- **IndeedProvider**: Indeed Job Search API
- **GlassdoorProvider**: Glassdoor API
- **HackerRankProvider**: HackerRank Jobs API

> **Note**: These are stub implementations. Actual API integration requires valid API keys from each provider.

### 7. Provider Factory (`app/services/integrations/provider_factory.py`)

- Registry pattern for provider classes
- `register()`: Add new provider types
- `create()`: Instantiate provider with config
- Default providers pre-registered

### 8. Sync Service (`app/services/integrations/sync_service.py`)

- `sync_provider()`: Sync single provider with search params
- `sync_all_providers()`: Sync all enabled providers for a user
- Exponential backoff for rate limits (429) and transient errors
- Job deduplication using existing JobNormalizer
- Creates JobSyncLog entries for audit trail

### 9. Scheduler (`app/services/integrations/scheduler.py`)

- APScheduler-based background job scheduler
- Periodic sync every 30 minutes (configurable per provider)
- Daily cleanup of sync logs older than 30 days
- Per-provider scheduling with configurable frequency

### 10. API Endpoints (`app/api/v1/endpoints/integrations.py`)

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/providers` | List all providers |
| GET | `/providers/{id}` | Get provider details |
| POST | `/providers` | Create new provider |
| PATCH | `/providers/{id}` | Update provider |
| DELETE | `/providers/{id}` | Delete provider |
| GET | `/providers/available/types` | List available provider types |
| GET | `/credentials` | List user credentials |
| GET | `/credentials/{id}` | Get credential (encrypted) |
| POST | `/credentials` | Create credential |
| PATCH | `/credentials/{id}` | Update credential |
| DELETE | `/credentials/{id}` | Delete credential |
| POST | `/sync` | Sync single provider |
| POST | `/sync/all` | Sync all providers |
| GET | `/sync/history/{provider_id}` | Get sync history |
| GET | `/sync/stats/{provider_id}` | Get sync statistics |
| GET | `/scheduler/status` | Get scheduler status |
| POST | `/scheduler/start` | Start scheduler |
| POST | `/scheduler/stop` | Stop scheduler |
| GET | `/scheduler/next-sync/{provider_id}` | Get next sync time |

## Configuration

### Environment Variables

```bash
# Required: Fernet encryption key (generate with: python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())")
FERNET_KEY=your-32-byte-base64-encoded-key

# Optional: CORS origins
CORS_ORIGINS=http://localhost:3000,http://localhost:8080
```

### Provider Configuration

Each provider can be configured with:

```json
{
  "name": "LinkedIn Jobs",
  "source_type": "linkedin",
  "base_url": "https://api.linkedin.com/v2",
  "rate_limit_per_minute": 30,
  "rate_limit_per_hour": 1000,
  "enabled": true,
  "config": {
    "sync_frequency_hours": 6,
    "default_keywords": ["software engineer", "python"],
    "default_location": "San Francisco, CA"
  }
}
```

## Usage

### 1. Create a Provider

```bash
curl -X POST "http://localhost:8000/api/v1/integrations/providers" \
  -H "Authorization: Bearer <token>" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "LinkedIn Jobs",
    "source_type": "linkedin",
    "base_url": "https://api.linkedin.com/v2",
    "rate_limit_per_minute": 30,
    "rate_limit_per_hour": 1000,
    "enabled": true
  }'
```

### 2. Add Credentials

```bash
curl -X POST "http://localhost:8000/api/v1/integrations/credentials" \
  -H "Authorization: Bearer <token>" \
  -H "Content-Type: application/json" \
  -d '{
    "provider_id": 1,
    "credential_name": "linkedin_api_key",
    "encrypted_value": "your-api-key-here"
  }'
```

### 3. Sync Jobs

```bash
curl -X POST "http://localhost:8000/api/v1/integrations/sync" \
  -H "Authorization: Bearer <token>" \
  -H "Content-Type: application/json" \
  -d '{
    "provider_id": 1,
    "search_params": {
      "keywords": ["python", "backend"],
      "location": "San Francisco, CA",
      "job_type": "full_time",
      "remote_only": true,
      "limit": 50
    }
  }'
```

### 4. Check Sync Status

```bash
curl -X GET "http://localhost:8000/api/v1/integrations/sync/history/1" \
  -H "Authorization: Bearer <token>"
```

## Security

- All credentials encrypted at rest using Fernet (AES-128)
- Decrypted values never returned via API
- Credentials scoped to user + provider
- Scheduler runs with service account, accesses user credentials via credential service

## Rate Limiting & Retry

- Per-provider rate limits (configurable per-minute and per-hour)
- Exponential backoff: 1s, 2s, 4s, 8s... with jitter
- Special handling for 429 (rate limit) and 401/403 (auth) errors
- Max 3 retries by default

## Deduplication

- Uses existing JobNormalizer from job_discovery service
- Deduplication key: title + company + location (normalized)
- Merges new data into existing normalized jobs
- Tracks: created, updated, skipped, deduplicated counts

## Testing

Run integration tests:

```bash
cd backend
pytest tests/test_integrations.py -v
pytest tests/test_integration_schemas.py -v
```

## Future Enhancements

- [ ] Webhook support for real-time job updates
- [ ] OAuth 2.0 flow for LinkedIn/Indeed
- [ ] Provider health monitoring dashboard
- [ ] Custom field mapping per provider
- [ ] Batch sync with progress tracking
- [ ] Integration with job alerts/monitors