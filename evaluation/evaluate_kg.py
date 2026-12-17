"""
Comprehensive 3-Layer Evaluation Suite for VahiniVerse Knowledge Graph & Hybrid RAG.

Powered by DeepEval (GEval + RAG Triad: Faithfulness, Answer Relevancy, Contextual Relevancy)
backed by GroqDeepEvalLLM (no OpenAI API key required).

Layer 1: Graph Structural Health (Neo4j node/edge stats, fragmentation, noise, stale nodes)
Layer 2: KG Extraction Quality via DeepEval GEval (stratified sample across Vahinis)
Layer 3: End-to-End Hybrid Graph-RAG Triad via DeepEval + Vahini Hit Rate & Latency

Usage:
    .venv/bin/python -m evaluation.evaluate_kg --layers 1 2 3 --sample-chunks 15
    .venv/bin/python -m evaluation.evaluate_kg --layers 1 3 --rag-limit 4
"""

import argparse
import json
import logging
import os
import random
import statistics
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

os.environ.setdefault("DEEPEVAL_TELEMETRY_OPT_OUT", "YES")

from deepeval.metrics import (
    AnswerRelevancyMetric,
    ContextualRelevancyMetric,
    FaithfulnessMetric,
    GEval,
)
from deepeval.models import DeepEvalBaseLLM
from deepeval.test_case import LLMTestCase, SingleTurnParams

from backend.services.rag_service import ask_question
from evaluation.deepeval_adapter import GeminiDeepEvalLLM, GroqDeepEvalLLM
from ingestion.config import ARTIFACTS_DIR, CHUNKS_DIR, EXTRACTED_DIR, VAHINI_SPECS
from ingestion.entity_extractor import ChunkExtractionRecord
from ingestion.schemas import Chunk
from providers.neo4j_manager import Neo4jManager

logging.basicConfig(level=logging.INFO, format="%(levelname)s | %(message)s")
logger = logging.getLogger(__name__)

BENCHMARK_PATH = Path(__file__).resolve().parent / "rag_benchmark.json"


# ---------------------------------------------------------------------------
# Layer 1: Graph Structural Health
# ---------------------------------------------------------------------------

