"""Analytics — computed live from real database rows only.

Every number returned here is an aggregate over actual Application /
MatchScore / JDAnalysis / Resume / InterviewSession rows belonging to the
user. Nothing is estimated, simulated or sampled. Empty data yields zeros
and empty lists, never placeholder trends.
"""
from __future__ import annotations

from sqlalchemy import func
from sqlalchemy.orm import Session as DbSession

from app.models.browser import BrowserSession
from app.models.interview import InterviewSession
from app.models.jd import JDAnalysis, MatchScore
from app.models.models import Application, CandidateProfile, Job
from app.models.resume import Resume
from app.services.applications.statuses import TERMINAL, VALID


def _profile(db: DbSession, user_id: int) -> CandidateProfile | None:
    return db.query(CandidateProfile).filter(CandidateProfile.user_id == user_id).first()


def overview(db: DbSession, user_id: int) -> dict:
    apps = db.query(Application).filter(Application.user_id == user_id).all()
    by_status = {s: 0 for s in VALID}
    for a in apps:
        by_status[a.status] = by_status.get(a.status, 0) + 1

    total = len(apps)
    reached = [s for s in ("SCREENING_CALL", "TECHNICAL_INTERVIEW", "BEHAVIORAL_INTERVIEW", "ON_SITE_INTERVIEW", "OFFER_RECEIVED", "NEGOTIATION", "HIRED") if by_status.get(s)]
    hired = by_status.get("HIRED", 0)
    decided = sum(by_status.get(s, 0) for s in TERMINAL)
    # conversion is a real ratio over real rows; None (not 0) when undefined
    response_rate = None
    responded = total - by_status.get("INTERESTED", 0) - by_status.get("ON_HOLD", 0)
    if total:
        response_rate = round(100.0 * responded / total, 1)
    interview_rate = None
    if responded > 0:
        into_interview = sum(
            by_status.get(s, 0)
            for s in ("SCREENING_CALL", "TECHNICAL_INTERVIEW", "BEHAVIORAL_INTERVIEW", "ON_SITE_INTERVIEW", "OFFER_RECEIVED", "NEGOTIATION", "HIRED")
        )
        interview_rate = round(100.0 * into_interview / responded, 1)

    matches = db.query(MatchScore).filter(MatchScore.user_id == user_id).all()
    scores = [m.score for m in matches if m.score is not None]
    verdicts = {"strong_match": 0, "likely_match": 0, "weak_match": 0}
    for m in matches:
        if m.verdict in verdicts:
            verdicts[m.verdict] += 1

    jobs_total = db.query(Job).filter((Job.user_id == user_id) | (Job.user_id.is_(None))).count()
    analyzed = db.query(JDAnalysis.id).filter(JDAnalysis.user_id == user_id).count()

    return {
        "source": "database",  # nothing here is synthetic
        "applications": {
            "total": total,
            "by_status": by_status,
            "reached_stages": reached,
            "response_rate_pct": response_rate,
            "interview_rate_pct": interview_rate,
        },
        "matches": {
            "computed": len(matches),
            "avg_score": round(sum(scores) / len(scores), 1) if scores else None,
            "best_score": max(scores) if scores else None,
            "worst_score": min(scores) if scores else None,
            "verdicts": verdicts,
        },
        "jobs": {"total": jobs_total, "analyzed": analyzed},
        "artifacts": {
            "resumes": db.query(Resume.id).filter(Resume.user_id == user_id).count(),
            "interview_sessions": db.query(InterviewSession.id).filter(InterviewSession.user_id == user_id).count(),
            "browser_runs": db.query(BrowserSession.id).filter(BrowserSession.user_id == user_id).count(),
        },
        "hired": hired,
    }


def skill_coverage(db: DbSession, user_id: int) -> dict:
    """Real overlap between the skills the tracked jobs ask for and the
    candidate's own profile skills. No invented percentages."""
    profile = _profile(db, user_id)
    own = {s.lower() for s in ((profile.skills or []) if profile else [])}
    rows = db.query(JDAnalysis.job_skills).filter(JDAnalysis.user_id == user_id).all()
    demand: dict[str, int] = {}
    for (skills,) in rows:
        for s in skills or []:
            if isinstance(s, str):
                demand[s.lower()] = demand.get(s.lower(), 0) + 1
    covered = sorted(k for k in demand if k in own)
    missing = sorted((k for k in demand if k not in own), key=lambda k: -demand[k])
    total_demand = len(demand)
    return {
        "source": "database",
        "profile_skills": sorted(own),
        "job_demand": [{"skill": k, "jobs": v} for k, v in sorted(demand.items(), key=lambda kv: -kv[1])[:20]],
        "covered": covered,
        "gaps": [{"skill": k, "jobs": demand[k]} for k in missing[:20]],
        "coverage_pct": round(100.0 * len(covered) / total_demand, 1) if total_demand else None,
        "analyzed_jobs": len(rows),
    }


def timeline(db: DbSession, user_id: int) -> list[dict]:
    """Recent real events, newest first — applications and automation runs."""
    events: list[dict] = []
    apps = db.query(Application).filter(Application.user_id == user_id).all()
    titles = {
        j.id: j.title
        for j in db.query(Job).filter(Job.id.in_({a.job_id for a in apps})).all()
    } if apps else {}
    for a in apps:
        if a.updated_at is not None:
            events.append({
                "ts": a.updated_at.isoformat(),
                "type": "application",
                "detail": f"{a.status}: {titles.get(a.job_id, 'job ' + str(a.job_id))}",
            })
    runs = db.query(BrowserSession).filter(BrowserSession.user_id == user_id).all()
    for r in runs:
        ts = r.finished_at or r.created_at
        if ts is not None:
            events.append({"ts": ts.isoformat(), "type": "browser", "detail": r.status})
    events.sort(key=lambda e: e["ts"], reverse=True)
    return events[:50]
