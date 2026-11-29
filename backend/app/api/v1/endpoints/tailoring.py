from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.models.models import User
from app.schemas.career import CoverLetterIn, CoverLetterOut, TailorIn, TailoredResumeOut
from app.services.auth.service import get_current_user
from app.services.career import service as career_service

router = APIRouter(prefix="/resumes", tags=["tailoring"])


@router.post("/{resume_id}/tailor/{job_id}", response_model=TailoredResumeOut)
def tailor_resume(
    resume_id: int,
    job_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    payload: TailorIn | None = None,
    job_type: str = "job",
):
    """Generate a tailored resume version for a specific job. Grounded in the
    candidate's profile/resume only; LLM is optional and fenced against
    prompt injection.

    Args:
        job_type: "job" for regular Job table, "normalized" for NormalizedJob table
    """
    if payload is None:
        payload = TailorIn()
    version = career_service.tailor_resume(db, user.id, resume_id, job_id, payload.use_llm, job_type=job_type)
    out = TailoredResumeOut.model_validate(version)
    meta = version.content_json or {}
    out.source = meta.get("source", "deterministic")
    out.job_id = meta.get("job_id")
    return out


@router.post("/{resume_id}/cover-letter/{job_id}", response_model=CoverLetterOut)
def generate_cover_letter(
    resume_id: int,
    job_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    payload: CoverLetterIn | None = None,
    job_type: str = "job",
):
    """Generate a cover letter for a job. Grounded in candidate data only;
    LLM is optional and fenced.

    Args:
        job_type: "job" for regular Job table, "normalized" for NormalizedJob table
    """
    if payload is None:
        payload = CoverLetterIn()
    return career_service.generate_cover_letter(db, user.id, job_id, resume_id, payload.use_llm, job_type=job_type)


@router.get("/cover-letters", response_model=list[CoverLetterOut])
def list_cover_letters(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    job_id: int | None = Query(None),
):
    return career_service.list_cover_letters(db, user.id, job_id)


@router.get("/cover-letters/{letter_id}", response_model=CoverLetterOut)
def get_cover_letter(
    letter_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return career_service.get_cover_letter(db, user.id, letter_id)


@router.delete("/cover-letters/{letter_id}", status_code=204)
def delete_cover_letter(
    letter_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    career_service.delete_cover_letter(db, user.id, letter_id)
