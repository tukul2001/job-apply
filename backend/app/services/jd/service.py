"""JD analysis + matching orchestration (DB-backed).

All numbers are deterministic and reproducible; the breakdown in each
MatchScore row explains exactly how every point was earned or lost.
"""
from __future__ import annotations
from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models.jd import JDAnalysis, MatchScore
from app.models.models import CandidateProfile, Job, User
from app.models.job_discovery import NormalizedJob
from app.models.resume import Resume
from app.services.jd.analysis import analyze_jd
from app.services.jd.matching import MatchContext, compute_match


def analyze_job(db: Session, user_id: int, job_id: int, force: bool = False, job_type: str = "job") -> JDAnalysis:
    """Analyze a job description and cache the analysis.

    Caches results per (user_id, job_id) so analysis is only done once.
    The result is deterministic and reproducible; same job always yields same analysis.

    Args:
        job_type: "job" for Job model (jobs table), "normalized" for NormalizedJob (normalized_jobs table)
    """
    if not force:
        existing = (
            db.query(JDAnalysis)
            .filter(JDAnalysis.user_id == user_id, JDAnalysis.job_id == job_id)
            .order_by(JDAnalysis.created_at.desc())
            .first()
        )
        if existing:
            return existing

    # Fetch job details for analysis
    if job_type == "normalized":
        job = db.get(NormalizedJob, job_id)
        if not job:
            raise HTTPException(status_code=404, detail="Job not found")
        description = job.description
        title = job.title
    else:
        job = db.get(Job, job_id)
        if not job:
            raise HTTPException(status_code=404, detail="Job not found")
        description = job.description
        title = job.title

    result = analyze_jd(description, title)
    row = JDAnalysis(
        user_id=user_id,
        job_id=job_id,
        job_skills=result["skills"],
        required_years=result["required_years"],
        seniority=result["seniority"],
        education_required=result["education_required"],
        education_mentioned=result["education_mentioned"],
        soft_skills=result["soft_skills"],
        source="deterministic",
        notes=f"education_mentioned={result['education_mentioned']}; method={result['method']}",
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


def match_job(
    db: Session,
    user_id: int,
    job_id: int,
    resume_id: int | None = None,
    weights: dict[str, float] | None = None,
) -> dict:
    job = _owned_job(db, user_id, job_id)

    # Fresh deterministic analysis (cheap and reproducible)
    analysis = analyze_job(db, user_id, job_id)

    profile = db.query(CandidateProfile).filter(CandidateProfile.user_id == user_id).first()
    resume = None
    if resume_id:
        resume = db.query(Resume).filter(Resume.id == resume_id, Resume.user_id == user_id).first()
        if resume is None:
            raise HTTPException(status_code=404, detail="Resume not found")

    ctx = MatchContext(
        job_skills=analysis.job_skills or [],
        job_required_years=analysis.required_years,
        job_seniority=analysis.seniority or "unknown",
        job_education=analysis.education_required,
        job_title=job.title or "",
        job_location=job.location or "",
        job_remote=job.remote,
        job_salary_present=bool(job.salary_range),
        resume_skills=(resume.parsed_skills or []) if resume else [],
        resume_experience_years=0.0,  # years live on the profile; resumes carry skills only
        profile_experience_years=profile.experience_years if profile else None,
        profile_location=profile.location_preference if profile else "",
        profile_remote_preference=bool(profile.remote_preference) if profile else False,
        profile_target_roles=(profile.target_roles or []) if profile else [],
        profile_education=profile.education_level if profile else None,
    )
    result = compute_match(ctx, weights)
    result["weights"] = {k: round(v, 1) for k, v in result["weights"].items()}

    row = MatchScore(
        user_id=user_id,
        job_id=job_id,
        resume_id=resume_id,
        score=result["score"],
        breakdown=result["breakdown"],
        weights=result["weights"],
        verdict=result["verdict"],
    )
    db.add(row)
    db.commit()
    db.refresh(row)

    out = {
        "job_id": job_id,
        "resume_id": resume_id,
        "score": row.score,
        "breakdown": row.breakdown,
        "weights": row.weights,
        "verdict": row.verdict,
        "jd_skills": analysis.job_skills or [],
        "jd_required_years": analysis.required_years,
        "jd_seniority": analysis.seniority,
    }
    return out


def _owned_job(db: Session, user_id: int, job_id: int) -> Job:
    job = db.get(Job, job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return job