def evaluate_graph_structure() -> Dict[str, Any]:
    counts = Neo4jManager.execute_read(
        """
        MATCH (v:Vahini) WITH count(v) AS vahinis
        MATCH (s:Section) WITH vahinis, count(s) AS sections
        MATCH (c:Chunk) WITH vahinis, sections, count(c) AS chunks
        MATCH (k:Concept) WITH vahinis, sections, chunks, count(k) AS concepts
        MATCH (p:PersonOrDeity) WITH vahinis, sections, chunks, concepts, count(p) AS persons
        MATCH (sc:Scripture) WITH vahinis, sections, chunks, concepts, persons, count(sc) AS scriptures
        MATCH (m:Metaphor) WITH vahinis, sections, chunks, concepts, persons, scriptures, count(m) AS metaphors
        MATCH ()-[r:RELATED_TO]->() WITH vahinis, sections, chunks, concepts, persons, scriptures, metaphors, count(r) AS related_edges
        MATCH ()-[mn:MENTIONS]->(:Concept)
        RETURN vahinis, sections, chunks, concepts, persons, scriptures, metaphors, related_edges, count(mn) AS mention_edges
        """
    )[0]

    singleton_row = Neo4jManager.execute_read(
        """
        MATCH (k:Concept)
        OPTIONAL MATCH (c:Chunk)-[:MENTIONS]->(k)
        WITH k, count(DISTINCT c) AS chunk_deg
        RETURN count(CASE WHEN chunk_deg = 0 THEN 1 END) AS zero_chunk_concepts,
               count(CASE WHEN chunk_deg = 1 THEN 1 END) AS singleton_concepts,
               count(CASE WHEN chunk_deg >= 5 THEN 1 END) AS core_concepts_5plus
        """
    )[0]

    rel_deg_row = Neo4jManager.execute_read(
        """
        MATCH (k:Concept)
        OPTIONAL MATCH (k)-[r:RELATED_TO]-()
        WITH k, count(r) AS rel_deg
        RETURN count(CASE WHEN rel_deg = 0 THEN 1 END) AS isolated_from_relations,
               count(CASE WHEN rel_deg >= 1 THEN 1 END) AS connected_in_relations
        """
    )[0]

    bridge_row = Neo4jManager.execute_read(
        """
        MATCH (k:Concept)<-[:MENTIONS]-(:Chunk)-[:IN_SECTION]->(:Section)-[:PART_OF]->(v:Vahini)
        WITH k, count(DISTINCT v) AS v_count
        RETURN count(CASE WHEN v_count >= 3 THEN 1 END) AS cross_vahini_3plus,
               count(CASE WHEN v_count >= 10 THEN 1 END) AS universal_10plus
        """
    )[0]

    cc_path = ARTIFACTS_DIR / "canonical_concepts.json"
    canonical_count = 0
    stale_in_neo4j = 0
    if cc_path.exists():
        cc = json.loads(cc_path.read_text(encoding="utf-8"))["concepts"]
        canonical_count = len(cc)
        neo4j_ids = {
            r["id"] for r in Neo4jManager.execute_read("MATCH (k:Concept) RETURN k.id AS id")
        }
        stale_in_neo4j = len(neo4j_ids - set(cc.keys()))

    noisy_samples = Neo4jManager.execute_read(
        """
        MATCH (k:Concept)
        WHERE size(split(k.canonical_name, ' ')) > 5
           OR k.canonical_name CONTAINS '- '
           OR size(k.canonical_name) <= 2
        RETURN k.id AS id, k.canonical_name AS name
        LIMIT 15
        """
    )

    total_concepts = max(counts["concepts"], 1)
    passed = (
        counts["vahinis"] == 15
        and counts["chunks"] >= 3000
        and stale_in_neo4j == 0
    )
    return {
        "passed": passed,
        "node_and_edge_counts": counts,
        "canonical_json_concepts": canonical_count,
        "stale_concepts_in_neo4j": stale_in_neo4j,
        "singleton_concepts": singleton_row["singleton_concepts"],
        "singleton_rate_pct": round(100.0 * singleton_row["singleton_concepts"] / total_concepts, 1),
        "zero_chunk_concepts": singleton_row["zero_chunk_concepts"],
        "core_concepts_5plus": singleton_row["core_concepts_5plus"],
        "isolated_from_relations": rel_deg_row["isolated_from_relations"],
        "connected_in_relations": rel_deg_row["connected_in_relations"],
        "cross_vahini_3plus": bridge_row["cross_vahini_3plus"],
        "universal_10plus": bridge_row["universal_10plus"],
        "noisy_concept_samples": noisy_samples,
    }


# ---------------------------------------------------------------------------
# Layer 2: KG Extraction Quality via DeepEval GEval
# ---------------------------------------------------------------------------

def _build_extraction_metrics(judge_llm: DeepEvalBaseLLM) -> Dict[str, GEval]:
    return {
        "entity_precision": GEval(
            name="KG Entity Precision",
            criteria=(
                "Evaluate whether every extracted concept, practice, person/deity, scripture, "
                "and metaphor in ACTUAL_OUTPUT is accurately grounded in the spiritual passage "
                "in INPUT, without clause fragments, hallucinations, or generic noise."
            ),
            evaluation_steps=[
                "Compare every entity in ACTUAL_OUTPUT against the passage text in INPUT.",
                "Penalize noisy sentence fragments, non-existent entities, or misclassified terms.",
                "Reward clean, faithful spiritual concepts, practices, and proper nouns.",
            ],
            evaluation_params=[SingleTurnParams.INPUT, SingleTurnParams.ACTUAL_OUTPUT],
            model=judge_llm,
            threshold=0.7,
            async_mode=False,
        ),
        "entity_recall": GEval(
            name="KG Entity Recall",
            criteria=(
                "Evaluate whether ACTUAL_OUTPUT captures all central spiritual concepts, "
                "practices, deities/people, scriptures, and metaphors present in INPUT."
            ),
            evaluation_steps=[
                "Identify the key spiritual concepts, practices, and named entities in INPUT.",
                "Check how completely ACTUAL_OUTPUT captures them as primary/passing concepts or entities.",
                "Penalize omitted central teachings while ignoring trivial stop-phrases.",
            ],
            evaluation_params=[SingleTurnParams.INPUT, SingleTurnParams.ACTUAL_OUTPUT],
            model=judge_llm,
            threshold=0.6,
            async_mode=False,
        ),
        "relation_accuracy": GEval(
            name="KG Relation Accuracy",
            criteria=(
                "Evaluate whether the extracted semantic relations (subject -[RELATION]-> target) "
                "in ACTUAL_OUTPUT are explicitly supported by INPUT with the correct direction and type."
            ),
            evaluation_steps=[
                "Inspect each relation triple in ACTUAL_OUTPUT against the passage in INPUT.",
                "Verify both directionality (subject -> target) and relation label accuracy.",
                "If no relations are extracted and none are clearly stated in INPUT, score high.",
            ],
            evaluation_params=[SingleTurnParams.INPUT, SingleTurnParams.ACTUAL_OUTPUT],
            model=judge_llm,
            threshold=0.65,
            async_mode=False,
        ),
    }


