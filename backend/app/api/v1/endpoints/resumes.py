from fastapi import APIRouter, Depends, File, Query, UploadFile
from fastapi.responses import PlainTextResponse
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.models import User
from app.schemas.resume import (
    ResumeOut,
    ResumeParsedOut,
    ResumeVersionCreate,
    ResumeVersionOut,
)
from app.services.auth.service import get_current_user
from app.services.resumes import service as resume_service

router = APIRouter(prefix="/resumes", tags=["resumes"])


@router.post("", response_model=ResumeOut, status_code=201)
def upload_resume(
    file: UploadFile = File(...),
    title: str | None = Query(default=None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return resume_service.upload_resume(db, user, file, title)


@router.get("", response_model=list[ResumeOut])
def list_resumes(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return resume_service.list_resumes(db, user)


@router.get("/{resume_id}", response_model=ResumeOut)
def get_resume(
    resume_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return resume_service.get_resume(db, user, resume_id)


@router.delete("/{resume_id}", status_code=204)
def delete_resume(
    resume_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    resume_service.delete_resume(db, user, resume_id)
    return None


@router.post("/{resume_id}/parse", response_model=ResumeParsedOut)
def parse_resume(
    resume_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    parsed = resume_service.parse_resume(db, user, resume_id)
    preview = (parsed.text or "")[:500]
    return ResumeParsedOut(
        text_preview=preview,
        sections=parsed.sections,
        skills=parsed.skills,
        parser=parsed.parser,
    )


@router.get("/{resume_id}/versions", response_model=list[ResumeVersionOut])
def list_versions(
    resume_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    versions = resume_service.list_versions(db, user, resume_id)
    return [
        ResumeVersionOut(
            id=v.id,
            version=v.version,
            note=v.note,
            content_preview=(v.content_text or "")[:200],
            created_at=v.created_at,
        )
        for v in versions
    ]


@router.post("/{resume_id}/versions", response_model=ResumeVersionOut, status_code=201)
def create_version(
    resume_id: int,
    payload: ResumeVersionCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    v = resume_service.create_version(db, user, resume_id, payload)
    return ResumeVersionOut(
        id=v.id,
        version=v.version,
        note=v.note,
        content_preview=(v.content_text or "")[:200],
        created_at=v.created_at,
    )


@router.get("/{resume_id}/export")
def export(
    resume_id: int,
    version: int | None = Query(default=None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    text = resume_service.export_text(db, user, resume_id, version)
    return PlainTextResponse(text)
