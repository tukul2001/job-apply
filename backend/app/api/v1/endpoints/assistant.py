from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.models import User
from app.schemas.assistant import AskIn, AssistantMessageOut
from app.services.ai.service import ai_service
from app.services.assistant import service
from app.services.auth.service import get_current_user

router = APIRouter(prefix="/assistant", tags=["assistant"])


@router.post("/ask", response_model=AssistantMessageOut)
def ask(
    payload: AskIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Ask the career assistant.

    The reply is grounded in this user's real rows only (profile, resumes,
    jobs, matches, applications, sessions) — counts shown are actual DB
    counts. `grounded_in` reports which data the answer used; `source`
    reports whether an LLM was involved or the reply is deterministic."""
    _, asst = service.ask(db, user.id, payload.message, payload.use_llm)
    return asst


@router.get("/history", response_model=list[AssistantMessageOut])
def history(
    limit: int = 50,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return service.history(db, user.id, limit=min(max(limit, 1), 200))


@router.delete("/history", status_code=204)
def clear_history(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    service.clear_history(db, user.id)


@router.get("/status")
def assistant_status(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """What the assistant can see right now, without asking a question."""
    ground, grounded = service.digest(db, user.id)
    return {
        "ai_available": ai_service.is_available(),
        "grounded_in": grounded,
        "digest": ground,
    }
