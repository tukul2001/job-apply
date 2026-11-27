from sqlalchemy import Column, DateTime, ForeignKey, Integer, String
from sqlalchemy.sql import func

from app.core.database import Base


class AIProviderSetting(Base):
    """Per-provider configuration overrides stored locally (credentials stay in
    environment variables, never in the database).

    The DB only holds *non-secret* preferences: enabled state, model choice,
    and per-task routing.
    """
    __tablename__ = "ai_provider_settings"
    id = Column(Integer, primary_key=True, index=True)
    provider_name = Column(String, unique=True, index=True, nullable=False)
    enabled = Column(Integer, default=1)  # Boolean (SQLite-safe)
    preferred_model = Column(String, nullable=True)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())


class AITaskRouting(Base):
    """Which provider handles which LLMTask. Empty/absent => auto (registry order)."""
    __tablename__ = "ai_task_routing"
    id = Column(Integer, primary_key=True, index=True)
    task = Column(String, unique=True, nullable=False)  # LLMTask value
    provider_name = Column(String, nullable=True)  # None => auto
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
