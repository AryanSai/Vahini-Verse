import json

from fastapi import APIRouter
from fastapi.responses import StreamingResponse
from backend.schemas import AskRequest
from backend.services.rag_service import ask_question, ask_question_stream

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


@router.post("/ask/stream")
def ask_stream(req: AskRequest):
    """Server-Sent Events (SSE) streaming Q&A endpoint."""
    def _event_stream():
        try:
            for event in ask_question_stream(
                question=req.question,
                vahini_filter=req.vahini_filter,
                top_k=req.top_k,
                history=[{"role": t.role, "content": t.content} for t in req.history],
                compacted_summary=req.compacted_summary,
            ):
                yield f"data: {json.dumps(event)}\n\n"
        except Exception as e:
            yield f"data: {json.dumps({'type': 'error', 'detail': str(e)})}\n\n"

    return StreamingResponse(
        _event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
