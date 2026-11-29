# Architecture — AI Career Agent

**Version:** 1.0  
**Date:** 2026-11-27

---

## 1. High-Level Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                         CLIENT (Browser)                            │
│  React 18 + TypeScript + Vite + React Router + Recharts + Tailwind │
└─────────────────────────────┬───────────────────────────────────────┘
                              │ HTTPS / REST API
                              ▼
┌─────────────────────────────────────────────────────────────────────┐
│                      BACKEND (FastAPI)                              │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐              │
│  │   Auth       │  │   Core       │  │   Business   │              │
│  │   Service    │  │   Modules    │  │   Modules    │              │
│  │  (JWT/bcrypt)│  │ (14 modules) │  │  (14 modules)│              │
│  └──────────────┘  └──────────────┘  └──────────────┘              │
│         │                │                   │                      │
│         ▼                ▼                   ▼                      │
│  ┌──────────────────────────────────────────────────────────────┐  │
│  │                    AI ABSTRACTION LAYER                       │  │
│  │  ┌───────────┐ ┌───────────┐ ┌───────────┐ ┌──────────────┐  │  │
│  │  │Providers  │ │ Registry  │ │  Service  │ │ Deterministic│  │  │
│  │  │(7 types)  │ │(health,   │ │(routing,  │ │  Fallbacks   │  │  │
│  │  │           │ │ routing)  │ │ fallback) │ │  (7 tasks)   │  │  │
│  │  └───────────┘ └───────────┘ └───────────┘ └──────────────┘  │  │
│  └──────────────────────────────────────────────────────────────┘  │
│                              │                                      │
│         ▼                ▼                   ▼                      │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐              │
│  │  SQLite /    │  │  Local File  │  │  Playwright  │              │
│  │  PostgreSQL  │  │  Storage     │  │  (optional)  │              │
│  │  (SQLAlchemy)│  │  (./uploads) │  │              │              │
│  └──────────────┘  └──────────────┘  └──────────────┘              │
└─────────────────────────────────────────────────────────────────────┘
```

---

## 2. Backend Module Architecture (14 Modules)

### Core Modules (Foundation)
| Module | Responsibility | Key Files |
|--------|---------------|-----------|
| **Auth** | Registration, login, JWT tokens, bcrypt | `app/services/auth/` |
| **Config** | Pydantic Settings from env | `app/core/config.py` |
| **Database** | SQLAlchemy engine, sessions, migrations | `app/core/database.py` |
| **Security** | Password hashing, JWT encode/decode | `app/core/security.py` |

### Product Modules (Business Logic)
| Module | Responsibility | Key Tables | AI Tasks |
|--------|---------------|------------|----------|
| **Profiles** | Candidate profile CRUD | `candidate_profiles` | — |
| **Resumes** | Upload, parse, versions, export | `resumes`, `resume_versions` | — |
| **Jobs** | Job CRUD, JSON feed ingest | `jobs` | — |
| **JD Analysis** | Deterministic JD breakdown | `jd_analyses` | `JD_ANALYSIS` |
| **Matching** | 7-criterion job-resume scoring | `match_scores` | `MATCH` |
| **Applications** | 13-status Kanban board | `applications` | — |
| **Career** | Resume tailoring, cover letters | `cover_letters` | `RESUME_TAILOR`, `COVER_LETTER` |
| **Interview** | Prep sessions, Q&A, scoring | `interview_sessions` | `INTERVIEW_PREP` |
| **Assistant** | Intent-based career chat | `assistant_messages` | `CAREER_ASSISTANT` |
| **Analytics** | Pipeline metrics, skill gaps | (computed) | — |
| **Browser** | Playwright automation | `browser_sessions` | `BROWSER_AGENT` |
| **AI Settings** | Provider config, task routing | `ai_provider_settings`, `ai_task_routing` | — |

---

## 3. AI Provider Abstraction Layer

### Design Principles
1. **Provider-agnostic** — Business modules never import provider code
2. **Local-first** — Zero provider = full functionality via deterministic fallbacks
3. **Observable** — Every Result carries `source` ("llm:provider" or "deterministic")
4. **Safe** — `build_safe_prompt()` prevents injection via untrusted content separation

### Core Interfaces (`app/services/ai/llm.py`)

```python
class LLMTask(Enum):
    CHAT = "chat"
    JD_ANALYSIS = "jd_analysis"
    MATCH = "match"
    RESUME_TAILOR = "resume_tailor"
    COVER_LETTER = "cover_letter"
    INTERVIEW_PREP = "interview_prep"
    CAREER_ASSISTANT = "career_assistant"
    BROWSER_AGENT = "browser_agent"

class LLMRequest:
    task: LLMTask
    prompt: str
    system: str | None
    model: str | None
    untrusted_content: list[str]  # Separated to prevent injection

class LLMResponse:
    text: str
    model: str
    latency_ms: float

class Result[T]:
    value: T
    source: str          # "llm:openai" or "deterministic"
    detail: str          # e.g., "model=gpt-4o 1200ms" or "fallback: timeout"
