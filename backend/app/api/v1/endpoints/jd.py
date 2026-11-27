from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.models import User
from app.schemas.jd import JDAnalysisOut, MatchIn, MatchOut, MatchScoreOut
from app.services.auth.service import get_current_user
from app.services.jd import service

router = APIRouter(prefix="/jobs", tags=["jd"])


@router.get("/{job_id}/jd-analysis", response_model=JDAnalysisOut)
def get_jd_analysis(
    job_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    force: bool = Query(False),
):
    """Deterministic breakdown of what a JD actually asks for."""
    return service.analyze_job(db, user.id, job_id, force=force)


@router.post("/{job_id}/match", response_model=MatchOut)
def match(
    job_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    payload: MatchIn | None = None,
):
    """Score a job against the candidate's profile + optional resume, with
    per-criterion breakdown. Weights are configurable; results are
    deterministic and reproducible."""
    if payload is None:
        payload = MatchIn()
    return service.match_job(db, user.id, job_id, payload.resume_id, payload.weights)


@router.get("/{job_id}/match-history", response_model=list[MatchScoreOut])
def match_history(
    job_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    from app.models.jd import MatchScore

    return (
        db.query(MatchScore)
        .filter(MatchScore.user_id == user.id, MatchScore.job_id == job_id)
        .order_by(MatchScore.created_at.desc())
        .all()
    )
