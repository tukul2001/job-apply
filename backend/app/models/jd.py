from sqlalchemy import Column, Integer, String, DateTime, Float, ForeignKey, JSON
from sqlalchemy.sql import func
from app.core.database import Base


class JDAnalysis(Base):
    __tablename__ = "jd_analyses"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    job_id = Column(Integer, ForeignKey("jobs.id"), index=True, nullable=False)
    job_skills = Column(JSON)          # list[str] extracted skills
    required_years = Column(Float)     # parsed experience requirement (null = none)
    seniority = Column(String)         # junior / mid / senior / lead / unknown
    education_required = Column(String, nullable=True)  # bachelor / master / phd
    education_mentioned = Column(String, nullable=True)
    soft_skills = Column(JSON)         # list[str]
    source = Column(String, default="deterministic")  # deterministic | llm:<provider>
    notes = Column(String)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class MatchScore(Base):
    __tablename__ = "match_scores"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    job_id = Column(Integer, ForeignKey("jobs.id"), index=True, nullable=False)
    resume_id = Column(Integer, ForeignKey("resumes.id"), index=True, nullable=True)
    score = Column(Float, nullable=False)          # 0..100
    breakdown = Column(JSON, nullable=False)        # per-criterion 0..1 scores
    weights = Column(JSON, nullable=False)          # weights actually used
    verdict = Column(String)                        # strong_match / likely_match / weak_match
    created_at = Column(DateTime(timezone=True), server_default=func.now())
