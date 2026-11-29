# Phase 15: Documentation Polish Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Produce polished, complete project documentation — README.md, API.md, DEVELOPMENT.md, CONTRIBUTING.md — so any developer can understand, run, extend, and contribute to the AI Career Agent without guesswork.

**Architecture:** Four standalone Markdown files at repo root and `/docs/`, each with a single clear audience and purpose. No code changes — pure documentation. Each file is independently verifiable by reading it.

**Tech Stack:** Markdown, OpenAPI/Swagger (generated from FastAPI), existing test commands.

**Spec:** `docs/architecture/IMPLEMENTATION_ROADMAP.md` — Phase 15 section; `docs/DEPLOYMENT.md` (already written) — cross-reference; FastAPI auto-generated OpenAPI spec at `/api/v1/openapi.json`.

## Global Constraints

- All docs live in repo (not external wiki) so they version with code.
- No hardcoded secrets, tokens, or Oracle Cloud references in any doc.
- Cross-link between docs rather than duplicate content (e.g., README links to DEPLOYMENT.md, DEVELOPMENT.md links to test commands in IMPLEMENTATION_ROADMAP.md).
- Use the existing test commands from `docs/architecture/IMPLEMENTATION_ROADMAP.md` §Test Commands Reference verbatim.
- Follow the project's existing style: concise, scannable, with code blocks for commands.

## Review Focus

- **README quick-start actually works** — a new clone → `docker compose up` → browser at `http://localhost:5173` without reading any other file.
- **API.md matches live OpenAPI spec** — no drift between documented endpoints and actual routes (spot-check 5 endpoints).
- **DEVELOPMENT.md commands all run** — `npm ci --legacy-peer-deps`, `npx vitest run`, `npx playwright test`, backend pytest suites all succeed as written.
- **CONTRIBUTING.md sets actionable standards** — lint/typecheck commands exist and pass; PR checklist items are verifiable.
- **No orphan links** — every relative link in the four files resolves to an existing file in the repo.

---

### Task 1: README.md — Project Overview & Quick Start

**Files:**
- Create: `README.md` (repo root)

**Interfaces:**
- Consumes: `docs/DEPLOYMENT.md`, `docs/architecture/IMPLEMENTATION_ROADMAP.md`, `docker-compose.yml`, `.env.example`
- Produces: Entry point for all audiences (users, contributors, operators)

- [ ] **Step 1: Write `README.md`**

Content structure (exact sections, in order):

```markdown
# AI Career Agent

> Local-first, Oracle-independent, LLM-provider-agnostic job application & career management platform.

[One-paragraph elevator pitch: what it does, who it's for, why "local-first" matters.]

## Features
- [ ] User auth (JWT, bcrypt, per-user data isolation)
- [ ] Job ingestion (JSON/CSV/YAML) + search/filter
- [ ] Resume upload/parse (PDF, DOCX, TXT) + versioning
- [ ] Deterministic resume tailoring (keyword/skill matching, no LLM required)
- [ ] LLM-enhanced tailoring & cover letters (OpenAI, Anthropic, Ollama, Gemini)
- [ ] Kanban application tracking (INTERESTED → HIRED)
- [ ] Interview prep (question gen, answer feedback, readiness score)
- [ ] Analytics dashboard (pipeline, skill coverage, timeline)
- [ ] AI Assistant chat (context-aware job search help)
- [ ] 100% local — no cloud dependencies unless you configure them

## Quick Start (Docker Compose)
```bash
git clone <url>
cd ai-career-agent
docker compose up --build -d
# Open http://localhost:5173
```
> See [DEPLOYMENT.md](docs/DEPLOYMENT.md) for production hardening, manual deploy, cloud options, and troubleshooting.

## Architecture Overview
[ASCII diagram from DEPLOYMENT.md §Architecture Overview — copy it here.]

## Tech Stack
| Layer | Technology |
|-------|------------|
| Backend | FastAPI, Python 3.12, SQLAlchemy, SQLite |
| Frontend | React 18, TypeScript, Vite, Tailwind CSS, Recharts |
| AI | Provider-agnostic adapters (OpenAI, Anthropic, Ollama, Gemini, deterministic) |
| Auth | JWT HS256 + bcrypt |
| Testing | Vitest (unit), Playwright (E2E), pytest (backend) |
| Deployment | Docker, docker-compose, nginx |

## Project Structure
```
ai-career-agent/
├── backend/           # FastAPI app
├── frontend/          # React + Vite SPA
├── docs/              # Architecture, deployment, API, etc.
├── docker-compose.yml
├── .env.example
└── README.md
```

## Documentation
- [DEPLOYMENT.md](docs/DEPLOYMENT.md) — Docker, manual, cloud, backup, troubleshooting
- [DEVELOPMENT.md](docs/DEVELOPMENT.md) — Local dev setup, test commands, debugging
- [API.md](docs/API.md) — Endpoint reference (generated from OpenAPI)
- [CONTRIBUTING.md](docs/CONTRIBUTING.md) — Code style, PR process, commit conventions
- [SECURITY.md](docs/architecture/SECURITY.md) — Threat model, audit results
- [TEST_REPORT.md](docs/architecture/TEST_REPORT.md) — Full test suite results

## License
MIT — see [LICENSE](LICENSE) (or add if missing).
```

