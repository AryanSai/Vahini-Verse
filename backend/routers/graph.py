from fastapi import APIRouter, HTTPException, Query
from backend.services.graph_service import get_constellation, get_universe

router = APIRouter(prefix="/api/graph", tags=["graph"])


@router.get("/universe")
def universe():
    """Macro 15-constellation graph with top shared concept hubs."""
    return get_universe()


@router.get("/constellations/{vahini_id}")
def constellation(
    vahini_id: str,
    concept_limit: int = Query(default=45, ge=5, le=150),
):
    """Zoomed-in constellation view for a single Vahini."""
    data = get_constellation(vahini_id=vahini_id, concept_limit=concept_limit)
    if data["vahini"] is None:
        raise HTTPException(status_code=404, detail=f"Vahini '{vahini_id}' not found")
    return data
