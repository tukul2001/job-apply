# API Reference (v1)

> Auto-generated from FastAPI OpenAPI spec. See `/api/v1/docs` (Swagger UI) or `/api/v1/redoc` (ReDoc) on a running server for interactive exploration.

Base URL: `/api/v1`

## Authentication

All protected endpoints require `Authorization: Bearer <access_token>` header.

- `POST /auth/token` — Login (OAuth2 password flow, returns `access_token`, `token_type`)
- `POST /auth/register` — Register new user
- `GET /auth/me` — Current user profile

## Endpoints by Tag

### Auth
- `POST /auth/token` — Login
- `POST /auth/register` — Register
- `GET /auth/me` — Get current user

### Profiles
- `GET /profiles` — Get profile
- `PUT /profiles` — Update profile

### Resumes
- `GET /resumes` — List resumes
- `POST /resumes` — Upload resume (multipart)
- `GET /resumes/{id}` — Get resume
- `DELETE /resumes/{id}` — Delete resume
- `POST /resumes/{resume_id}/tailor/{job_id}` — Tailor resume (deterministic/LLM)
- `POST /resumes/{resume_id}/cover-letter/{job_id}` — Generate cover letter
- `GET /resumes/cover-letters` — List cover letters
- `GET /resumes/cover-letters/{letter_id}` — Get cover letter
- `DELETE /resumes/cover-letters/{letter_id}` — Delete cover letter
- `POST /resumes/{resume_id}/parse` — Parse resume
- `GET /resumes/{resume_id}/versions` — List versions
- `POST /resumes/{resume_id}/versions` — Create version
- `GET /resumes/{resume_id}/export` — Export

### Jobs
- `GET /jobs` — List jobs (query: search, source, limit, offset)
- `GET /jobs/{id}` — Get job
- `POST /jobs/ingest-file` — Ingest jobs from file (multipart)
- `GET /jobs/{id}/jd-analysis` — JD analysis
- `POST /jobs/{id}/match` — Match job to resume
- `GET /jobs/{id}/match-history` — Match history
- `POST /jobs` — Create job
- `DELETE /jobs/{id}` — Delete job
- `POST /jobs/ingest` — Ingest feed
- `GET /jobs/sources` — List sources

### Applications
- `GET /applications` — List applications (query: status, limit, offset)
- `GET /applications/board` — Kanban board (columns dict)
- `GET /applications/statuses` — Valid statuses
- `GET /applications/{id}` — Get application
- `POST /applications/{job_id}` — Create application
- `PATCH /applications/{id}` — Update application
- `DELETE /applications/{id}` — Delete application

### Interview
- `POST /interview/sessions` — Create session
- `GET /interview/sessions` — List sessions
- `GET /interview/sessions/{id}` — Get session
- `POST /interview/sessions/{id}/answer/{question_id}` — Answer question
- `POST /interview/sessions/{id}/complete` — Complete session
- `DELETE /interview/sessions/{id}` — Delete session

### Assistant
- `POST /assistant/ask` — Ask assistant
- `GET /assistant/history` — Get history
- `DELETE /assistant/history` — Clear history
- `GET /assistant/status` — Provider status

### Analytics
- `GET /analytics/overview` — Pipeline, scores, rates, artifacts
- `GET /analytics/skills` — Skill coverage, gaps, demand
- `GET /analytics/timeline` — Activity timeline

### AI Settings
- `GET /ai/providers` — Provider status (configured/not)
- `PUT /ai/providers/{provider}` — Update provider config
- `GET /ai/routing` — Get routing rules
- `PUT /ai/routing` — Update routing rules

### Browser Automation
- `POST /browser/sessions` — Create session
- `GET /browser/sessions` — List sessions
- `GET /browser/sessions/{id}` — Get session
- `POST /browser/sessions/{id}/approve` — Approve session
- `POST /browser/sessions/{id}/run` — Run session
- `POST /browser/sessions/{id}/confirm` — Confirm session
- `POST /browser/sessions/{id}/cancel` — Cancel session
- `GET /browser/sessions/{id}/screenshot` — Get screenshot

### Health
- `GET /health` — Health check (returns `{"status":"healthy"}`)

## Request/Response Examples

### Login
```bash
curl -X POST http://localhost:8016/api/v1/auth/token \
  -H "Content-Type: application/x-www-form-urlencoded" \
  -d "username=your@email.com&password=yourpassword"
```
Response:
```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "token_type": "bearer"
}
```

### List Jobs (authenticated)
```bash
curl -X GET "http://localhost:8016/api/v1/jobs?limit=10&offset=0" \
  -H "Authorization: Bearer <access_token>"
```
Response:
```json
[
  {
    "id": "uuid",
    "title": "Software Engineer",
    "company": "Acme Corp",
    "location": "Remote",
    "description": "...",
    "source": "manual",
    "created_at": "2026-01-15T10:30:00Z",
    "updated_at": "2026-01-15T10:30:00Z"
  }
]
```

### Create Application (authenticated)
```bash
curl -X POST http://localhost:8016/api/v1/applications/<job_id> \
  -H "Authorization: Bearer <access_token>" \
  -H "Content-Type: application/json" \
  -d '{"resume_id": "<resume_uuid>", "status": "INTERESTED"}'
```
Response:
```json
{
  "id": "uuid",
  "job_id": "uuid",
  "resume_id": "uuid",
  "status": "INTERESTED",
  "applied_at": "2026-01-15T10:30:00Z",
  "updated_at": "2026-01-15T10:30:00Z"
}
```

### Health Check
```bash
curl http://localhost:8016/api/v1/health
# → {"status":"healthy"}
```