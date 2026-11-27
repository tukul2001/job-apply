"""Resume service: upload, list, parse, version, export."""
from __future__ import annotations

from fastapi import HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.models import User
from app.models.resume import Resume, ResumeVersion
from app.schemas.resume import ResumeVersionCreate
from app.services import storage
from app.services.resumes import parser


def _max_bytes() -> int:
    return settings.MAX_UPLOAD_MB * 1024 * 1024


def upload_resume(
    db: Session, user: User, file: UploadFile, title: str | None = None
) -> Resume:
    data = file.file.read()
    if len(data) > _max_bytes():
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File exceeds {settings.MAX_UPLOAD_MB} MB limit",
        )
    if not data:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Empty file")

    rel_path, size = storage.safe_upload(user.id, data, file.filename)
    resume = Resume(
        user_id=user.id,
        title=title or (file.filename or "resume").rsplit(".", 1)[0],
        filename=file.filename or "resume",
        file_path=rel_path,
        file_size=size,
    )
    db.add(resume)
    db.commit()
    db.refresh(resume)

    # Parse immediately and cache the deterministic result (no LLM needed here).
    try:
        parsed = parser.parse_resume(data, file.filename or "resume.txt")
        resume.parsed_text = parsed.text
        resume.parsed_skills = parsed.skills
        db.commit()
    except ValueError:
        resume.parsed_text = None
        resume.parsed_skills = None
        db.commit()

    return resume


def get_resume(db: Session, user: User, resume_id: int) -> Resume:
    resume = (
        db.query(Resume).filter(Resume.id == resume_id, Resume.user_id == user.id).first()
    )
    if resume is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resume not found")
    return resume


def list_resumes(db: Session, user: User) -> list[Resume]:
    return db.query(Resume).filter(Resume.user_id == user.id).order_by(Resume.created_at).all()


def delete_resume(db: Session, user: User, resume_id: int) -> None:
    resume = get_resume(db, user, resume_id)
    storage.delete_file(user.id, resume.file_path)
    db.query(ResumeVersion).filter(ResumeVersion.resume_id == resume.id).delete()
    db.delete(resume)
    db.commit()


def parse_resume(db: Session, user: User, resume_id: int) -> parser.ParsedResume:
    resume = get_resume(db, user, resume_id)
    data = storage.read_file(user.id, resume.file_path)
    try:
        return parser.parse_resume(data, resume.filename)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, detail=str(exc))


def create_version(
    db: Session, user: User, resume_id: int, payload: ResumeVersionCreate
) -> ResumeVersion:
    resume = get_resume(db, user, resume_id)
    next_version = (
        db.query(ResumeVersion.version)
        .filter(ResumeVersion.resume_id == resume.id)
        .order_by(ResumeVersion.version.desc())
        .first()
    )
    version_num = (next_version[0] + 1) if next_version else 1
    version = ResumeVersion(
        resume_id=resume.id,
        version=version_num,
        content_text=payload.content_text,
        content_json=payload.content_json,
        note=payload.note,
    )
    db.add(version)
    db.commit()
    db.refresh(version)
    return version


def list_versions(db: Session, user: User, resume_id: int) -> list[ResumeVersion]:
    get_resume(db, user, resume_id)  # ownership check
    return (
        db.query(ResumeVersion)
        .filter(ResumeVersion.resume_id == resume_id)
        .order_by(ResumeVersion.version)
        .all()
    )


def export_text(db: Session, user: User, resume_id: int, version: int | None = None) -> str:
    resume = get_resume(db, user, resume_id)
    if version is not None:
        rv = (
            db.query(ResumeVersion)
            .filter(ResumeVersion.resume_id == resume.id, ResumeVersion.version == version)
            .first()
        )
        if rv is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Version not found")
        return rv.content_text or ""
    return resume.parsed_text or ""