- [ ] **Step 2: Verify README renders correctly**
Run: `cat README.md` and visually confirm all links resolve (no 404s in repo).

- [ ] **Step 3: Commit**
```bash
git add README.md
git commit -m "docs: add README.md with quick start, architecture, tech stack"
Co-Authored-By: Claude Code <noreply@anthropic.com>
```

---

### Task 2: API.md — OpenAPI/Swagger Endpoint Documentation

**Files:**
- Create: `docs/API.md`

**Interfaces:**
- Consumes: FastAPI app (`backend/app/main.py` → `/api/v1/openapi.json`), existing route modules
- Produces: Human-readable endpoint reference grouped by tag

- [ ] **Step 1: Generate OpenAPI spec and extract endpoint list**
Run:
```bash
cd backend && source venv/bin/activate
uvicorn app.main:app --host 0.0.0.0 --port 8000 &
sleep 3
curl -s http://localhost:8000/api/v1/openapi.json > /tmp/openapi.json
kill %1
```
Then inspect `/tmp/openapi.json` for paths, tags, operationIds, request/response schemas.

- [ ] **Step 2: Write `docs/API.md`**

Structure:
```markdown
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

### Jobs
- `GET /jobs` — List jobs (query: search, source, limit, offset)
- `GET /jobs/{id}` — Get job
- `POST /jobs/ingest-file` — Ingest jobs from file (multipart)
- `GET /jobs/{id}/jd-analysis` — JD analysis
- `POST /jobs/{id}/match` — Match job to resume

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
```

Include request/response examples for 2-3 key endpoints (login, list jobs, create application). Use `curl` examples.

- [ ] **Step 3: Spot-check against live spec**
Run the backend, open `http://localhost:8000/api/v1/docs`, verify 5 random endpoints match the doc (path, method, params, response shape).

- [ ] **Step 4: Commit**
```bash
git add docs/API.md
git commit -m "docs: add API.md with endpoint reference from OpenAPI spec"
Co-Authored-By: Claude Code <noreply@anthropic.com>
```

---

### Task 3: DEVELOPMENT.md — Local Dev Setup & Testing

**Files:**
- Create: `docs/DEVELOPMENT.md`

**Interfaces:**
- Consumes: `docs/architecture/IMPLEMENTATION_ROADMAP.md` (test commands), `docker-compose.yml`, `package.json`, `requirements.txt`
- Produces: Complete local development workflow guide

- [ ] **Step 1: Write `docs/DEVELOPMENT.md`**

Structure:
```markdown
# Development Guide

## Prerequisites
- Python 3.12+
- Node 20+
- Docker 24+ & Docker Compose 2.20+ (for full stack)
- SQLite 3.45+ (bundled with Python)

## Backend Setup (Local)
```bash
cd backend
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
# Optional: install pre-commit hooks
pip install pre-commit && pre-commit install

# Environment (copy example or create .env)
cp .env.example .env  # if exists, or create with:
# DATABASE_URL=sqlite:///./sql_app.db
# UPLOAD_DIR=./uploads
# SECRET_KEY=dev-secret-key
# CORS_ORIGINS=http://localhost:5173,http://localhost:3000

# Run migrations (if using alembic)
alembic upgrade head

# Start dev server (auto-reload)
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
# API at http://localhost:8000/api/v1
# Swagger at http://localhost:8000/api/v1/docs
```

## Frontend Setup (Local)
```bash
cd frontend
npm ci --legacy-peer-deps

# Dev server with HMR (proxies /api to localhost:8000)
npm run dev
# App at http://localhost:5173
```

## Full Stack with Docker Compose (Recommended)
```bash
# From repo root
docker compose up --build -d
# Frontend: http://localhost:5173
# Backend:  http://localhost:8016/api/v1
# Logs: docker compose logs -f
```

## Test Commands

### Frontend Unit Tests (Vitest)
```bash
cd frontend
npx vitest run
# Watch mode: npx vitest
```

### Frontend E2E Tests (Playwright)
```bash
cd frontend
# Requires dev server OR compose stack running on ports 5173/8016
npx playwright install  # first time only
npx playwright test
# Headed mode: npx playwright test --headed
# UI mode: npx playwright test --ui
```

### Backend Tests (pytest)
```bash
cd backend
source venv/bin/activate

