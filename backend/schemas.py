from typing import List, Optional
from pydantic import BaseModel


class HealthResponse(BaseModel):
    status: str


class AskRequest(BaseModel):
    question: str
    vahini_filter: Optional[List[str]] = None
    top_k: int = 8