```

### Provider Registry (`app/services/ai/registry.py`)

```python
class ProviderRegistry:
    def register(self, provider: BaseProvider) -> None
    def get(self, name: str) -> BaseProvider | None
    def route(self, task: LLMTask, model: str | None = None) -> BaseProvider | None
    def health(self) -> list[ProviderHealth]  # All providers
```

**Routing Logic:**
1. Explicit task routing from `AIService._routing` (persisted in DB)
2. Auto-selection by task capability + health status
3. Fallback to deterministic if no provider available

### AI Service (`app/services/ai/service.py`)

```python
class AIService:
    def __init__(self, registry: ProviderRegistry, routing: dict | None):
        self.registry = registry
        self._routing = routing or {}
    
    def provider_for(self, task: LLMTask, model: str | None) -> BaseProvider | None
    def is_available(self) -> bool
    def run(self, task: LLMTask, *, prompt: str, fallback: Callable[[], T] | None = ...) -> Result[T]
```

**Fallback Guarantee:** Every `run()` call accepts `fallback` callable. If no provider or provider fails, deterministic fallback executes. Result source = "deterministic".

---

## 4. Provider Implementations

### Shared Base: `OpenAICompatibleProvider`
Used by: OpenAI, Ollama, LM Studio, vLLM, Custom endpoints

```python
class OpenAICompatibleProvider(BaseProvider):
    def __init__(self, name: str, base_url: str, api_key: str | None, model: str):
        # Async httpx client with timeout, retries
    
    async def complete(self, request: LLMRequest) -> LLMResponse
    def check_health(self) -> ProviderHealth
    def is_configured(self) -> bool
```

### Provider-Specific Classes
| Provider | Class | Config Env Vars |
|----------|-------|-----------------|
| OpenAI | `OpenAIProvider` (extends compat) | `OPENAI_API_KEY`, `OPENAI_MODEL` |
| Anthropic | `AnthropicProvider` (native) | `ANTHROPIC_API_KEY`, `ANTHROPIC_MODEL` |
| Gemini | `GeminiProvider` (native) | `GEMINI_API_KEY`, `GEMINI_MODEL` |
| Ollama | `OllamaProvider` (extends compat) | `OLLAMA_BASE_URL`, `OLLAMA_MODEL` |
| LM Studio | `OpenAICompatibleProvider` | `OPENAI_COMPAT_BASE_URL`, `OPENAI_COMPAT_API_KEY`, `OPENAI_COMPAT_MODEL` |
| vLLM | `OpenAICompatibleProvider` | Same as LM Studio |
| Custom | `OpenAICompatibleProvider` | `CUSTOM_LLM_BASE_URL`, `CUSTOM_LLM_API_KEY`, `CUSTOM_LLM_MODEL` |

---

## 5. Deterministic Fallbacks (Zero-AI Operation)

### JD Analysis (`app/services/jd/service.py`)
```python
def _deterministic_analyze(text: str) -> dict:
    # 1. Skill extraction: regex + keyword dictionary
    # 2. Experience parsing: "X+ years", "X years"
    # 3. Seniority: keyword scoring (junior/mid/senior/lead)
    # 4. Education: degree keyword detection
    # 5. Soft skills: predefined list matching
    return {skills, required_years, seniority, education, soft_skills}
```

### Match Scoring (`app/services/jd/matching.py`)
```python
def compute_match(ctx: MatchContext) -> dict:
    # 7 criteria, weighted sum (weights configurable per-user)
    tech_score      = skill_overlap(jd_skills, candidate_skills)
    experience_score = min(1.0, candidate_years / max(1, jd_years))
    responsibility_score = role_level_match(candidate, jd)
    role_score      = title_similarity(candidate_roles, jd_title)
    location_score  = location_match(candidate_prefs, jd_location)
    education_score = education_match(candidate, jd_education)
    other_score     = soft_skills + certifications + etc.
    
    overall = sum(w * s for w, s in zip(weights, scores))
    verdict = "strong_match" if overall >= 75 else "likely_match" if overall >= 50 else "weak_match"
    return {score: overall*100, breakdown, weights, verdict}
```

### Resume Tailoring (`app/services/career/service.py`)
```python
def _deterministic_tailored_resume(resume: Resume, jd_analysis: JDAnalysis) -> str:
    # 1. Parse resume sections
    # 2. Inject JD keywords into skills/summary
    # 3. Reorder experience bullets by relevance
    # 4. Add missing keyword section
    return tailored_text
```

### Cover Letters (`app/services/career/service.py`)
```python
def _deterministic_cover_letter(profile, jd, resume) -> str:
    template = """Dear Hiring Manager,
    I'm applying for {title} at {company}. With {years} years in {top_skills}...
    """
    return template.format(...)
```

### Interview Prep (`app/services/interview/service.py`)
```python
DETERMINISTIC_QUESTIONS = {
    "technical": [...], "behavioral": [...], "system_design": [...]
}
def create_session(topic, job_id=None) -> InterviewSession:
    questions = DETERMINISTIC_QUESTIONS.get(topic, DEFAULT)
    return session