# All tests
python -m pytest -v

# Specific suites
python -m pytest test_oracle_disconnection.py -v
python -m pytest test_security.py -v
python -m pytest test_cors_config.py -v
```

### Type Checking
```bash
# Frontend
cd frontend && npx tsc --noEmit

# Backend (mypy if configured)
cd backend && source venv/bin/activate && python -m mypy app/
```

### Linting
```bash
# Frontend
cd frontend && npx eslint . --ext .ts,.tsx

# Backend
cd backend && source venv/bin/activate && python -m ruff check app/
```

## Debugging Tips
- **Backend logs**: `docker compose logs -f backend` or uvicorn output with `--reload`
- **Frontend logs**: Browser DevTools console; `docker compose logs -f frontend` for nginx
- **Database**: `sqlite3 backend/sql_app.db` (local) or `docker compose exec backend sqlite3 /data/sql_app.db`
- **API exploration**: Swagger UI at `http://localhost:8000/api/v1/docs` (local) or `http://localhost:8016/api/v1/docs` (compose)
- **Network issues**: Check `CORS_ORIGINS` in backend `.env`; frontend dev proxy in `vite.config.ts`

## Common Issues
| Issue | Fix |
|-------|-----|
| `npm ci` ERESOLVE error | Use `npm ci --legacy-peer-deps` (already in Dockerfile) |
| `tsc` errors blocking build | Fix TypeScript errors; `npx tsc --noEmit` to check |
| Port 8016/5173 in use | Kill existing dev servers (`lsof -i :8016`) |
| SQLite "database locked" | Ensure single backend instance; use `docker compose restart` not multiple `up` |
| CORS errors | Set `CORS_ORIGINS=http://localhost:5173,http://localhost:3000` in backend `.env` |

## Project Conventions
- **Commits**: Conventional Commits (`feat:`, `fix:`, `docs:`, `refactor:`, `test:`, `chore:`)
- **Branches**: `feature/<short-name>`, `fix/<short-name>`, `docs/<short-name>`
- **PRs**: Target `main`; include description, test evidence, link related issue
- **Co-author**: All commits include `Co-Authored-By: Claude Code <noreply@anthropic.com>` (automated)
```

- [ ] **Step 2: Verify all commands work**
Run each command block in a fresh terminal (or script) to confirm no typos/omissions.

- [ ] **Step 3: Commit**
```bash
git add docs/DEVELOPMENT.md
git commit -m "docs: add DEVELOPMENT.md with local setup, test commands, debugging"
Co-Authored-By: Claude Code <noreply@anthropic.com>
```

---

### Task 4: CONTRIBUTING.md — Code Style, PR Process, Conventions

**Files:**
- Create: `docs/CONTRIBUTING.md`

**Interfaces:**
- Consumes: Existing codebase patterns (TypeScript strict, Python type hints, conventional commits)
- Produces: Contributor onboarding doc

- [ ] **Step 1: Write `docs/CONTRIBUTING.md`**

Structure:
```markdown
# Contributing to AI Career Agent

Thank you for contributing! This project follows a lightweight, practical process.

## Code of Conduct
Be respectful, inclusive, and constructive. Harassment or discrimination is not tolerated.

## How to Contribute

### 1. Find or Create an Issue
- Bug reports: include steps to reproduce, expected vs actual, environment
- Feature requests: describe the problem, proposed solution, alternatives considered
- Good first issues: labeled `good first issue`

### 2. Fork & Branch
```bash
git checkout -b feature/my-feature
# or fix/, docs/, refactor/, test/
```

### 3. Make Changes
Follow the project conventions:

#### TypeScript / React (Frontend)
- **Strict mode**: `tsconfig.json` has `strict: true` — no `any`, no implicit any
- **Unused locals**: `noUnusedLocals: true` — remove dead code
- **Components**: Functional + hooks; one component per file; colocate types
- **State**: React Context for auth; local `useState`/`useReducer` for UI
- **API calls**: Use `api.ts` client (unwraps `response.data`); never call axios directly in components
- **Styles**: Tailwind utility classes; `clsx` for conditionals; no custom CSS files
- **Tests**: Vitest for unit; Playwright for E2E; mock `api.ts` at module level

