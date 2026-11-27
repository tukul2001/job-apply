from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class AskIn(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    use_llm: bool = True


class AssistantMessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    role: str
    content: str
    grounded_in: dict | None = None
    source: str | None = None
    created_at: datetime | None = None
