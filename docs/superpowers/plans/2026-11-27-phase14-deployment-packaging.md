# Phase 14: Deployment & Packaging Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Ship the app as a reproducible, local-first deployment: two Docker images (FastAPI backend, nginx-served frontend), one `docker-compose.yml` that brings up the whole stack, configurable CORS, and a deployment guide.

**Architecture:** Backend image = python:3.12-slim running uvicorn on port 8000, with `/data` volume for SQLite + uploads. Frontend image = node build stage → nginx:1.27-alpine serving the SPA on port 80 and reverse-proxying `/api/` to the backend service (the frontend already uses `API_BASE = import.meta.env.VITE_API_BASE || '/api/v1'`, so same-origin requests work with zero build args). Compose maps backend to host 8016 (matching the existing dev proxy target) and frontend to host 5173 (matching the existing dev port), so existing Playwright E2E tests keep working against the stack.

**Tech Stack:** Docker, docker compose v2, python:3.12-slim, node:20-alpine, nginx:1.27-alpine, uvicorn, FastAPI.

**Spec:** `docs/architecture/IMPLEMENTATION_ROADMAP.md` — Phase 14 section; `docs/architecture/SECURITY.md` — production hardening notes (configurable CORS, env-only secrets).

## Global Constraints

- Zero hardcoded secrets: every credential/URL comes from environment (compose `.env`, image env vars).
- Backend default `DATABASE_URL` in production must point inside the volume: `sqlite:////data/sql_app.db` (4 slashes).
- Backend runs as a non-root user in the image.
- No Oracle Cloud / gateway URLs in any packaging file.
- Frontend dev proxy target is `http://localhost:8016`; compose must expose backend on host `8016` and frontend on `5173`.
- All new `.env` files are gitignored; only `.env.example` files are committed.

## Review Focus

- **Stack starts with no `.env` at all** — `docker compose up` must work out of the box (all vars have defaults); only `SECRET_KEY` should warn, not fail. Test: Task 4, build-free compose start.
- **Restart persistence** — SQLite DB and uploads survive container recreation via named volumes. Test: Task 4, register a user, `docker compose restart`, confirm login still works.
- **Frontend talks to backend through its own port** — API calls from `:5173` reach the API via nginx `/api/` proxy, not host port 8016. Test: Task 4, curl through the frontend port.
- **SPA deep links** — `/applications` (and any client route) served by nginx returns `index.html`, not 404. Test: Task 3, curl a client route.
- **Unconfigured AI providers** — stack boots and health endpoint is green with zero provider keys set. Test: Task 4, health check.

---

### Task 1: Backend Docker image

**Files:**
- Create: `backend/Dockerfile`
- Create: `backend/.dockerignore`

**Interfaces:**
- Produces: image `ai-career-backend`; container listens on `8000`; writable path `/data` (SQLite `sql_app.db` + `uploads/`); env vars `DATABASE_URL`, `UPLOAD_DIR`, `SECRET_KEY`, provider keys honored (all already in `app/core/config.py` Settings).

- [ ] **Step 1: Write `backend/.dockerignore`**

Exclusions: `venv/`, `__pycache__/`, `*.pyc`, `.pytest_cache/`, `sql_app.db`, `uploads/`, `test_*.py`, `tests/`, `.env`.

- [ ] **Step 2: Write `backend/Dockerfile`**

Multi-stage is unnecessary; single slim stage:
- `FROM python:3.12-slim`
- `WORKDIR /app`
- copy `requirements.txt`, `RUN pip install --no-cache-dir -r requirements.txt`
- create non-root user (`useradd -m appuser`), `mkdir -p /data`, `chown appuser /data`, `USER appuser`
- copy `app/`, `alembic/`, `alembic.ini`
- `ENV DATABASE_URL=sqlite:////data/sql_app.db UPLOAD_DIR=/data/uploads`
- `EXPOSE 8000`
- `HEALTHCHECK --interval=30s --timeout=5s --retries=5 CMD python -c "import urllib.request;urllib.request.urlopen('http://localhost:8000/api/v1/health')"` (slim image has no curl; python is available)
- `CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]`

- [ ] **Step 3: Build and smoke-test**

