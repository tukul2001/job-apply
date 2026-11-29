"""Resume tailoring + cover letters.

Grounding rule (enforced in code, not just prompt):
- Tailoring may only re-emphasize facts from the user's own profile/resume.
- A deterministic fallback builds the tailored resume from parsed skills +
  profile, in the JD's priority order. No invented experience, employers,
  or credentials.
- The LLM path is fenced: JD text and resume text enter as `untrusted_content`,
  and the system prompt instructs the model to never fabricate.
"""
from __future__ import annotations

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models.career import CoverLetter
from app.models.jd import JDAnalysis
from app.models.models import CandidateProfile, Job, User
from app.models.resume import Resume, ResumeVersion
from app.models.job_discovery import NormalizedJob
from app.services.ai.llm import LLMTask
from app.services.ai.service import ai_service


def _jd_context(db: Session, user_id: int, job_id: int, job_type: str = "normalized") -> dict:
    analysis = (
        db.query(JDAnalysis)
        .filter(JDAnalysis.user_id == user_id, JDAnalysis.job_id == job_id)
        .order_by(JDAnalysis.created_at.desc())
        .first()
    )
    from app.services.jd.service import analyze_job

    if analysis is None:
        analysis = analyze_job(db, user_id, job_id, job_type=job_type)
    return {
        "skills": analysis.job_skills or [],
        "years": analysis.required_years,
        "seniority": analysis.seniority,
    }


def _user_facts(db: Session, user_id: int, resume: Resume | None) -> dict:
    profile = db.query(CandidateProfile).filter(CandidateProfile.user_id == user_id).first()
    skills = list(resume.parsed_skills or []) if resume else []
    if profile:
        for s in profile.skills or []:
            if s not in skills:
                skills.append(s)
    return {
        "name": user_facts_name(user_id, db),
        "skills": skills,
        "years": profile.experience_years if profile else None,
        "location": profile.location_preference if profile else None,
        "target_roles": (profile.target_roles or []) if profile else [],
    }


def user_facts_name(user_id: int, db: Session) -> str:
    user = db.get(User, user_id)
    if user is None:
        return "Candidate"
    return user.full_name or user.email.split("@")[0]


# ---------- Deterministic fallback builders ----------

def _deterministic_tailored_resume(facts: dict, jd: dict, resume_text: str | None) -> str:
    """Reorder the user's own content around what the JD asks for."""
    jd_skills_lower = {s.lower() for s in jd["skills"]}
    ranked = [s for s in facts["skills"] if s.lower() in jd_skills_lower]
    rest = [s for s in facts["skills"] if s.lower() not in jd_skills_lower]

    lines = ["TAILORED RESUME"]
    if facts.get("name"):
        lines.append(facts["name"])
    lines.append("")
    lines.append("## Skills (matched to this role first)")
    lines.append("\n".join(f"- {s}" for s in (ranked + rest)))
    if facts.get("years") is not None:
        lines += ["", f"## Experience: {facts['years']:g} years total"]
    if facts.get("target_roles"):
        lines += ["", "## Target Roles", "\n".join(f"- {r}" for r in facts["target_roles"])]
    if resume_text and resume_text.strip():
        lines += ["", "## Original Resume (unchanged)", resume_text.strip()]
    lines += [
        "",
        "NOTE: Sections above are grounded in your profile/resume data only. "
        "No employers, projects, or credentials were added.",
    ]
    return "\n".join(lines)


def _deterministic_cover_letter(job: NormalizedJob | Job, jd: dict, facts: dict) -> str:
    skills = ", ".join(facts["skills"][:8]) or "relevant skills"
    company_name = job.company_name if hasattr(job, 'company_name') else job.company
    opening = (
        f"Dear {company_name} hiring team," if company_name else "Dear Hiring Team,"
    )
    years_line = f" With {facts['years']:g} years of experience" if facts.get("years") else ""
    loc = facts.get("location")
    loc_line = f" Based in {loc}." if loc else ""
    return (
        f"{opening}\n\n"
        f"I am writing to apply for the {job.title} role{years_line}."
        f"{loc_line}\n\n"
        f"My background aligns with the key requirements of this role. "
        f"Relevant skills from my profile: {skills}. "
        f"This cover letter is generated from verified profile data only; "
        f"I have not claimed any experience or credential I do not have.\n\n"
        f"Thank you for your time.\n"
        f"{facts.get('name') or 'Sincerely'}"
    )


# ---------- LLM prompts (fenced) ----------

_TAILOR_SYSTEM = (
    "You are a resume editor. Reorder and re-emphasize the candidate's OWN "
    "content for the target role. HARD RULE: never invent employers, projects, "
    "metrics, credentials, or experience. You may only reword, reorder, or "
    "drop content already present. If data is missing, say so plainly instead "
    "of filling it in. Output plain text."
)

_COVER_SYSTEM = (
    "You are a career writer. Draft a concise, professional cover letter using "
    "ONLY facts given in the candidate data. Never fabricate achievements, "
    "metrics, or claims. Keep it under 300 words. Output plain text."
)


