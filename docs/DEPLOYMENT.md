# AI Career Agent — Deployment Guide

This guide covers deploying the AI Career Agent locally with Docker Compose, manually without Docker, and notes for cloud deployments.

---

## Quick Start (Docker Compose — Recommended)

### Prerequisites

- Docker 24+ and Docker Compose 2.20+
- 2 GB free disk space (images + SQLite volume)
- Ports 5173 (frontend) and 8016 (backend) available

### 1. Clone & Configure

```bash
git clone <your-repo-url>
cd ai-career-agent

# Optional: create a .env file to override defaults
cp .env.example .env
# Edit .env if you need custom SECRET_KEY, CORS_ORIGINS, or AI provider keys
```

### 2. Build & Start

```bash
docker compose up --build -d
```

### 3. Verify

```bash
# Backend health (direct)
curl http://localhost:8016/api/v1/health
# → {"status":"healthy"}

# Frontend (SPA)
curl http://localhost:5173/ | grep -o '<title>[^<]*</title>'
# → <title>AI Career Agent</title>

# Backend via nginx proxy
curl http://localhost:5173/api/v1/health
# → {"status":"healthy"}

# SPA deep link (e.g. /analytics) returns 200
curl -s -o /dev/null -w "%{http_code}" http://localhost:5173/analytics
# → 200
```

### 4. Open in Browser

Navigate to **http://localhost:5173** — the app loads with the nginx-served SPA, and all `/api/*` calls proxy to the backend.

---

## Architecture Overview (Compose Stack)

```
┌─────────────────────────────────────────────────────────────┐
│                      docker network                          │
│  ┌─────────────────┐         ┌─────────────────────────┐    │
│  │   frontend      │         │       backend           │    │
│  │  (nginx:1.27)   │────api──│    (python:3.12-slim)   │    │
│  │  port 5173:80   │         │    port 8016:8000       │    │
│  └─────────────────┘         └───────────┬─────────────┘    │
│                                           │                  │
│                              ┌────────────┴────────────┐    │
│                              │   named volume           │    │
│                              │   career_data:/data      │    │
│                              │   - sql_app.db (SQLite)  │    │
│                              │   - uploads/             │    │
│                              └──────────────────────────┘    │
└─────────────────────────────────────────────────────────────┘
```

- **Frontend**: nginx serves the React SPA (`dist/`) and proxies `/api/*` → `http://backend:8000` using Docker's internal DNS (resolver `127.0.0.11`).
- **Backend**: FastAPI (uvicorn) on port 8000 inside the container, exposed as 8016 on host. SQLite at `/data/sql_app.db`, uploads at `/data/uploads`.
- **Persistence**: Named volume `career_data` survives `docker compose down/up`.

---

## Environment Variables (`.env` at repo root)

| Variable | Default | Required | Description |
|----------|---------|----------|-------------|
| `SECRET_KEY` | `dev-secret-key-change-in-production` | **Yes (prod)** | JWT signing key. Generate with `openssl rand -hex 32`. |
| `DATABASE_URL` | `sqlite:////data/sql_app.db` | No | SQLAlchemy URL. Use `postgresql+psycopg2://...` for Postgres. |
| `UPLOAD_DIR` | `/data/uploads` | No | Resume/file storage path inside container. |
| `CORS_ORIGINS` | *(dev defaults)* | No | Comma-separated browser origins. Empty = dev defaults (localhost:3000, :5173). |
| `OPENAI_API_KEY` | *(unset)* | No | OpenAI credentials. Unset → provider shows `NOT_CONFIGURED`. |
| `OPENAI_MODEL` | *(unset)* | No | Model override for OpenAI. |
| `ANTHROPIC_API_KEY` | *(unset)* | No | Anthropic credentials. |
| `ANTHROPIC_MODEL` | *(unset)* | No | Model override for Anthropic. |
| `OLLAMA_BASE_URL` | `http://127.0.0.1:11434` | No | Ollama endpoint (use `host.docker.internal` on Mac/Windows). |
| `OLLAMA_MODEL` | *(unset)* | No | Ollama model name. |

> **Security**: Never commit `.env`. The `.gitignore` already excludes it. Never put Oracle Cloud or gateway URLs/credentials in this file.

---

## Manual Deployment (Without Docker)

### Backend

