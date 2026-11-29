# Remaining Modules Implementation Design

## Overview

This design document outlines the implementation plan for the remaining modules from the master execution prompt. The platform currently has a solid foundation with core career management modules and the Company Intelligence module fully implemented and deployed. This document covers the remaining 10+ advanced modules.

## Current State Audit

### Already Implemented (Complete)
- Core FastAPI backend with SQLAlchemy/SQLite
- JWT authentication (register, login, token refresh)
- React + TypeScript + Vite frontend with routing
- 10 standard career management pages
- **Company Intelligence Module** (7 pages) - Complete
- Production deployment on Oracle Cloud with Caddy + Tailscale
- Systemd service management
- Oracle disconnection test suite (9 tests passing)

### Missing Modules (To Implement)
1. **Advanced Job Discovery** - Multi-source scraping, aggregation, deduplication
2. **Cover Letter Studio** - AI-powered cover letter generation
3. **Recruiter Communication & Outreach** - Email threading, templates, tracking
4. **Multi-Agent Orchestration** - Agent framework, registration, communication
5. **Email & Notification Intelligence** - Gmail/Outlook OAuth, classification, parsing
6. **Analytics & Knowledge Intelligence** - Career knowledge graph, job decision engine
7. **Autonomous Job Search Manager** - Automated workflows, scheduling
6. **Job Application Decision Engine** - AI-powered apply/not-apply recommendations
9. **Career Knowledge Graph** - Entity relationships, skill mapping
10. **Recruiter Relationship Intelligence** - CRM for recruiter interactions
11. **Personal Career Copilot** - Conversational AI career advisor

## Architecture Contracts

### Database Naming Conventions
- Tables: snake_case, plural (e.g., `company_profiles`, `contact_research_jobs`)
- Columns: snake_case (e.g., `created_at`, `verification_level`)
- Foreign keys: `{table}_id` (e.g., `company_id`, `user_id`)
- Indexes: `idx_{table}_{column}` or `idx_{table}_{col1}_{col2}`

### API Endpoint Conventions
- RESTful: `GET /api/v1/{resource}`, `POST /api/v1/{resource}`, `PATCH /api/v1/{resource}/{id}`, `DELETE /api/v1/{resource}/{id}`
- Nested resources: `GET /api/v1/companies/{company_id}/contacts`
- Search/filter: Query parameters (`?search=...&limit=50&offset=0`)
- Versioning: `/api/v1/` prefix for all endpoints

### Request/Response Schemas
- All requests/responses use Pydantic models
- List responses: Array of objects (not wrapped)
- Error format: `{"detail": "error message"}` with appropriate HTTP status
- Pagination: `limit`, `offset` query params; response includes total count in header or separate endpoint

### Authentication
- JWT Bearer tokens in Authorization header
- Token expiry: 24 hours (configurable)
- Refresh token rotation
- Role-based access control (user, admin)

### AI Provider Interfaces
- Abstract base class for LLM providers
- Provider-agnostic interface for chat, completion, embedding
- Fallback chain: OpenAI -> Anthropic -> Local (Ollama)
- Rate limiting and retry logic per provider

### Frontend API Client
- Axios instance with interceptors
- Automatic token attachment
- Automatic token refresh on 401
- Centralized error handling
- TypeScript interfaces matching backend schemas

## Implementation Waves

### WAVE 0: Foundation & Contracts (Week 1)
- [ ] Extend database schema for new modules
- [ ] Create Alembic migrations
- [ ] Define shared Pydantic schemas
- [ ] Establish AI provider abstraction layer
- [ ] Create agent orchestration framework
- [ ] Set up testing infrastructure for new modules

### WAVE 1: Job Discovery & Company Intelligence Extension (Week 2-3)
- [ ] Job Discovery scraper framework (Scrapling/Playwright)
- [ ] Multi-source job aggregator (LinkedIn, Indeed, company career pages)
- [ ] Job normalization and deduplication
- [ ] Job monitoring and alerts
- [ ] Extend Company Intelligence with recruiter discovery
- [ ] Hiring manager discovery
- [ ] Contact-source attribution
- [ ] Advanced email verification pipeline

### WAVE 2: Resume & Application Intelligence (Week 3-4)
- [ ] Resume parsing (PDF/DOCX)
- [ ] Resume tailoring engine
- [ ] ATS optimization analyzer
- [ ] Keyword extraction and scoring
- [ ] Cover Letter Studio
- [ ] Application automation (Playwright form filling)
- [ ] Application readiness scoring

### WAVE 3: Multi-Agent Orchestration & Email Intelligence (Week 4-5)
- [ ] Agent registration and discovery
- [ ] Inter-agent communication (message bus)
- [ ] Task delegation and shared context
- [ ] Gmail OAuth integration
- [ ] Outlook OAuth integration
- [ ] Email classification (application confirmation, interview invite, rejection)
- [ ] Notification system
- [ ] Calendar integration

### WAVE 4: Advanced Intelligence Modules (Week 5-6)
- [ ] Career Knowledge Graph (entities, relationships, skill mapping)
- [ ] Job Decision Engine (apply/not-apply recommendations)
- [ ] Recruiter Relationship Intelligence (CRM)
- [ ] Career Copilot (conversational advisor)
- [ ] Autonomous Job Search Manager (scheduling, workflows)

