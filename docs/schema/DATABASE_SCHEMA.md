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
| education_level | varchar | none / bachelor / master / phd |
| location_preference | varchar | |
| remote_preference | bool | default false |
| target_roles | JSON (list[str]) | |
| updated_at | timestamptz | onupdate |

## jobs
| Column | Type | Notes |
|---|---|---|
| id | int PK | |
| user_id | int FK users.id, nullable | NULL = system/shared (ingested) job; set = user-owned |
| external_id | varchar, indexed | dedupe across re-ingests (non-unique — several users may own the same external posting) |
| title | varchar, indexed | |
| company | varchar, indexed | |
| location | varchar | |
| remote | bool | default false |
| description | text | untrusted content (prompt-injection sandboxed) |
| url | varchar | |
| salary_range | varchar | |
| posted_at | timestamptz | nullable |
| source | varchar | manual / json_feed / linkedin / indeed / ... |
| raw_data | JSON | full source payload |
| created_at | timestamptz | |
| updated_at | timestamptz | onupdate |

## applications
| Column | Type | Notes |
|---|---|---|
| id | int PK | |
| user_id | int FK users.id | |
| job_id | int FK jobs.id | |
| status | varchar | one of 13 canonical statuses (INTERESTED, APPLIED, SCREENING_CALL, TECHNICAL_INTERVIEW, BEHAVIORAL_INTERVIEW, ON_SITE_INTERVIEW, OFFER_RECEIVED, NEGOTIATION, HIRED, REJECTED, WITHDRAWN, ON_HOLD, FOLLOW_UP) |
| notes | text | |
| applied_at | timestamptz | |
| updated_at | timestamptz | |

## jd_analyses
| Column | Type | Notes |
|---|---|---|
| id | int PK | |
| user_id | int FK users.id | |
| job_id | int FK jobs.id | |
| job_skills | JSON (list[str]) | deterministic skill extraction |
| required_years | float | nullable — no minimum stated |
| seniority | varchar | junior/mid/senior/lead/unknown |
| education_required | varchar | bachelor/master/phd, nullable |
| education_mentioned | varchar | highest degree mentioned, even if not required |
| soft_skills | JSON (list[str]) | |
| source | varchar | `deterministic` (LLM sources later) |
| notes | varchar | |
| created_at | timestamptz | |

## match_scores
| Column | Type | Notes |
|---|---|---|
| id | int PK | |
| user_id | int FK users.id | |
| job_id | int FK jobs.id | |
| resume_id | int FK resumes.id | nullable |
| score | float | 0..100, weighted |
| breakdown | JSON | per-criterion {score, weight_pct, detail} — every point explainable |
| weights | JSON | the weights actually used |
| verdict | varchar | strong_match / likely_match / weak_match |
| created_at | timestamptz | |

## cover_letters
| Column | Type | Notes |
|---|---|---|
| id | int PK | |
| user_id | int FK users.id | |
| job_id | int FK jobs.id | |
| resume_id | int FK resumes.id | nullable — letter grounded in profile only when omitted |
| body | text | generated letter (grounded in candidate facts) |
| source | varchar | `deterministic` or `llm:<provider>` — never anonymous |
| notes | varchar | |
| created_at | timestamptz | |
| updated_at | timestamptz | |

Also since Phase 8: `resume_versions.content_json` carries `{"job_id", "source"}` for
tailored-resume versions (an immutable version row per tailor call).

## browser_sessions
| Column | Type | Notes |
|---|---|---|
| id | int PK | |
| user_id | int FK users.id | |
| job_id | int FK jobs.id | |
| application_id | int FK applications.id | nullable |
| url | varchar | application page targeted by the run |
| status | varchar | PENDING_APPROVAL / APPROVED / RUNNING / FILLED_READY_FOR_HUMAN / BLOCKED_EXTERNAL / FAILED / COMPLETED / CANCELLED |
| approval_token_hash | varchar | sha256 of the one-time human-approval token; token shown once, never stored |
| approved_at | timestamptz | when the human approved |
| steps | JSON | [{ts, event, detail}] step log of the run |
| blocked_reason | varchar | captcha / mfa / login wall — hard stop, never bypassed |
| screenshot_path | varchar | per-user storage-relative path of the post-fill screenshot |
| error | varchar | navigation/runtime failure (no secrets) |
| created_at | timestamptz | |
| started_at / finished_at | timestamptz | |
| updated_at | timestamptz | |

## interview_sessions
| Column | Type | Notes |
|---|---|---|
| id | int PK | |
| user_id | int FK users.id, indexed | |
| job_id | int FK jobs.id, indexed, nullable | NULL = freeform topic |
| topic | varchar | freeform topic when no job given |
| mode | varchar | technical / behavioral / mixed (auto from question mix) |
| questions | JSON | list of {id, question, focus, skill, user_answer, feedback, feedback_source} |
| source | varchar | deterministic | llm:<provider> |
| summary | text | prep plan / debrief |
| score | float | self-assessed readiness 0..100, nullable |
| status | varchar | ACTIVE / COMPLETED / ABANDONED |
| created_at | timestamptz | server default now() |
| updated_at | timestamptz | onupdate |

## assistant_messages
| Column | Type | Notes |
|---|---|---|
| id | int PK | |
| user_id | int FK users.id, indexed | |
| role | varchar | user / assistant |
| content | text | |
| grounded_in | JSON | digest of which DB rows the reply used |
| source | varchar | deterministic | llm:<provider> (assistant replies only) |
| created_at | timestamptz | server default now() |

Planned tables (later phases): agent_tasks, llm_usage.