```

### Career Assistant (`app/services/assistant/service.py`)
```python
def _deterministic_answer(intent: str, user_id: int, db: Session) -> str:
    if intent == "matches": return _format_matches(db, user_id)
    if intent == "gaps": return _format_skill_gaps(db, user_id)
    if intent == "timeline": return _format_timeline(db, user_id)
    return "I can help with matches, gaps, or timeline."
```

---

## 6. Data Flow Examples

### Job Match Flow (No AI Provider)
```
User → POST /jobs/{id}/match?resume_id=X
  → JDService.match_job()
    → jd_service.analyze_job() → JDAnalysis (deterministic)
    → matching.compute_match() → MatchScore (7-criterion algorithm)
    → Save MatchScore to DB
    → Return MatchOut {score, breakdown, verdict, jd_skills}
  → Response (source="deterministic" implicit)
```

### Resume Tailoring with AI Provider
```
User → POST /career/tailor?resume_id=X&job_id=Y
  → CareerService.tailor_resume()
    → ai_service.run(RESUME_TAILOR, prompt=..., fallback=deterministic_tailor)
      → ProviderRegistry.route(RESUME_TAILOR) → OpenAIProvider
      → OpenAIProvider.complete() → LLMResponse
      → Result(value=tailored_text, source="llm:openai", detail="model=gpt-4o 1200ms")
    → Save CoverLetter to DB with source
    → Return tailored text
```

### Interview Session (Deterministic)
```
User → POST /interview/sessions {topic: "system_design", job_id: 1}
  → InterviewService.create_session()
    → DETERMINISTIC_QUESTIONS["system_design"] → 5 questions
    → Save InterviewSession to DB
    → Return session with questions
```

---

## 7. Security Architecture

### Authentication
- **JWT** (HS256) with configurable expiry (default 6912 min = 4.8 days)
- **bcrypt** for password hashing (cost factor default 12)
- **Per-request user resolution** via `get_current_user` dependency

### Authorization
- **Row-level isolation**: All queries filtered by `user_id`
- **Job ownership**: Users only see jobs they created or public feeds
- **Application ownership**: Users only manage their applications

### Data Protection
- **No secrets in code**: All credentials via environment variables
- **SQL injection prevention**: SQLAlchemy ORM (parameterized queries)
- **Prompt injection prevention**: `build_safe_prompt()` separates untrusted content
- **File upload validation**: Type checking, size limits (15 MB), local storage only

### Network
- **CORS**: Configurable origins (currently `*` for dev)
- **No external calls** unless AI provider configured
- **Playwright**: Runs headless, user-approval required for each run

---

## 8. Deployment Architecture

### Development
```
Backend:  uvicorn app.main:app --reload --port 8000
Frontend: npm run dev --port 5173 (Vite proxy to :8000)
DB:       SQLite (./sql_app.db)
Files:    ./uploads/
```

### Production
```
Backend:  gunicorn -w 4 -k uvicorn.workers.UvicornWorker app.main:app
Frontend: nginx + static files (npm run build → dist/)
DB:       PostgreSQL (DATABASE_URL=postgresql+psycopg2://...)
Files:    Shared volume / S3-compatible
SSL:      Terminated at nginx / load balancer
```

### Docker (Planned)
```dockerfile
# Backend
FROM python:3.12-slim
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY . .
CMD ["gunicorn", "-w", "4", "-k", "uvicorn.workers.UvicornWorker", "app.main:app"]

# Frontend
FROM node:20-alpine AS builder
WORKDIR /app
COPY package*.json .
RUN npm ci
COPY . .
RUN npm run build

FROM nginx:alpine
COPY --from=builder /app/dist /usr/share/nginx/html
```

---

## 9. Observability

### Logging
- Structured JSON logging via `structlog`
- Levels: DEBUG, INFO, WARNING, ERROR
- Request ID correlation

### Health Endpoints
- `GET /health` — Liveness probe
- `GET /api/v1/ai/providers` — Provider health (NOT_CONFIGURED/HEALTHY/OFFLINE)

### Metrics (Future)
- Prometheus `/metrics` endpoint
- Request latency, error rates, AI provider latency

---

## 10. Extension Points

### Adding a New AI Provider
1. Implement `BaseProvider` in `app/services/ai/providers/`
2. Add to `build_default_registry()` in `registry.py`
3. Add env vars to `config.py` and `.env.example`
4. Test with `AIService.run()` and deterministic fallback

### Adding a New Business Module
1. Create SQLAlchemy model in `app/models/`
2. Create Pydantic schemas in `app/schemas/`
3. Create service in `app/services/{module}/`
4. Create API endpoints in `app/api/v1/endpoints/`
5. Register router in `app/api/v1/api.py`
6. Add frontend page + API client calls
7. Write tests (unit + integration)

### Adding a New Deterministic Fallback
1. Implement `_deterministic_*` function in service
2. Pass as `fallback=` to `ai_service.run()`
3. Test with no providers configured

---

**Architecture Review Complete** — Modular, provider-agnostic, local-first design with comprehensive fallback guarantees.