```bash
cd backend
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# Set env vars (or create .env in backend/)
export DATABASE_URL=sqlite:///./sql_app.db
export UPLOAD_DIR=./uploads
export SECRET_KEY=your-secret-key

# Run migrations (if using alembic)
alembic upgrade head

# Start
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

### Frontend

```bash
cd frontend
npm ci --legacy-peer-deps
npm run build  # outputs to dist/

# Serve with any static server (nginx, serve, etc.)
npx serve -s dist -l 5173
# Or configure nginx to serve dist/ and proxy /api/ to backend:8000
```

---

## Production Checklist

- [ ] **SECRET_KEY**: Strong random value (`openssl rand -hex 32`)
- [ ] **CORS_ORIGINS**: Set to your production domain(s) only
- [ ] **DATABASE_URL**: Use PostgreSQL for multi-instance / high availability
- [ ] **HTTPS**: Terminate TLS at a reverse proxy (Traefik, nginx, Cloudflare) in front of compose
- [ ] **AI Providers**: Configure at least one (OpenAI / Anthropic / Ollama)
- [ ] **Backups**: Schedule volume snapshots for `career_data`
- [ ] **Monitoring**: Add Prometheus metrics endpoint (Phase 20) or health check polling
- [ ] **Log aggregation**: Forward container logs to your logging stack

---

## Common Operations

### View Logs

```bash
docker compose logs -f backend
docker compose logs -f frontend
```

### Restart Services

```bash
docker compose restart backend
docker compose restart
```

### Stop & Remove (keeps volume)

```bash
docker compose down
```

### Stop & Remove Everything (including volume — **data loss**)

```bash
docker compose down -v
```

### Rebuild After Code Changes

```bash
docker compose up --build -d
```

### Run Tests in Containers

```bash
# Backend tests
docker compose exec backend python -m pytest -v

# Frontend unit tests
docker compose exec frontend npx vitest run

# Frontend E2E (requires frontend port exposed)
docker compose exec frontend npx playwright test
```

---

## Cloud Deployment Notes

### AWS ECS / Fargate
- Use the same Dockerfiles.
- Replace named volume with **EFS** (for SQLite) or **RDS PostgreSQL**.
- Put `SECRET_KEY` in **Secrets Manager**, inject via task definition.
- Use **ALB** for HTTPS termination; target group → backend:8000, frontend:80.

### Google Cloud Run
- Build images with Cloud Build (`gcloud builds submit`).
- Deploy backend + frontend as separate services.
- Use **Cloud SQL** (PostgreSQL) for database.
- Set env vars in service configuration.

### Azure Container Apps
- Similar to Cloud Run; use **Azure Database for PostgreSQL**.
- Managed identity for secrets.

### Kubernetes
- See `k8s/` (if added in Phase 16+). Typical: Deployment + Service + PVC for `career_data`.

---

## Troubleshooting

| Symptom | Cause | Fix |
|---------|-------|-----|
| `port 8016 already in use` | Dev server still running | `lsof -i :8016` → kill process |
| `port 5173 already in use` | Dev server still running | `lsof -i :5173` → kill process |
| Backend health 502 from frontend | nginx resolver missing | Ensure `resolver 127.0.0.11` in nginx.conf |
| SQLite "database is locked" | Multiple backend replicas on same volume | Use single replica or migrate to PostgreSQL |
| AI providers show `NOT_CONFIGURED` | Env vars not set | Add `OPENAI_API_KEY` etc. to `.env` |
| CORS errors in browser | `CORS_ORIGINS` doesn't match origin | Set `CORS_ORIGINS=https://your-domain.com` |

---

## Version Compatibility

| Component | Version |
|-----------|---------|
| Docker | 24+ |
| Docker Compose | 2.20+ |
| Python | 3.12 |
| Node | 20 |
| nginx | 1.27 |
| SQLite | 3.45+ (bundled) |

---

## Next Steps

- **Phase 15**: Full documentation polish (README, API.md, DEVELOPMENT.md, CONTRIBUTING.md)
- **Phase 16**: CI/CD pipeline (GitHub Actions)
- **Phase 17**: Performance optimization
- **Phase 20**: Monitoring & observability

---

*Generated as part of Phase 14: Deployment & Packaging. Last updated: 2026-11-27*