Run: `docker build -t ai-career-backend ./backend`
Then: `docker run --rm -p 8017:8000 ai-career-backend` (background) and `curl -sf http://localhost:8017/api/v1/health` → expects `{"status":"ok"}`-shaped JSON (health endpoint at `backend/app/api/v1/api.py:35`); also `curl -sf http://localhost:8017/` → root message. Then `docker rm -f $(docker ps -q)`.
Expected: both curl calls succeed; the container's health status shows `healthy` if left running ~15s (`docker ps`).

- [ ] **Step 4: Commit**

```bash
git add backend/Dockerfile backend/.dockerignore
git commit -m "feat: add backend Docker image (slim, non-root, /data volume)"
Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 2: Configurable CORS origins

**Files:**
- Modify: `backend/app/core/config.py` (Settings class, lines 7–38)
- Modify: `backend/app/main.py:31-40` (CORSMiddleware block)
- Create: `backend/tests/test_cors_config.py`

**Interfaces:**
- Consumes: existing `Settings` (pydantic-settings, `case_sensitive=True`), `_env()` helper at `config.py:42`.
- Produces: `Settings.CORS_ORIGINS: str = ""` — comma-separated; empty → default dev origins (`localhost:3000`, `127.0.0.1:3000`, `localhost:5173`, `127.0.0.1:5173`). Export a `cors_origins() -> list[str]` function from `app.core.config` that main.py calls.

- [ ] **Step 1: Write the failing test `backend/tests/test_cors_config.py`**

```python
def test_default_origins_when_unset(monkeypatch):
    monkeypatch.delenv("CORS_ORIGINS", raising=False)
    import importlib, app.core.config as cfg
    importlib.reload(cfg)
    assert cfg.cors_origins() == ["http://localhost:3000", "http://127.0.0.1:3000",
                                  "http://localhost:5173", "http://127.0.0.1:5173"]

def test_custom_origins_parsed(monkeypatch):
    monkeypatch.setenv("CORS_ORIGINS", "https://app.example.com, https://admin.example.com")
    import importlib, app.core.config as cfg
    importlib.reload(cfg)
    assert cfg.cors_origins() == ["https://app.example.com", "https://admin.example.com"]
```

- [ ] **Step 2: Run to verify it fails**

Run: `cd backend && venv/bin/python -m pytest tests/test_cors_config.py -v`
Expected: FAIL — `cannot import name 'cors_origins'`.

- [ ] **Step 3: Implement**

`config.py`: add `CORS_ORIGINS: str = ""` to `Settings`; add module-level:
```python
_DEFAULT_ORIGINS = ["http://localhost:3000", "http://127.0.0.1:3000",
                    "http://localhost:5173", "http://127.0.0.1:5173"]

def cors_origins() -> list[str]:
    raw = _env("CORS_ORIGINS", settings.CORS_ORIGINS)
    return [o.strip() for o in raw.split(",") if o.strip()] or _DEFAULT_ORIGINS
```
`main.py`: replace the hardcoded `allow_origins=[...]` list with `allow_origins=cors_origins()` (import from `app.core.config`).

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd backend && venv/bin/python -m pytest tests/test_cors_config.py -v` then `venv/bin/python -m pytest tests/ test_oracle_disconnection.py -v` (regression)
Expected: all pass.

- [ ] **Step 5: Commit**

```bash
git add backend/app/core/config.py backend/app/main.py backend/tests/test_cors_config.py
git commit -m "feat: make CORS origins configurable via CORS_ORIGINS env var"
Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 3: Frontend Docker image (nginx + SPA proxy)

**Files:**
- Create: `frontend/Dockerfile`
- Create: `frontend/nginx.conf`
- Create: `frontend/.dockerignore`

**Interfaces:**
- Produces: image `ai-career-frontend` listening on `80`; serves SPA; proxies `GET/POST/PUT/DELETE /api/` → `http://backend:8000` (service name resolved at request time via nginx variable, so the image also works against a differently-named host).

- [ ] **Step 1: Write `frontend/.dockerignore`**

`node_modules/`, `dist/`, `test-results/`, `playwright-report/`, `.env` (keep `package.json`/`package-lock.json`).

- [ ] **Step 2: Write `frontend/nginx.conf`**

```nginx
server {
    listen 80;
    root /usr/share/nginx/html;
    index index.html;

    location /api/ {
        set $backend http://backend:8000;
        proxy_pass $backend;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    }

    location / {
        try_files $uri /index.html;
    }

    gzip on;
    gzip_types text/css application/javascript application/json image/svg+xml;
}
```
Note: `proxy_pass` with a variable passes the full original URI (including `/api/`) and defers DNS resolution to request time — the image must not hard-fail at build/boot if `backend` is unresolvable.

