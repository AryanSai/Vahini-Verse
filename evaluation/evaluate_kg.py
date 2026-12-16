"""
Comprehensive 3-Layer Evaluation Suite for VahiniVerse Knowledge Graph & Hybrid RAG.

Layer 1: Graph Structural Health (Neo4j node/edge stats, fragmentation, noise, stale nodes)
Layer 2: LLM-as-a-Judge Extraction Accuracy (stratified sample across all 15 Vahinis)
Layer 3: End-to-End Hybrid RAG Benchmark (retrieval hit rate, faithfulness, relevance)

Usage:
    .venv/bin/python -m evaluation.evaluate_kg --sample-chunks 15 --run-rag
"""

import argparse
import json
import logging
import random
import time
from pathlib import Path
from typing import Any, Dict, List

from pydantic import BaseModel, Field

from backend.services.rag_service import ask_question
from ingestion.config import ARTIFACTS_DIR, CHUNKS_DIR, EXTRACTED_DIR, VAHINI_SPECS
from ingestion.entity_extractor import ChunkExtractionRecord
from ingestion.schemas import Chunk
from providers.llm_provider import LLMProvider
from providers.neo4j_manager import Neo4jManager

logging.basicConfig(level=logging.INFO, format="%(levelname)s | %(message)s")
logger = logging.getLogger(__name__)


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

    # Singleton concepts (appear in only 1 chunk)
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

    # Concepts with zero RELATED_TO edges
    rel_deg_row = Neo4jManager.execute_read(
        """
        MATCH (k:Concept)
        OPTIONAL MATCH (k)-[r:RELATED_TO]-()
        WITH k, count(r) AS rel_deg
        RETURN count(CASE WHEN rel_deg = 0 THEN 1 END) AS isolated_from_relations,
               count(CASE WHEN rel_deg >= 1 THEN 1 END) AS connected_in_relations
        """
    )[0]

    # Cross-Vahini bridge concepts (>= 3 Vahinis)
    bridge_row = Neo4jManager.execute_read(
        """
        MATCH (k:Concept)<-[:MENTIONS]-(:Chunk)-[:IN_SECTION]->(:Section)-[:PART_OF]->(v:Vahini)
        WITH k, count(DISTINCT v) AS v_count
        RETURN count(CASE WHEN v_count >= 3 THEN 1 END) AS cross_vahini_3plus,
               count(CASE WHEN v_count >= 10 THEN 1 END) AS universal_10plus
        """
    )[0]

    # Check stale concepts in Neo4j not in canonical_concepts.json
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

    # Sample noisy concept names still in Neo4j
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
    return {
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
# Layer 2: LLM-as-a-Judge Extraction Accuracy
# ---------------------------------------------------------------------------

class ExtractionJudgeScore(BaseModel):
    entity_precision: int = Field(..., ge=1, le=5, description="1-5: Are extracted entities valid and grounded in the text?")
    entity_recall: int = Field(..., ge=1, le=5, description="1-5: Did extraction capture the key spiritual concepts/entities?")
    relation_accuracy: int = Field(..., ge=1, le=5, description="1-5: Are extracted relations grounded and properly directed?")
    issues: List[str] = Field(default_factory=list, description="Brief list of concrete extraction errors or omissions")


_EXTRACTION_JUDGE_PROMPT = """You are evaluating the quality of Knowledge Graph extraction on a passage from Sri Sathya Sai Baba's Vahinis.
Compare the passage text against the extracted JSON (concepts, practices, persons_or_deities, scriptures, metaphors, relations).
Score strictly from 1 to 5:
- entity_precision: 5 = all extracted entities are accurate, meaningful, and grounded in the passage; 1 = mostly noise/clauses/hallucinations.
- entity_recall: 5 = all central spiritual concepts, deities, and practices in the passage were captured; 1 = major concepts missed.
- relation_accuracy: 5 = every relation (subject -[TYPE]-> target) is explicitly supported by the passage in the right direction (or 5 if no relations exist and none are clearly stated); 1 = wrong direction or unsupported.
List any concrete issues concisely."""


def evaluate_extraction_sample(sample_size: int = 15, seed: int = 42) -> Dict[str, Any]:
    rng = random.Random(seed)
    llm = LLMProvider()
    samples: List[Dict[str, Any]] = []

    # Pick 1 random chunk per Vahini (up to sample_size)
    specs = list(VAHINI_SPECS)
    rng.shuffle(specs)
    for spec in specs[:sample_size]:
        cpath = CHUNKS_DIR / f"{spec.vahini_id}.jsonl"
        epath = EXTRACTED_DIR / f"{spec.vahini_id}.jsonl"
        if not cpath.exists() or not epath.exists():
            continue

        chunks = [Chunk.model_validate_json(line) for line in cpath.read_text(encoding="utf-8").splitlines() if line.strip()]
        exts = {
            r.chunk_id: r
            for r in (ChunkExtractionRecord.model_validate_json(line) for line in epath.read_text(encoding="utf-8").splitlines() if line.strip())
        }
        candidates = [c for c in chunks if c.chunk_id in exts and len(c.text) >= 250]
        if not candidates:
            continue
        ch = rng.choice(candidates)
        ext = exts[ch.chunk_id]

        user_msg = (
            f"Vahini: {ch.vahini_name} | Section: {ch.section_title}\n"
            f"Passage:\n{ch.text}\n\n"
            f"Extracted JSON:\n{ext.llm.model_dump_json(indent=2)}"
        )
        try:
            verdict = llm.chat_structured(
                system_prompt=_EXTRACTION_JUDGE_PROMPT,
                user_message=user_msg,
                response_model=ExtractionJudgeScore,
                temperature=0.0,
            )
            samples.append(
                {
                    "chunk_id": ch.chunk_id,
                    "vahini": ch.vahini_id,
                    "entity_precision": verdict.entity_precision,
                    "entity_recall": verdict.entity_recall,
                    "relation_accuracy": verdict.relation_accuracy,
                    "issues": verdict.issues,
                }
            )
        except Exception as e:
            logger.warning(f"Judge failed for {ch.chunk_id}: {e}")

    if not samples:
        return {"evaluated_chunks": 0}

    n = len(samples)
    return {
        "evaluated_chunks": n,
        "avg_entity_precision": round(sum(s["entity_precision"] for s in samples) / n, 2),
        "avg_entity_recall": round(sum(s["entity_recall"] for s in samples) / n, 2),
        "avg_relation_accuracy": round(sum(s["relation_accuracy"] for s in samples) / n, 2),
        "samples": samples,
    }


# ---------------------------------------------------------------------------
# Layer 3: End-to-End Hybrid RAG Benchmark
# ---------------------------------------------------------------------------

class RAGJudgeScore(BaseModel):
    faithfulness: int = Field(..., ge=1, le=5, description="1-5: Is the answer strictly grounded in the retrieved citations?")
    relevance: int = Field(..., ge=1, le=5, description="1-5: Does the answer directly and helpfully address the question?")
    notes: str = Field(..., description="Brief assessment of retrieval and answer quality")


_RAG_BENCHMARK = [
    {"q": "What does Prema Vahini say about the nature of Divine Love (Prema)?", "expected_vahinis": ["prema_vahini"]},
    {"q": "How does Dhyana Vahini describe the steps and posture for meditation?", "expected_vahinis": ["dhyana_vahini"]},
    {"q": "What is the relationship between Karma, Dharma, and detachment?", "expected_vahinis": ["dharma_vahini", "gita_vahini", "prasnothara_vahini"]},
    {"q": "How does Gita Vahini explain Nishkama Karma (selfless action)?", "expected_vahinis": ["gita_vahini"]},
    {"q": "What does Jnana Vahini teach about overcoming Maya (delusion) and realizing Atma?", "expected_vahinis": ["jnana_vahini"]},
    {"q": "How does Ramakatha Rasavahini portray Hanuman's devotion to Rama?", "expected_vahinis": ["ramakatha_rasavahini"]},
    {"q": "What does Vidya Vahini say is the true purpose of education?", "expected_vahinis": ["vidya_vahini"]},
    {"q": "How can one control anger (krodha) and desire (kama) according to the Vahinis?", "expected_vahinis": ["dharma_vahini", "prema_vahini", "sandeha_nivarini", "prasanthi_vahini"]},
]


def evaluate_rag_benchmark() -> Dict[str, Any]:
    llm = LLMProvider()
    results: List[Dict[str, Any]] = []

    for item in _RAG_BENCHMARK:
        q = item["q"]
        expected = set(item["expected_vahinis"])
        resp = ask_question(q, top_k=6)
        retrieved_vahinis = set(resp["highlighted_vahinis"])
        hit = bool(expected & retrieved_vahinis)
        time.sleep(25)  # Respect Groq 8k TPM limit before judge call

        chunk_ids = [c["chunk_id"] for c in resp["citations"]]
        full_texts = {
            r["id"]: r["text"]
            for r in Neo4jManager.execute_read(
                "MATCH (c:Chunk) WHERE c.id IN $ids RETURN c.id AS id, c.text AS text",
                {"ids": chunk_ids},
            )
        }
        cites_text = "\n\n".join(
            f"[{c['vahini_name']}, {c['section_title']}, p.{c['page_start']}]: "
            f"{full_texts.get(c['chunk_id'], c['snippet'])}"
            for c in resp["citations"]
        )
        judge_msg = (
            f"Question: {q}\n\n"
            f"Retrieved Citations:\n{cites_text}\n\n"
            f"Generated Answer:\n{resp['answer']}"
        )
        verdict = llm.chat_structured(
            system_prompt="Score the RAG answer 1-5 on faithfulness (grounded in citations) and relevance (answers the question). Be concise.",
            user_message=judge_msg,
            response_model=RAGJudgeScore,
            temperature=0.0,
        )
        results.append(
            {
                "question": q,
                "retrieval_mode": resp["retrieval_mode"],
                "expected_vahinis": sorted(expected),
                "retrieved_vahinis": resp["highlighted_vahinis"],
                "vahini_hit": hit,
                "faithfulness": verdict.faithfulness,
                "relevance": verdict.relevance,
                "notes": verdict.notes,
            }
        )
        time.sleep(25)  # Respect Groq 8k TPM limit before next question

    n = len(results)
    return {
        "questions": n,
        "vahini_hit_rate_pct": round(100.0 * sum(1 for r in results if r["vahini_hit"]) / n, 1),
        "avg_faithfulness": round(sum(r["faithfulness"] for r in results) / n, 2),
        "avg_relevance": round(sum(r["relevance"] for r in results) / n, 2),
        "results": results,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate VahiniVerse Knowledge Graph & Hybrid RAG")
    parser.add_argument("--sample-chunks", type=int, default=15, help="Number of chunks to judge for extraction accuracy")
    parser.add_argument("--run-rag", action="store_true", help="Run end-to-end RAG benchmark")
    args = parser.parse_args()

    logger.info("Running Layer 1: Graph Structural Health...")
    struct = evaluate_graph_structure()

    logger.info(f"Running Layer 2: Extraction Accuracy ({args.sample_chunks} chunks)...")
    ext = evaluate_extraction_sample(sample_size=args.sample_chunks)

    rag: Dict[str, Any] = {}
    if args.run_rag:
        logger.info("Running Layer 3: End-to-End RAG Benchmark...")
        rag = evaluate_rag_benchmark()

    report = {
        "layer1_structure": struct,
        "layer2_extraction": ext,
        "layer3_rag": rag,
    }
    out_path = ARTIFACTS_DIR / "eval_report.json"
    out_path.write_text(json.dumps(report, indent=2), encoding="utf-8")

    print("\n=== LAYER 1: GRAPH STRUCTURAL HEALTH ===")
    print(json.dumps({k: v for k, v in struct.items() if k != "noisy_concept_samples"}, indent=2))
    print("\n=== LAYER 2: EXTRACTION ACCURACY ===")
    print(json.dumps({k: v for k, v in ext.items() if k != "samples"}, indent=2))
    if rag:
        print("\n=== LAYER 3: END-TO-END RAG BENCHMARK ===")
        print(json.dumps({k: v for k, v in rag.items() if k != "results"}, indent=2))
    print(f"\nFull report saved to {out_path}")


if __name__ == "__main__":
    main()
