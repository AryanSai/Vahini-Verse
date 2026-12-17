from unittest.mock import MagicMock, patch
from pydantic import BaseModel

from evaluation.deepeval_adapter import GroqDeepEvalLLM
from evaluation.evaluate_kg import (
    _measure_metric,
    evaluate_rag_benchmark,
    load_rag_benchmark,
)


class _DummySchema(BaseModel):
    score: int


def test_groq_deepeval_adapter_routes_plain_and_structured():
    mock_provider = MagicMock()
    mock_provider.model = "openai/gpt-oss-120b"
    mock_provider.chat.return_value = "plain response"
    mock_provider.chat_structured.return_value = _DummySchema(score=5)

    adapter = GroqDeepEvalLLM(provider=mock_provider, min_interval_s=0.0)

    assert adapter.get_model_name() == "groq/openai/gpt-oss-120b"
    assert adapter.supports_structured_outputs() is True
    assert adapter.generate("hello") == "plain response"
    res = adapter.generate("score this", schema=_DummySchema)
    assert isinstance(res, _DummySchema)
    assert res.score == 5


def test_load_rag_benchmark_filters_and_limits():
    all_items = load_rag_benchmark()
    assert len(all_items) == 30
    categories = {it["category"] for it in all_items}
    assert {"single_vahini", "cross_vahini", "sanskrit_concept", "person_deity", "metaphor", "scripture_commentary", "qa_dialogue", "practical_sadhana"} <= categories

    cross = load_rag_benchmark(category="cross_vahini")
    assert len(cross) >= 2
    assert all(it["category"] == "cross_vahini" for it in cross)

    limited = load_rag_benchmark(limit=2)
    assert len(limited) == 2


def test_measure_metric_handles_success_and_error():
    ok_metric = MagicMock()
    ok_metric.name = "MockMetric"
    ok_metric.measure.return_value = 0.9
    ok_metric.is_successful.return_value = True
    ok_metric.reason = "Well grounded"

    tc = MagicMock()
    res = _measure_metric(ok_metric, tc)
    assert res == {"score": 0.9, "passed": True, "reason": "Well grounded"}

    bad_metric = MagicMock()
    bad_metric.name = "BrokenMetric"
    bad_metric.measure.side_effect = RuntimeError("rate limit")
    err_res = _measure_metric(bad_metric, tc)
    assert err_res["score"] is None
    assert err_res["passed"] is False
    assert "rate limit" in err_res["reason"]


@patch("evaluation.evaluate_kg._build_rag_metrics")
@patch("evaluation.evaluate_kg.Neo4jManager.execute_read")
@patch("evaluation.evaluate_kg.ask_question")
def test_evaluate_rag_benchmark_aggregates_deepeval_triad(
    mock_ask, mock_neo4j, mock_build_metrics
):
    mock_ask.return_value = {
        "answer": "Divine Love (Prema) is the nature of God [Prema Vahini, Section 1, p. 1].",
        "retrieval_mode": "hybrid_vector_graph",
        "highlighted_vahinis": ["prema_vahini", "dhyana_vahini"],
        "citations": [
            {
                "chunk_id": "prema_vahini_chunk_0001",
                "vahini_id": "prema_vahini",
                "vahini_name": "Prema Vahini",
                "section_title": "Section 1",
                "page_start": 1,
                "snippet": "Love is the nature of the Lord.",
            }
        ],
    }
    mock_neo4j.return_value = [
        {"id": "prema_vahini_chunk_0001", "text": "Love is the nature of the Lord."}
    ]

    fake_metric = MagicMock()
    fake_metric.name = "Faithfulness"
    fake_metric.threshold = 0.8
    fake_metric.measure.return_value = 0.95
    fake_metric.is_successful.return_value = True
    fake_metric.reason = "Strictly grounded"

    mock_build_metrics.return_value = {
        "faithfulness": fake_metric,
        "answer_relevancy": fake_metric,
        "contextual_relevancy": fake_metric,
    }

    judge_llm = MagicMock()
    report = evaluate_rag_benchmark(judge_llm=judge_llm, limit=2)

    assert report["questions"] == 2
    assert report["vahini_hit_rate_pct"] == 100.0
    assert report["avg_faithfulness"] == 0.95
    assert report["faithfulness_pass_rate_pct"] == 100.0
    assert report["passed"] is True
