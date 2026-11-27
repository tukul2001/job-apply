# AI Career Agent

> Local-first, Oracle-independent, LLM-provider-agnostic job application & career management platform.

AI Career Agent helps you organize every step of your job search — from ingesting job postings and managing tailored resumes to tracking applications on a Kanban board, preparing for interviews, and analyzing your pipeline. It runs 100% locally with SQLite, requires no cloud accounts, and works without any LLM configured. When you want AI assistance, plug in OpenAI, Anthropic, Ollama, or Gemini — or use the built-in deterministic engine for keyword/skill matching.

## Features
- [x] User auth (JWT, bcrypt, per-user data isolation)
- [x] Job ingestion (JSON/CSV/YAML) + search/filter
- [x] Resume upload/parse (PDF, DOCX, TXT) + versioning
- [x] Deterministic resume tailoring (keyword/skill matching, no LLM required)
- [x] LLM-enhanced tailoring & cover letters (OpenAI, Anthropic, Ollama, Gemini)
- [x] Kanban application tracking (INTERESTED → HIRED)
- [x] Interview prep (question gen, answer feedback, readiness score)
- [x] Analytics dashboard (pipeline, skill coverage, timeline)
- [x] AI Assistant chat (context-aware job search help)
- [x] 100% local — no cloud dependencies unless you configure them

## Quick Start (Docker Compose)
```bash
git clone <url>
cd ai-career-agent
docker compose up --build -d
# Open http://localhost:5173
```
> See [DEPLOYMENT.md](docs/DEPLOYMENT.md) for production hardening, manual deploy, cloud options, and troubleshooting.

## Architecture Overview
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