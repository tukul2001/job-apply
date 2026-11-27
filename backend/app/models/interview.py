from sqlalchemy import Column, DateTime, Float, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.sql import func

from app.core.database import Base


class InterviewSession(Base):
    """Interview-prep practice session for one job (or a general topic).

    `questions` is a list of {id, question, focus, suggested_answer_outline?,
    user_answer?, feedback?} — answer coaching is optional and always
    grounded in the candidate's own facts when the LLM is unavailable.
    """

    __tablename__ = "interview_sessions"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    job_id = Column(Integer, ForeignKey("jobs.id"), index=True, nullable=True)
    topic = Column(String, nullable=True)  # freeform topic when no job given
    # technical | behavioral | mixed
    mode = Column(String, default="mixed")
    # [{id, question, focus, user_answer, feedback}]
    questions = Column(JSON, default=list)
    source = Column(String, default="deterministic")  # deterministic | llm:<provider>
    summary = Column(Text, nullable=True)  # prep plan / debrief
    score = Column(Float, nullable=True)  # self-assessed readiness 0..100
    status = Column(String, default="ACTIVE")  # ACTIVE | COMPLETED | ABANDONED
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())


class AssistantMessage(Base):
    """AI career assistant chat, per user thread. The assistant answers ONLY
    from data the platform actually holds (profile, resumes, jobs, matches,
    applications) plus general career guidance — never fake statistics."""

    __tablename__ = "assistant_messages"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    role = Column(String, nullable=False)  # user | assistant
    content = Column(Text, nullable=False)
    # grounding digest attached to assistant replies (what data was used)
    grounded_in = Column(JSON, nullable=True)
    source = Column(String, nullable=True)  # deterministic | llm:<provider>
    created_at = Column(DateTime(timezone=True), server_default=func.now())
