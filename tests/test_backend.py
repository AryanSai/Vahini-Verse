from fastapi.testclient import TestClient
from backend.main import app
from backend.services.rag_service import _extract_query_terms, _merge_hybrid_results


def test_health_endpoint():
    client = TestClient(app)
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json() == {"status": "ok"}


def test_rag_query_term_extraction_filters_stopwords():
    terms = _extract_query_terms("What does Sathya Sai Baba teach about Karma and Prema in the Vahinis?")
    assert "karma" in terms
    assert "prema" in terms
    assert "what" not in terms
    assert "baba" not in terms
    assert "vahinis" not in terms


def test_rag_merge_hybrid_results_boosts_overlap():
    vec = [
        {"chunk_id": "c1", "text": "a", "vahini_id": "v1", "vahini_name": "V1", "section_title": "S1", "page_start": 1, "page_end": 1},
        {"chunk_id": "c2", "text": "b", "vahini_id": "v2", "vahini_name": "V2", "section_title": "S2", "page_start": 2, "page_end": 2},
    ]
    graph = [
        {"chunk_id": "c2", "text": "b", "vahini_id": "v2", "vahini_name": "V2", "section_title": "S2", "page_start": 2, "page_end": 2},
        {"chunk_id": "c3", "text": "c", "vahini_id": "v3", "vahini_name": "V3", "section_title": "S3", "page_start": 3, "page_end": 3},
    ]
    merged = _merge_hybrid_results(vec, graph, top_k=3)
    assert [m["chunk_id"] for m in merged][0] == "c2"
    assert len(merged) == 3
