# Agent Assignments

## Active Agents

| Agent ID | Role | Model | Branch | Current Task | Status |
|----------|------|-------|--------|--------------|--------|
| agent-001 | Backend & Database Architect | Claude Opus | feature/database-extensions | TASK-001: Database Schema Extensions | NOT_STARTED |
| agent-002 | AI Agent Architecture Engineer | Claude Opus | feature/ai-provider-abstraction | TASK-004: AI Provider Abstraction Layer | NOT_STARTED |
| agent-003 | AI Agent Architecture Engineer | Claude Sonnet | feature/agent-orchestration | TASK-005: Agent Orchestration Framework | NOT_STARTED |
| agent-004 | QA & Security Engineer | Claude Sonnet | feature/testing-infrastructure | TASK-006: Testing Infrastructure Extensions | NOT_STARTED |
| agent-005 | Job Discovery Intelligence | Claude Sonnet | feature/job-discovery | TASK-101: Job Discovery Scraper Framework | NOT_STARTED |
| agent-006 | Company Intelligence | Claude Sonnet | feature/company-intelligence-ext | TASK-104: Recruiter Discovery | NOT_STARTED |
| agent-007 | Resume & ATS Intelligence | Claude Sonnet | feature/resume-studio | TASK-201: Resume Parsing | NOT_STARTED |
| agent-008 | Application & Outreach Intelligence | Claude Sonnet | feature/app-automation | TASK-205: Application Automation | NOT_STARTED |
| agent-009 | Email & Integration Engineer | Claude Sonnet | feature/email-intelligence | TASK-304: Gmail OAuth Integration | NOT_STARTED |
| agent-010 | Analytics & Knowledge Intelligence | Claude Opus | feature/analytics-kg | TASK-401: Career Knowledge Graph | NOT_STARTED |
| agent-011 | Analytics & Knowledge Intelligence | Claude Sonnet | feature/autonomous-search | TASK-405: Autonomous Job Search Manager | NOT_STARTED |
| agent-012 | Frontend & UX Engineer | Claude Sonnet | feature/frontend-integration | TASK-501: Frontend Integration - All New Pages | NOT_STARTED |
| agent-013 | Integration & Code Review Engineer | Claude Sonnet | feature/testing-security | TASK-504: Full Integration Testing | NOT_STARTED |

## Model Routing

| Task Type | Primary Model | Fallback Model |
|-----------|--------------|----------------|
| Architecture & Complex Backend | claude-opus-4 | gpt-4o |
| AI Orchestration & Agent Framework | claude-opus-4 | gpt-4o |
| CRUD Implementation | claude-sonnet-4 | gpt-4o-mini |
| Frontend Components | claude-sonnet-4 | gpt-4o-mini |
| Test Generation | claude-haiku-3.5 | gpt-4o-mini |
| Documentation | claude-haiku-3.5 | gpt-4o-mini |
| Scraping/Automation Code | claude-sonnet-4 | gpt-4o |

## Coordination Rules

1. **File Ownership**: Each file/directory has a single assigned owner agent (see IMPLEMENTATION_BACKLOG.md)
2. **Shared Files**: `app/models/`, `app/schemas/`, `alembic/` - owned by Backend Architect, changes coordinated via PR
3. **Communication**: Agents report status updates to IMPLEMENTATION_STATE.md
4. **Blocking**: If blocked, agent updates status to BLOCKED with reason in IMPLEMENTATION_STATE.md
5. **Integration**: Integration Engineer reviews and merges all PRs
6. **Verification**: No task marked COMPLETED until tests pass and integration verified

## Communication Protocol

Agents update status in IMPLEMENTATION_STATE.md with:
- Task ID
- Current status
- Files modified
- Tests run/results
- Dependencies/blockers
- Git branch/commit

Lead Orchestrator monitors and reassigns work as needed.