- [ ] **Step 3: Write `frontend/Dockerfile`**

```dockerfile
FROM node:20-alpine AS build
WORKDIR /app
COPY package*.json ./
RUN npm ci
COPY . .
RUN npm run build

FROM nginx:1.27-alpine
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 80
```
(Delete the stock `/etc/nginx/conf.d/default.conf` behavior by overwriting it — single-file `COPY` of `nginx.conf` over `default.conf` is sufficient; also `RUN rm -f /etc/nginx/conf.d/default.conf` first to avoid duplicate `server` blocks if the base keeps it.)

- [ ] **Step 4: Build and smoke-test**

Run: `docker build -t ai-career-frontend ./frontend`
Then: `docker run --rm -p 8018:80 ai-career-frontend` and:
- `curl -sf http://localhost:8018/` → HTML containing `<title>AI Career Agent</title>`
- `curl -s -o /dev/null -w "%{http_code}" http://localhost:8018/applications` → `200` (SPA fallback works even though no such file exists)
- `curl -s http://localhost:8018/api/v1/health` → connection error or 502 is acceptable here (no `backend` host exists outside compose); must **not** crash the container (`docker ps` shows it running).
Expected: image builds; SPA + deep link serve; container stays up.

- [ ] **Step 5: Commit**

```bash
git add frontend/Dockerfile frontend/nginx.conf frontend/.dockerignore
git commit -m "feat: add frontend Docker image (nginx SPA + /api reverse proxy)"
Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 4: docker-compose stack + root env example

**Files:**
- Create: `docker-compose.yml` (repo root)
- Create: `.env.example` (repo root)

**Interfaces:**
- Consumes: Task 1 image (service `backend`, port 8000, `/data` volume), Task 3 image (service `frontend`, nginx → `http://backend:8000`).
- Produces: host ports — frontend `5173:80`, backend `8016:8000` (matches dev proxy/E2E expectations); named volume `career_data` mounted at backend `/data`.

- [ ] **Step 1: Write `.env.example`** (repo root)

```ini
# AI Career Agent — docker compose environment
# Copy to .env. Everything works without it; these are optional overrides.

# REQUIRED for production (compose warns if unset locally):
# SECRET_KEY=generate-a-48-char-random-string

# Optional:
# DATABASE_URL=sqlite:////data/sql_app.db
# CORS_ORIGINS=https://your-domain.com
# UPLOAD_DIR=/data/uploads
# OPENAI_API_KEY=
# OPENAI_MODEL=
# ANTHROPIC_API_KEY=
# ANTHROPIC_MODEL=
# OLLAMA_BASE_URL=http://127.0.0.1:11434
# OLLAMA_MODEL=
```

- [ ] **Step 2: Write `docker-compose.yml`**

```yaml
services:
  backend:
    build: ./backend
    image: ai-career-backend
    environment:
      DATABASE_URL: ${DATABASE_URL:-sqlite:////data/sql_app.db}
      UPLOAD_DIR: ${UPLOAD_DIR:-/data/uploads}
      SECRET_KEY: ${SECRET_KEY:-dev-secret-key-change-in-production}
      CORS_ORIGINS: ${CORS_ORIGINS:-}
      OPENAI_API_KEY: ${OPENAI_API_KEY:-}
      OPENAI_MODEL: ${OPENAI_MODEL:-}
      ANTHROPIC_API_KEY: ${ANTHROPIC_API_KEY:-}
      ANTHROPIC_MODEL: ${ANTHROPIC_MODEL:-}
      OLLAMA_BASE_URL: ${OLLAMA_BASE_URL:-http://127.0.0.1:11434}
      OLLAMA_MODEL: ${OLLAMA_MODEL:-}
    volumes:
      - career_data:/data
    ports:
      - "8016:8000"
    healthcheck:
      test: ["CMD", "python", "-c", "import urllib.request;urllib.request.urlopen('http://localhost:8000/api/v1/health')"]
      interval: 30s
      timeout: 5s
      retries: 5
  frontend:
    build: ./frontend
    image: ai-career-frontend
    ports:
      - "5173:80"
    depends_on:
      - backend
volumes:
  career_data:
```

