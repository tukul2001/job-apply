# Database Schema

Source of truth: `backend/app/models/models.py` (ORM) + Alembic in `backend/alembic/`.
Default runtime database: `backend/sql_app.db` (SQLite). PostgreSQL in production via `DATABASE_URL`.

## users
| Column | Type | Notes |
|---|---|---|
| id | int PK | |
| email | varchar, unique, indexed | login identifier |
| hashed_password | varchar | bcrypt |
| full_name | varchar | nullable |
| is_active | bool | default true |
| created_at | timestamptz | server default now() |

## candidate_profiles (1:1 with users)
| Column | Type | Notes |
|---|---|---|
| id | int PK | |
| user_id | int FK users.id, unique | |
| summary | varchar | |
| skills | JSON (list[str]) | |
| experience_years | float | |
| location_preference | varchar | |
| remote_preference | bool | default false |
| target_roles | JSON (list[str]) | |
| updated_at | timestamptz | onupdate |

## jobs
| Column | Type | Notes |
|---|---|---|
| id | int PK | |
| external_id | varchar, unique, indexed | dedupe across re-crawls |
| title | varchar, indexed | |
| company | varchar, indexed | |
| location | varchar | |
| description | text | untrusted content (prompt-injection sandboxed) |
| url | varchar | |
| salary_range | varchar | |
| posted_at | timestamptz | |
| source | varchar | linkedin/indeed/... |
| raw_data | JSON | full scrape payload |
| created_at | timestamptz | |

## applications
| Column | Type | Notes |
|---|---|---|
| id | int PK | |
| user_id | int FK users.id | |
| job_id | int FK jobs.id | |
| status | varchar | INTERESTED/APPLIED/INTERVIEWING/... |
| notes | text | |
| applied_at | timestamptz | |
| updated_at | timestamptz | |

Planned tables (later phases): resumes, resume_versions, jd_analyses, match_scores,
cover_letters, agent_tasks, llm_usage, browser_sessions, interview_sessions.