def tailor_resume(
    db: Session,
    user_id: int,
    resume_id: int,
    job_id: int,
    use_llm: bool = True,
    job_type: str = "normalized",
) -> ResumeVersion:
    resume = db.query(Resume).filter(Resume.id == resume_id, Resume.user_id == user_id).first()
    if resume is None:
        raise HTTPException(status_code=404, detail="Resume not found")

    # Try to get job based on job_type
    if job_type == "normalized":
        job = db.get(NormalizedJob, job_id)
    else:
        job = db.get(Job, job_id)

    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")

    # Validate job ownership: user's own jobs or system-shared (user_id IS NULL)
    if hasattr(job, 'user_id') and job.user_id is not None and job.user_id != user_id:
        raise HTTPException(status_code=404, detail="Job not found")

    jd = _jd_context(db, user_id, job_id, job_type=job_type)
    facts = _user_facts(db, user_id, resume)

    deterministic = lambda: _deterministic_tailored_resume(facts, jd, resume.parsed_text)

    content = None
    source = "deterministic"
    if use_llm:
        company_name = job.company_name if hasattr(job, 'company_name') else job.company
        prompt = (
            f"Tailor the candidate's resume for: {job.title} at {company_name or 'company'}. "
            f"JD requirements: {', '.join(jd['skills']) or 'none detected'}. "
            "Use only the fenced candidate content below; keep every fact grounded."
        )
        result = ai_service.run(
            LLMTask.RESUME_TAILORING,
            prompt=prompt,
            system=_TAILOR_SYSTEM,
            untrusted_content=[resume.parsed_text or "", job.description or ""],
            fallback=deterministic,
        )
        content = result.value
        source = result.source

    if content is None:
        content, source = deterministic(), "deterministic"

    return _store_tailored_version(db, user_id, resume, job, content, source)


def _store_tailored_version(
    db: Session, user_id: int, resume: Resume, job: NormalizedJob | Job, content: str, source: str
) -> ResumeVersion:
    next_version = (
        db.query(ResumeVersion.version)
        .filter(ResumeVersion.resume_id == resume.id)
        .order_by(ResumeVersion.version.desc())
        .first()
    )
    version_num = next_version[0] + 1 if next_version else 1

    # Handle both job types for company name
    company_name = job.company_name if hasattr(job, 'company_name') else job.company

    version = ResumeVersion(
        resume_id=resume.id,
        version=version_num,
        content_text=content,
        content_json={"job_id": job.id, "source": source},
        note=f"Tailored for {job.title} at {company_name or 'company'} ({source})",
    )
    db.add(version)
    db.commit()
    db.refresh(version)
    return version


def generate_cover_letter(
    db: Session,
    user_id: int,
    job_id: int,
    resume_id: int | None = None,
    use_llm: bool = True,
    job_type: str = "normalized",
) -> CoverLetter:
    # Try to get job based on job_type
    if job_type == "normalized":
        job = db.get(NormalizedJob, job_id)
    else:
        job = db.get(Job, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")

    # Validate job ownership: user's own jobs or system-shared (user_id IS NULL)
    if hasattr(job, 'user_id') and job.user_id is not None and job.user_id != user_id:
        raise HTTPException(status_code=404, detail="Job not found")

    resume = None
    if resume_id:
        resume = db.query(Resume).filter(Resume.id == resume_id, Resume.user_id == user_id).first()
        if resume is None:
            raise HTTPException(status_code=404, detail="Resume not found")

    jd = _jd_context(db, user_id, job_id, job_type=job_type)
    facts = _user_facts(db, user_id, resume)

    deterministic = lambda: _deterministic_cover_letter(job, jd, facts)

    body = None
    source = "deterministic"
    if use_llm:
        candidate_blob = resume.parsed_text if resume else ""
        company_name = job.company_name if hasattr(job, 'company_name') else job.company
        location = job.location if hasattr(job, 'location') else None
        description = job.description if hasattr(job, 'description') else None
        prompt = (
            f"Write a cover letter for: {job.title} at {company_name or 'company'} "
            f"in {location or 'remote'}. JD highlights: {', '.join(jd['skills']) or 'none'}. "
            "Use only the fenced candidate content below; keep every claim grounded."
        )
        result = ai_service.run(
            LLMTask.COVER_LETTER,
            prompt=prompt,
            system=_COVER_SYSTEM,
            untrusted_content=[candidate_blob, description or ""],
            fallback=deterministic,
        )
        body = result.value
        source = result.source

    if body is None:
        body, source = deterministic(), "deterministic"

    letter = CoverLetter(
        user_id=user_id,
        job_id=job.id,
        resume_id=resume_id,
        body=body,
        source=source,
    )
    db.add(letter)
    db.commit()
    db.refresh(letter)
    return letter


def get_cover_letter(db: Session, user_id: int, letter_id: int) -> CoverLetter:
    letter = db.query(CoverLetter).filter(CoverLetter.id == letter_id, CoverLetter.user_id == user_id).first()
    if letter is None:
        raise HTTPException(status_code=404, detail="Cover letter not found")
    return letter


def list_cover_letters(db: Session, user_id: int, job_id: int | None = None) -> list[CoverLetter]:
    q = db.query(CoverLetter).filter(CoverLetter.user_id == user_id)
    if job_id:
        q = q.filter(CoverLetter.job_id == job_id)
    return q.order_by(CoverLetter.created_at.desc()).all()


def delete_cover_letter(db: Session, user_id: int, letter_id: int) -> None:
    letter = get_cover_letter(db, user_id, letter_id)
    db.delete(letter)
    db.commit()
