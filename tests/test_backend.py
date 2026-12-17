from unittest.mock import patch
from fastapi.testclient import TestClient
from backend.main import app
from backend.services.rag_service import (
    COMPACT_THRESHOLD_TURNS,
    KEEP_RECENT_TURNS,
    _extract_query_terms,
    _format_conversation_context,
    _merge_hybrid_results,
    ask_question,
)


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


def test_format_conversation_context_includes_summary_and_recent():
    ctx = _format_conversation_context(
        history=[
            {"role": "user", "content": "What is Prema?"},
            {"role": "assistant", "content": "Prema is selfless divine love."},
        ],
        compacted_summary="Discussed Dharma and Viveka earlier.",
    )
    assert "Earlier Conversation Summary:" in ctx
    assert "Discussed Dharma and Viveka earlier." in ctx
    assert "Seeker: What is Prema?" in ctx
    assert "Guide: Prema is selfless divine love." in ctx


def test_ask_question_compacts_history_after_10_rounds():
    long_history = []
    for i in range(COMPACT_THRESHOLD_TURNS // 2):
        long_history.append({"role": "user", "content": f"Question {i}"})
        long_history.append({"role": "assistant", "content": f"Answer {i}"})

    sample_chunk = {
        "chunk_id": "c1",
        "text": "Prema is selfless love.",
        "chunk_type": "prose",
        "page_start": 10,
        "page_end": 10,
        "section_title": "Section 1",
        "vahini_id": "prema_vahini",
        "vahini_name": "Prema Vahini",
        "primary_concept_ids": [],
        "score": 0.9,
    }

    with (
        patch("backend.services.rag_service._compact_history", return_value="Compacted 7 rounds.") as mock_compact,
        patch("backend.services.rag_service._contextualize_question", return_value="How does Prema grow?"),
        patch("backend.services.rag_service._vector_retrieve", return_value=[sample_chunk]),
        patch("backend.services.rag_service._find_seed_concepts", return_value=[]),
        patch("backend.services.rag_service._graph_expand_and_retrieve", return_value=([], [])),
        patch("backend.services.rag_service.LLMProvider.chat", return_value="Prema grows through service."),
    ):
        res = ask_question("How does it grow?", history=long_history, use_guardrails=False)

    mock_compact.assert_called_once()
    older_arg = mock_compact.call_args[0][1]
    assert len(older_arg) == COMPACT_THRESHOLD_TURNS - KEEP_RECENT_TURNS
    assert res["compacted"] is True
    assert res["compacted_summary"] == "Compacted 7 rounds."
    assert res["answer"] == "Prema grows through service."


def test_ask_stream_endpoint_emits_sse_events():
    fake_events = [
        {
            "type": "metadata",
            "citations": [],
            "highlighted_vahinis": ["prema_vahini"],
            "retrieval_mode": "hybrid_vector_graph",
            "compacted_summary": None,
            "compacted": False,
        },
        {"type": "delta", "delta": "Prema "},
        {"type": "delta", "delta": "is love."},
        {
            "type": "done",
            "answer": "Prema is love.",
            "citations": [],
            "highlighted_vahinis": ["prema_vahini"],
            "retrieval_mode": "hybrid_vector_graph",
            "guardrail_triggered": False,
            "guardrail_reason": None,
            "compacted_summary": None,
            "compacted": False,
        },
    ]
    client = TestClient(app)
    with patch("backend.routers.qa.ask_question_stream", return_value=iter(fake_events)):
        res = client.post("/api/ask/stream", json={"question": "What is Prema?"})

    assert res.status_code == 200
    assert "text/event-stream" in res.headers["content-type"]
    assert '"type": "metadata"' in res.text
    assert '"delta": "Prema "' in res.text
    assert '"type": "done"' in res.text


def test_rag_merge_hybrid_results_enforces_vahini_diversity():
    vec = [
        {"chunk_id": "v1_1", "vahini_id": "prema_vahini"},
        {"chunk_id": "v1_2", "vahini_id": "prema_vahini"},
        {"chunk_id": "v1_3", "vahini_id": "prema_vahini"},
        {"chunk_id": "v2_1", "vahini_id": "jnana_vahini"},
        {"chunk_id": "v3_1", "vahini_id": "dhyana_vahini"},
    ]
    merged = _merge_hybrid_results(vec, [], top_k=4, max_per_vahini=2)
    vahini_counts = {}
    for item in merged:
        vid = item["vahini_id"]
        vahini_counts[vid] = vahini_counts.get(vid, 0) + 1
    assert len(merged) == 4
    assert vahini_counts["prema_vahini"] == 2
    assert vahini_counts["jnana_vahini"] == 1
    assert vahini_counts["dhyana_vahini"] == 1