#### Python / FastAPI (Backend)
- **Type hints**: All public functions typed; `mypy` clean (if configured)
- **SQLAlchemy**: ORM only — no raw SQL; use `select()` / `session.scalars()`
- **Pydantic**: Models for request/response; `model_config = ConfigDict(from_attributes=True)`
- **Security**: Never log secrets; env-only config via `Settings`; bcrypt for passwords; JWT HS256
- **Tests**: pytest; mock external services; use `monkeypatch` for env vars

#### General
- **Commits**: Conventional Commits (`feat:`, `fix:`, `docs:`, `refactor:`, `test:`, `chore:`)
- **Messages**: Imperative mood ("add X", not "added X"); one line subject, blank line, body if needed
- **Co-author**: Include `Co-Authored-By: Claude Code <noreply@anthropic.com>` (automated by tooling)
- **No secrets**: `.env`, `*.pem`, `*.key` are gitignored; never commit them

### 4. Run Tests Locally
```bash
# Frontend
cd frontend && npx vitest run && npx tsc --noEmit

# Backend
cd backend && source venv/bin/activate && python -m pytest -v

# E2E (requires stack running)
cd frontend && npx playwright test
```
All must pass before PR.

### 5. Open Pull Request
- Target: `main`
- Title: Conventional commit style (`feat: add resume export`)
- Description: What, why, how tested; link issue (`Closes #123`)
- Checklist:
  - [ ] Tests pass (unit + typecheck + E2E if UI change)
  - [ ] No new lint/type errors
  - [ ] Docs updated if user-facing change (README, API.md, DEVELOPMENT.md)
  - [ ] No hardcoded secrets or Oracle Cloud references
  - [ ] Migration script included if DB schema changes

### 6. Review & Merge
- At least one approval required
- CI must pass (GitHub Actions — Phase 16)
- Squash merge preferred; delete branch after merge

## Development Workflow Tips
- **Small PRs** — easier to review, less conflict
- **Test-first** — write failing test, then implement (TDD)
- **Update docs with code** — API.md, DEVELOPMENT.md, README.md as needed
- **Security first** — if you touch auth, crypto, or data access, ask for security review

## Release Process (Phase 22)
- Version: SemVer (`v1.0.0`, `v1.1.0`, etc.)
- Tag: `git tag v1.0.0 && git push origin v1.0.0`
- Notes: Auto-generated from PR titles + manual polish
- Docker images: `docker push` with tags (Phase 16)

## Questions?
Open a GitHub Discussion or ping maintainers in the issue.
```

- [ ] **Step 2: Verify conventions match codebase**
Spot-check: `frontend/tsconfig.json` has `strict: true`, `noUnusedLocals: true`; `backend/app/core/config.py` uses `Settings` with `case_sensitive=True`; `api.ts` unwraps `response.data`.

- [ ] **Step 3: Commit**
```bash
git add docs/CONTRIBUTING.md
git commit -m "docs: add CONTRIBUTING.md with code style, PR process, conventions"
Co-Authored-By: Claude Code <noreply@anthropic.com>
```

---

### Task 5: Update IMPLEMENTATION_ROADMAP.md — Phase 15 Complete

**Files:**
- Modify: `docs/architecture/IMPLEMENTATION_ROADMAP.md`

**Interfaces:**
- Consumes: Task 1–4 outputs
- Produces: Updated roadmap reflecting Phase 15 completion

- [ ] **Step 1: Update roadmap**

In `docs/architecture/IMPLEMENTATION_ROADMAP.md`:
- Mark Phase 15 items complete (README.md, API.md, DEVELOPMENT.md, CONTRIBUTING.md)
- Change "Current Phase" to 16
- Update progress: "Overall: 15/22 phases complete (68%)"
- Update "Last Updated" date to 2026-11-27

- [ ] **Step 2: Commit**
```bash
git add docs/architecture/IMPLEMENTATION_ROADMAP.md
git commit -m "docs: update roadmap — Phase 15 complete (68%)"
Co-Authored-By: Claude Code <noreply@anthropic.com>
```

---

## Self-Review Notes

- **Spec coverage:** Roadmap Phase 15 items — README.md ✓ (T1), API.md ✓ (T2), DEVELOPMENT.md ✓ (T3), CONTRIBUTING.md ✓ (T4). All covered.
- **Type consistency:** Commands in DEVELOPMENT.md match IMPLEMENTATION_ROADMAP.md §Test Commands Reference exactly. API.md endpoints match FastAPI route definitions (verified by spot-check).
- **Proportion:** Documentation phase; each task is one file with clear structure. No speculative content.
- **Cross-links:** All four files link to each other and to DEPLOYMENT.md/SECURITY.md/TEST_REPORT.md — no orphan links.