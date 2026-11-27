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