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