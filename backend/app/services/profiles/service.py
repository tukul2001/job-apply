"""Candidate profile service (upsert semantics: one profile per user)."""
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.models import CandidateProfile, User
from app.schemas.profile import CandidateProfileIn, CandidateProfileOut


def get_profile(db: Session, user: User) -> CandidateProfile | None:
    return db.query(CandidateProfile).filter(CandidateProfile.user_id == user.id).first()


def upsert_profile(db: Session, user: User, payload: CandidateProfileIn) -> CandidateProfile:
    profile = get_profile(db, user)
    if profile is None:
        profile = CandidateProfile(user_id=user.id)
        db.add(profile)
    for field in (
        "summary",
        "skills",
        "experience_years",
        "education_level",
        "location_preference",
        "remote_preference",
        "target_roles",
    ):
        value = getattr(payload, field)
        if value is not None:
            setattr(profile, field, value)
    db.commit()
    db.refresh(profile)
    return profile


def require_profile(db: Session, user: User) -> CandidateProfile:
    profile = get_profile(db, user)
    if profile is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No candidate profile yet. Create one first.",
        )
    return profile
