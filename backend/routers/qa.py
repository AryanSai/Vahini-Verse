from fastapi import APIRouter
from backend.schemas import AskRequest
from backend.services.rag_service import ask_question

router = APIRouter(prefix="/api", tags=["qa"])


@router.post("/ask")
def ask(req: AskRequest):
    """Hybrid Graph + Vector RAG Q&A grounded in the Vahinis with multi-turn context."""
    return ask_question(
        question=req.question,
        vahini_filter=req.vahini_filter,
        top_k=req.top_k,
        history=[{"role": t.role, "content": t.content} for t in req.history],
        compacted_summary=req.compacted_summary,
    )