### WAVE 5: Integration, Testing & Deployment (Week 6-7)
- [ ] Full integration testing
- [ ] E2E Playwright tests
- [ ] Security review
- [ ] Oracle disconnection testing (extended)
- [ ] Production build and Docker verification
- [ ] Documentation and deployment guides

## Model Routing Strategy

| Task Category | Primary Model | Fallback |
|---------------|--------------|----------|
| Architecture & Complex Backend | Claude Opus / Sonnet 4 | GPT-4o |
| AI Orchestration & Agent Framework | Claude Opus | GPT-4o |
| CRUD Implementation | Claude Sonnet / Haiku | GPT-4o-mini |
| Frontend Components | Claude Sonnet | GPT-4o-mini |
| Test Generation | Claude Haiku | GPT-4o-mini |
| Documentation | Claude Haiku | GPT-4o-mini |
| Scraping/Automation Code | Claude Sonnet | GPT-4o |

## Git Worktree Strategy

| Module | Branch |
|--------|--------|
| Job Discovery | `feature/job-discovery` |
| Company Intelligence Extensions | `feature/company-intelligence-ext` |
| Resume Studio | `feature/resume-studio` |
| Cover Letter Studio | `feature/cover-letter` |
| Application Automation | `feature/app-automation` |
| Recruiter Outreach | `feature/recruiter-outreach` |
| Interview/Career Intelligence | `feature/interview-career` |
| Email Intelligence | `feature/email-intelligence` |
| Multi-Agent Orchestration | `feature/agent-orchestration` |
| Analytics/Knowledge Graph | `feature/analytics-kg` |
| Autonomous Search | `feature/autonomous-search` |
| Frontend Integration | `feature/frontend-integration` |
| Testing & Security | `feature/testing-security` |

## File Ownership

| File/Directory | Owner Agent |
|----------------|-------------|
| `app/models/` | Backend Architect (shared) |
| `app/schemas/` | Backend Architect (shared) |
| `app/api/v1/endpoints/job_discovery.py` | Job Discovery |
| `app/api/v1/endpoints/cover_letter.py` | Resume Studio |
| `app/api/v1/endpoints/recruiter_outreach.py` | Recruiter Outreach |
| `app/api/v1/endpoints/email_intelligence.py` | Email Intelligence |
| `app/api/v1/endpoints/agent_orchestration.py` | Multi-Agent Orchestration |
| `app/api/v1/endpoints/analytics.py` | Analytics/Knowledge Graph |
| `app/api/v1/endpoints/autonomous_search.py` | Autonomous Search |
| `app/services/job_discovery/` | Job Discovery |
| `app/services/resume_studio/` | Resume Studio |
| `app/services/cover_letter/` | Cover Letter Studio |
| `app/services/recruiter_outreach/` | Recruiter Outreach |
| `app/services/email_intelligence/` | Email Intelligence |
| `app/services/agent_orchestration/` | Multi-Agent Orchestration |
| `app/services/analytics/` | Analytics/Knowledge Graph |
| `app/services/autonomous_search/` | Autonomous Search |
| `app/agents/` | Multi-Agent Orchestration |
| `frontend/src/pages/JobDiscovery*` | Frontend Engineer |
| `frontend/src/pages/CoverLetter*` | Frontend Engineer |
| `frontend/src/pages/RecruiterOutreach*` | Frontend Engineer |
| `frontend/src/pages/EmailIntelligence*` | Frontend Engineer |
| `frontend/src/pages/Analytics*` | Frontend Engineer |
| `frontend/src/pages/AutonomousSearch*` | Frontend Engineer |
| `frontend/src/components/agents/` | Multi-Agent Orchestration |

## Dependencies to Add

```toml
# Backend (pyproject.toml / requirements.txt)
scrapling>=0.1.0
playwright>=1.40.0
python-docx>=1.1.0
pdfplumber>=0.10.0
google-auth-oauthlib>=1.2.0
google-api-python-client>=2.100.0
msal>=1.25.0
networkx>=3.2  # For knowledge graph
celery>=5.3.0  # For background tasks
redis>=5.0.0   # For message bus/cache
apscheduler>=3.10.0  # For scheduling

# Frontend (package.json)
@tanstack/react-query  # Already installed
recharts  # Already installed
react-flow-renderer  # For knowledge graph visualization
socket.io-client  # For real-time agent updates
```

## Security Considerations

- No auto-send emails without explicit user approval
- No CAPTCHA bypass
- No automated job application submission without human review
- OAuth tokens encrypted at rest
- Scrapers respect robots.txt and rate limits
- All external API calls go through provider abstraction with logging
- PII handling: minimal storage, encryption, user consent

## Success Criteria

1. All 16 major modules have backend APIs and frontend pages
2. Multi-agent orchestration framework operational
3. Job discovery scrapes from 3+ sources
4. Email intelligence classifies 4+ email types
5. Career Knowledge Graph has 5+ entity types with relationships
6. Autonomous search runs scheduled workflows
7. All tests pass (unit, integration, E2E)
8. Oracle disconnection tests extended and passing
9. Production build succeeds
10. Deployment to Oracle Cloud verified

## Next Steps

1. Create implementation backlog with task breakdown
2. Assign agents to Wave 0 tasks
3. Begin database migration design
4. Set up agent orchestration framework skeleton