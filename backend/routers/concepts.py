from typing import Optional
from fastapi import APIRouter, HTTPException, Query
from backend.services.graph_service import get_concept_paragraphs, search_concepts

router = APIRouter(prefix="/api/concepts", tags=["concepts"])


@router.get("/search")
def search(
    q: str = Query(..., min_length=1),
    limit: int = Query(default=20, ge=1, le=50),
):
    """Search Concepts by English or Sanskrit name."""
    return {"query": q, "results": search_concepts(query=q, limit=limit)}


@router.get("/{concept_id}/paragraphs")
def concept_paragraphs(
    concept_id: str,
    vahini_id: Optional[str] = Query(default=None),
    limit: int = Query(default=120, ge=1, le=300),
):
    """Fetch a Concept and all matching paragraphs grouped by Vahini."""
    data = get_concept_paragraphs(
        concept_id=concept_id, vahini_id=vahini_id, limit=limit
    )
    if data["concept"] is None:
        raise HTTPException(status_code=404, detail=f"Concept '{concept_id}' not found")
    return data
