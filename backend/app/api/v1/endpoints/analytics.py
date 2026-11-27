from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.models import User
from app.services.analytics import service
from app.services.auth.service import get_current_user

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get("/overview")
def overview(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Pipeline + match stats computed live from this user's rows.

    `source: database` states the guarantee: no synthetic or placeholder
    numbers. Ratios are null when they would be undefined (no applications)."""
    return service.overview(db, user.id)


@router.get("/skills")
def skills(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Skill demand across analysed jobs vs the candidate's real profile."""
    return service.skill_coverage(db, user.id)


@router.get("/timeline")
def timeline(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return service.timeline(db, user.id)