def _measure_metric(metric: Any, test_case: LLMTestCase) -> Dict[str, Any]:
    try:
        if hasattr(metric, "error"):
            metric.error = None
        score = float(metric.measure(test_case))
        threshold = getattr(metric, "threshold", 0.5)
        passed = bool(metric.is_successful()) if getattr(metric, "error", None) is None else (score >= threshold)
        return {
            "score": round(score, 3),
            "passed": passed,
            "reason": getattr(metric, "reason", "") or "",
        }
    except Exception as exc:
        metric_label = getattr(metric, "name", type(metric).__name__)
        logger.warning(f"DeepEval metric '{metric_label}' failed: {exc}")
        return {"score": None, "passed": False, "reason": f"error: {exc}"}


def evaluate_extraction_sample(
    judge_llm: DeepEvalBaseLLM,
    sample_size: int = 15,
    seed: int = 42,
) -> Dict[str, Any]:
    if sample_size <= 0:
        return {"evaluated_chunks": 0, "passed": True}

    rng = random.Random(seed)
    metrics = _build_extraction_metrics(judge_llm)
    samples: List[Dict[str, Any]] = []

    specs = list(VAHINI_SPECS)
    rng.shuffle(specs)
    for spec in specs[:sample_size]:
        cpath = CHUNKS_DIR / f"{spec.vahini_id}.jsonl"
        epath = EXTRACTED_DIR / f"{spec.vahini_id}.jsonl"
        if not cpath.exists() or not epath.exists():
            continue

        chunks = [
            Chunk.model_validate_json(line)
            for line in cpath.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        exts = {
            r.chunk_id: r
            for r in (
                ChunkExtractionRecord.model_validate_json(line)
                for line in epath.read_text(encoding="utf-8").splitlines()
                if line.strip()
            )
        }
        candidates = [c for c in chunks if c.chunk_id in exts and len(c.text) >= 250]
        if not candidates:
            continue
        ch = rng.choice(candidates)
        ext = exts[ch.chunk_id]

        test_case = LLMTestCase(
            input=f"Vahini: {ch.vahini_name} | Section: {ch.section_title}\n\n{ch.text}",
            actual_output=ext.llm.model_dump_json(indent=2),
        )
        scores = {name: _measure_metric(m, test_case) for name, m in metrics.items()}
        samples.append(
            {
                "chunk_id": ch.chunk_id,
                "vahini": ch.vahini_id,
                "metrics": scores,
            }
        )

    if not samples:
        return {"evaluated_chunks": 0, "passed": True}

    summary: Dict[str, Any] = {"evaluated_chunks": len(samples)}
    all_ok = True
    for name in metrics:
        vals = [s["metrics"][name]["score"] for s in samples if s["metrics"][name]["score"] is not None]
        pass_cnt = sum(1 for s in samples if s["metrics"][name]["passed"])
        avg = round(sum(vals) / len(vals), 3) if vals else 0.0
        rate = round(100.0 * pass_cnt / len(samples), 1)
        summary[f"avg_{name}"] = avg
        summary[f"{name}_pass_rate_pct"] = rate
        if avg < metrics[name].threshold:
            all_ok = False

    summary["passed"] = all_ok
    summary["samples"] = samples
    return summary


# ---------------------------------------------------------------------------
# Layer 3: End-to-End Hybrid Graph-RAG Triad via DeepEval
# ---------------------------------------------------------------------------

def load_rag_benchmark(
    path: Path = BENCHMARK_PATH,
    category: Optional[str] = None,
    limit: Optional[int] = None,
) -> List[Dict[str, Any]]:
    items = json.loads(path.read_text(encoding="utf-8"))
    if category:
        items = [it for it in items if it.get("category") == category]
    if limit is not None and limit > 0:
        items = items[:limit]
    return items


def _build_rag_metrics(judge_llm: DeepEvalBaseLLM) -> Dict[str, Any]:
    return {
        "faithfulness": FaithfulnessMetric(
            threshold=0.8,
            model=judge_llm,
            include_reason=True,
            truths_extraction_limit=8,
            async_mode=False,
        ),
        "answer_relevancy": AnswerRelevancyMetric(
            threshold=0.75, model=judge_llm, include_reason=True, async_mode=False
        ),
        "contextual_relevancy": ContextualRelevancyMetric(
            threshold=0.7, model=judge_llm, include_reason=True, async_mode=False
        ),
    }


def evaluate_rag_benchmark(
    judge_llm: DeepEvalBaseLLM,
    category: Optional[str] = None,
    limit: Optional[int] = None,
) -> Dict[str, Any]:
    benchmark = load_rag_benchmark(category=category, limit=limit)
    if not benchmark:
        return {"questions": 0, "passed": True, "results": []}

    metrics = _build_rag_metrics(judge_llm)
    results: List[Dict[str, Any]] = []

    for item in benchmark:
        q = item["question"]
        expected_vahinis = set(item["expected_vahinis"])

        t0 = time.perf_counter()
        resp = ask_question(q, top_k=5)
        latency_ms = round((time.perf_counter() - t0) * 1000.0, 1)

        retrieved_vahinis = set(resp["highlighted_vahinis"])
        vahini_hit = bool(expected_vahinis & retrieved_vahinis)

        top_citations = resp["citations"][:4]
        chunk_ids = [c["chunk_id"] for c in top_citations]
        full_texts: Dict[str, str] = {}
        if chunk_ids:
            full_texts = {
                r["id"]: r["text"]
                for r in Neo4jManager.execute_read(
                    "MATCH (c:Chunk) WHERE c.id IN $ids RETURN c.id AS id, c.text AS text",
                    {"ids": chunk_ids},
                )
            }
        retrieval_context = [
            f"[{c['vahini_name']}, {c['section_title']}, p.{c['page_start']}]: "
            f"{full_texts.get(c['chunk_id'], c['snippet'])[:800]}"
            for c in top_citations
        ]

        test_case = LLMTestCase(
            input=q,
            actual_output=resp["answer"],
            expected_output=item.get("expected_output"),
            retrieval_context=retrieval_context,
        )
        scores = {name: _measure_metric(m, test_case) for name, m in metrics.items()}
        results.append(
            {
                "id": item.get("id"),
                "category": item.get("category"),
                "question": q,
                "retrieval_mode": resp["retrieval_mode"],
                "latency_ms": latency_ms,
                "expected_vahinis": sorted(expected_vahinis),
                "retrieved_vahinis": resp["highlighted_vahinis"],
                "vahini_hit": vahini_hit,
                "metrics": scores,
            }
        )

    return _summarize_rag_results(results, metrics)


def _summarize_rag_results(
    results: List[Dict[str, Any]],
    metrics: Dict[str, Any],
) -> Dict[str, Any]:
    n = len(results)
    if n == 0:
        return {"questions": 0, "passed": True, "results": []}

    latencies = sorted(r["latency_ms"] for r in results)
    p95_idx = min(n - 1, max(0, int(0.95 * (n - 1))))

    summary: Dict[str, Any] = {
        "questions": n,
        "vahini_hit_rate_pct": round(100.0 * sum(1 for r in results if r["vahini_hit"]) / n, 1),
        "median_latency_ms": round(statistics.median(latencies), 1),
        "p95_latency_ms": latencies[p95_idx],
    }

    all_ok = summary["vahini_hit_rate_pct"] >= 75.0
    for name, metric in metrics.items():
        for r in results:
            m_res = r["metrics"][name]
            if m_res["score"] is not None:
                m_res["passed"] = m_res["score"] >= metric.threshold
        vals = [r["metrics"][name]["score"] for r in results if r["metrics"][name]["score"] is not None]
        pass_cnt = sum(1 for r in results if r["metrics"][name]["passed"])
        avg = round(sum(vals) / len(vals), 3) if vals else 0.0
        summary[f"avg_{name}"] = avg
        summary[f"{name}_pass_rate_pct"] = round(100.0 * pass_cnt / n, 1)
        if avg < metric.threshold:
            all_ok = False

    summary["passed"] = all_ok
    by_category: Dict[str, Dict[str, Any]] = {}
    for r in results:
        cat = r.get("category") or "uncategorized"
        bucket = by_category.setdefault(cat, {"questions": 0, "hits": 0})
        bucket["questions"] += 1
        bucket["hits"] += int(bool(r["vahini_hit"]))
    for cat, bucket in by_category.items():
        bucket["vahini_hit_rate_pct"] = round(100.0 * bucket["hits"] / bucket["questions"], 1)
    summary["by_category"] = by_category
    summary["results"] = results
    return summary


def retry_failed_rag_metrics(
    report: Dict[str, Any],
    judge_llm: DeepEvalBaseLLM,
    out_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """Re-run only failed/null RAG metrics in an existing report and consolidate."""
    rag = report.get("layer3_rag") or {}
    results: List[Dict[str, Any]] = rag.get("results") or []
    if not results:
        return rag

    metrics = _build_rag_metrics(judge_llm)
    benchmark_by_id = {it["id"]: it for it in load_rag_benchmark() if "id" in it}

    for row in results:
        missing = [name for name in metrics if row["metrics"][name]["score"] is None]
        if not missing:
            continue
        q = row["question"]
        logger.info(f"Retrying {row.get('id')} metrics {missing}...")
        t0 = time.perf_counter()
        resp = ask_question(q, top_k=5)
        row["latency_ms"] = round((time.perf_counter() - t0) * 1000.0, 1)

        top_citations = resp["citations"][:4]
        chunk_ids = [c["chunk_id"] for c in top_citations]
        full_texts: Dict[str, str] = {}
        if chunk_ids:
            full_texts = {
                r["id"]: r["text"]
                for r in Neo4jManager.execute_read(
                    "MATCH (c:Chunk) WHERE c.id IN $ids RETURN c.id AS id, c.text AS text",
                    {"ids": chunk_ids},
                )
            }
        retrieval_context = [
            f"[{c['vahini_name']}, {c['section_title']}, p.{c['page_start']}]: "
            f"{full_texts.get(c['chunk_id'], c['snippet'])[:800]}"
            for c in top_citations
        ]
        expected_out = benchmark_by_id.get(row.get("id"), {}).get("expected_output")
        test_case = LLMTestCase(
            input=q,
            actual_output=resp["answer"],
            expected_output=expected_out,
            retrieval_context=retrieval_context,
        )
        for name in missing:
            row["metrics"][name] = _measure_metric(metrics[name], test_case)

        if out_path is not None:
            report["layer3_rag"] = _summarize_rag_results(results, metrics)
            out_path.write_text(json.dumps(report, indent=2), encoding="utf-8")

    return _summarize_rag_results(results, metrics)


# ---------------------------------------------------------------------------
# CLI Entrypoint
# ---------------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(
        description="Evaluate VahiniVerse Knowledge Graph & Hybrid RAG with DeepEval"
    )
    parser.add_argument(
        "--layers",
        nargs="+",
        choices=["1", "2", "3"],
        default=["1", "2", "3"],
        help="Which evaluation layers to run (default: 1 2 3)",
    )
    parser.add_argument(
        "--sample-chunks",
        type=int,
        default=15,
        help="Number of chunks for Layer 2 GEval extraction accuracy (default: 15)",
    )
    parser.add_argument(
        "--rag-limit",
        type=int,
        default=None,
        help="Optional max number of RAG benchmark questions to run in Layer 3",
    )
    parser.add_argument(
        "--category",
        type=str,
        default=None,
        help="Optional category filter for Layer 3 RAG benchmark",
    )
    parser.add_argument(
        "--judge-provider",
        choices=["gemini", "groq"],
        default=os.getenv("EVAL_JUDGE_PROVIDER", "gemini"),
        help="Judge backend for DeepEval metrics (default: gemini)",
    )
    parser.add_argument(
        "--judge-model",
        type=str,
        default=os.getenv("EVAL_JUDGE_MODEL", ""),
        help="Judge model ID (defaults: gemini-3.5-flash-lite for gemini, openai/gpt-oss-20b for groq)",
    )
    parser.add_argument(
        "--pace-seconds",
        type=float,
        default=None,
        help="Minimum seconds between judge calls (defaults: 0.3 for gemini, 2.5 for groq)",
    )
    parser.add_argument(
        "--run-rag",
        action="store_true",
        help="Backwards-compatible flag; Layer 3 runs automatically when '3' is in --layers",
    )
    parser.add_argument(
        "--retry-failed-rag",
        action="store_true",
        help="Re-run only failed/null Layer 3 metrics in artifacts/eval_report.json and consolidate",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Exit with code 1 if any enabled layer fails its pass threshold",
    )
    args = parser.parse_args()

    layers = set(args.layers)
    if args.run_rag:
        layers.add("3")

    if args.judge_provider == "gemini":
        judge_model = args.judge_model or "gemini-3.5-flash-lite"
        pace = 0.3 if args.pace_seconds is None else args.pace_seconds
        judge_llm: DeepEvalBaseLLM = GeminiDeepEvalLLM(model=judge_model, min_interval_s=pace)
    else:
        judge_model = args.judge_model or "openai/gpt-oss-20b"
        pace = 2.5 if args.pace_seconds is None else args.pace_seconds
        judge_llm = GroqDeepEvalLLM(model=judge_model, min_interval_s=pace)
    struct: Dict[str, Any] = {}
    ext: Dict[str, Any] = {}
    rag: Dict[str, Any] = {}

    out_path = ARTIFACTS_DIR / "eval_report.json"
    if args.retry_failed_rag:
        if not out_path.exists():
            raise FileNotFoundError(f"Cannot retry: {out_path} does not exist")
        existing = json.loads(out_path.read_text(encoding="utf-8"))
        struct = existing.get("layer1_structure", {})
        ext = existing.get("layer2_extraction", {})
        logger.info("Retrying failed/null Layer 3 RAG metrics and consolidating report...")
        rag = retry_failed_rag_metrics(existing, judge_llm=judge_llm, out_path=out_path)
    else:
        if "1" in layers:
            logger.info("Running Layer 1: Graph Structural Health...")
            struct = evaluate_graph_structure()

        if "2" in layers:
            logger.info(f"Running Layer 2: DeepEval GEval Extraction Accuracy ({args.sample_chunks} chunks)...")
            ext = evaluate_extraction_sample(judge_llm=judge_llm, sample_size=args.sample_chunks)

        if "3" in layers:
            logger.info("Running Layer 3: DeepEval Hybrid RAG Triad Benchmark...")
            rag = evaluate_rag_benchmark(judge_llm=judge_llm, category=args.category, limit=args.rag_limit)

    enabled_passes = [
        section["passed"]
        for section in (struct, ext, rag)
        if section and "passed" in section
    ]
    overall_passed = all(enabled_passes) if enabled_passes else True

    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "judge_model": judge_llm.get_model_name(),
        "overall_passed": overall_passed,
        "layer1_structure": struct,
        "layer2_extraction": ext,
        "layer3_rag": rag,
    }
    out_path.write_text(json.dumps(report, indent=2), encoding="utf-8")

    if struct:
        print("\n=== LAYER 1: GRAPH STRUCTURAL HEALTH ===")
        print(json.dumps({k: v for k, v in struct.items() if k != "noisy_concept_samples"}, indent=2))
    if ext:
        print("\n=== LAYER 2: DEEPEVAL GEVAL EXTRACTION ACCURACY ===")
        print(json.dumps({k: v for k, v in ext.items() if k != "samples"}, indent=2))
    if rag:
        print("\n=== LAYER 3: DEEPEVAL HYBRID RAG TRIAD ===")
        print(json.dumps({k: v for k, v in rag.items() if k != "results"}, indent=2))
    print(f"\nOverall Passed: {overall_passed} | Full report saved to {out_path}")

    if args.strict and not overall_passed:
        sys.exit(1)


if __name__ == "__main__":
    main()
