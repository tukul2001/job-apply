from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.models import User
from app.schemas.interview import AnswerIn, CompleteIn, InterviewSessionIn, InterviewSessionOut
from app.services.auth.service import get_current_user
from app.services.interview import service

router = APIRouter(prefix="/interview", tags=["interview"])


@router.post("/sessions", response_model=InterviewSessionOut, status_code=201)
def create_session(
    payload: InterviewSessionIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Generate a practice session.

    With a job_id the questions come from that job's real extracted skills
    (technical from JD skills, behavioral from JD soft-skill signals); a
    freeform topic works without any job. No provider configured still
    produces usable, grounded questions (source='deterministic')."""
    return service.create_session(
        db, user.id, payload.job_id, payload.topic, payload.count, payload.use_llm
    )


@router.get("/sessions", response_model=list[InterviewSessionOut])
def list_sessions(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return service.list_sessions(db, user.id)


@router.get("/sessions/{session_id}", response_model=InterviewSessionOut)
def get_session(session_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return service.get_session(db, user.id, session_id)


@router.post("/sessions/{session_id}/answer/{question_id}", response_model=InterviewSessionOut)
def answer_question(
    session_id: int,
    question_id: int,
    payload: AnswerIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Record the candidate's own answer and return coaching feedback."""
    return service.answer_question(db, user.id, session_id, question_id, payload.answer, payload.use_llm)


@router.post("/sessions/{session_id}/complete", response_model=InterviewSessionOut)
def complete_session(
    session_id: int,
    payload: CompleteIn | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return service.complete_session(db, user.id, session_id, payload.score if payload else None)


@router.delete("/sessions/{session_id}", status_code=204)
def delete_session(session_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    service.delete_session(db, user.id, session_id)
