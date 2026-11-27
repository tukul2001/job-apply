from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.models import User
from app.schemas.profile import CandidateProfileIn, CandidateProfileOut
from app.services.auth.service import get_current_user
from app.services.profiles import service as profile_service

router = APIRouter(prefix="/profiles", tags=["profiles"])


@router.get("", response_model=CandidateProfileOut | None)
def read_profile(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return profile_service.get_profile(db, user)


@router.put("", response_model=CandidateProfileOut)
def update_profile(
    payload: CandidateProfileIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return profile_service.upsert_profile(db, user, payload)
