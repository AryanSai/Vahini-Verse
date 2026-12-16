from typing import List, Literal, Optional
from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    status: str


class ChatTurn(BaseModel):
    role: Literal["user", "assistant"]
    content: str


class AskRequest(BaseModel):
    question: str
    vahini_filter: Optional[List[str]] = None
    top_k: int = 8
    history: List[ChatTurn] = Field(default_factory=list)
    compacted_summary: Optional[str] = None
