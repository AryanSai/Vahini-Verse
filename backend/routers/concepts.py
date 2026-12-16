from typing import Optional
from fastapi import APIRouter, HTTPException, Query
from backend.services.graph_service import (
    explain_concept_relation,
    get_concept_paragraphs,
    search_concepts,
)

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


@router.get("/{source_id}/relations/{target_id}")
def explain_relation(
    source_id: str,
    target_id: str,
    relation_type: str = Query(..., min_length=1),
):
    """Explain the relationship between two Concepts using evidence passages and an LLM."""
    data = explain_concept_relation(
        source_id=source_id,
        target_id=target_id,
        relation_type=relation_type,
    )
    if data is None:
        raise HTTPException(
            status_code=404,
            detail=f"Relation '{source_id} -[{relation_type}]-> {target_id}' not found",
        )
    return data