- [ ] **Step 3: Add root `.env` to `.gitignore`**

Check `.gitignore` for `.env`; add if missing (never commit it).

- [ ] **Step 4: Bring up the full stack and verify end-to-end**

Run:
```bash
docker compose up --build -d
# wait ~20s for health
curl -sf http://localhost:8016/api/v1/health                      # direct backend
curl -sf http://localhost:5173/ | grep -o '<title>[^<]*</title>' # frontend via nginx
curl -sf http://localhost:5173/api/v1/health                      # API via nginx proxy (Review Focus #3)
curl -s -o /dev/null -w "%{http_code}" http://localhost:5173/analytics  # SPA deep link (Review Focus #4) → 200
```
Persistence check (Review Focus #2): register a user through the API (`POST /api/v1/auth/register`), `docker compose restart frontend backend`, then `POST /api/v1/auth/login` with that user → 200 (data survived restart via the volume).
AI-unconfigured check (Review Focus #5): with no provider keys in `.env`, health stays `ok` and the app responds.
Expected: all curl checks pass; `docker ps` shows both containers `healthy`/running.

- [ ] **Step 5: Run the E2E suite against the compose stack (optional gate)**

If the dev backend/frontend (ports 8016/5173) are running from `scripts/start-dev.sh`, stop them first so compose owns the ports. Then from `frontend/`: `npx playwright test` (config uses `reuseExistingServer`; the compose frontend on 5173 is the server). Expected: 14/14 pass.

- [ ] **Step 6: Commit**

```bash
git add docker-compose.yml .env.example .gitignore
git commit -m "feat: docker-compose stack (backend+frontend, named volume, env overrides)"
Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 5: Deployment documentation

**Files:**
- Create: `docs/DEPLOYMENT.md`
- Modify: `docs/architecture/IMPLEMENTATION_ROADMAP.md` (check off Phase 14 items)

**Interfaces:**
- Documents: quick start, ports/volumes table, env var reference (mirrors `.env.example`), production hardening checklist (real `SECRET_KEY`, `CORS_ORIGINS`, TLS in front of nginx, optional PostgreSQL via `DATABASE_URL`), backup procedure (`career_data` volume), how to run the existing test suites.

- [ ] **Step 1: Write `docs/DEPLOYMENT.md`**

Sections: 1) Quick start (`cp .env.example .env` optional → `docker compose up --build` → `http://localhost:5173`), 2) Architecture diagram (ascii: browser → nginx:5173 → /api → uvicorn:8000 → SQLite/uploads in `career_data` volume), 3) Env var reference table, 4) Production hardening (SECRET_KEY, CORS_ORIGINS, TLS via host reverse proxy, keep provider keys minimal), 5) Backup/restore (`docker volume backup` / `sqlite3 sql_app.db .backup`), 6) Test verification commands (unit, E2E, oracle-disconnection, security).

- [ ] **Step 2: Update the roadmap**

In `docs/architecture/IMPLEMENTATION_ROADMAP.md`: mark Phase 14 items complete (Dockerfile, docker-compose, .env.production example, health checks, volumes — Nginx reverse-proxy item is satisfied by the in-image nginx config + DEPLOYMENT.md §4), move "Current Phase" to 15, update progress to 14/22 (64%).

- [ ] **Step 3: Verify the documented quick start actually works**

From a clean state: `docker compose down -v` (fresh), `docker compose up --build -d`, re-run the Task 4 curl checks. Expected: same pass results as Task 4.

- [ ] **Step 4: Commit**

```bash
git add docs/DEPLOYMENT.md docs/architecture/IMPLEMENTATION_ROADMAP.md
git commit -m "docs: deployment guide + Phase 14 roadmap update"
Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

## Self-Review Notes

- **Spec coverage:** Roadmap Phase 14 items — Dockerfile ✓ (T1, T3), docker-compose ✓ (T4), .env.production example ✓ (T4 `.env.example` + DEPLOYMENT §4), nginx config ✓ (T3), health checks ✓ (T1 image + T4 compose), volume mapping ✓ (T4). All covered.
- **Type consistency:** `cors_origins()` used identically in T2 config and main; `backend:8000` host used identically in T3 nginx.conf and T4 compose service name.
- **Proportion:** Infra phase; verification steps are build/run/curl checks (the TDD equivalent for packaging), no speculative code.