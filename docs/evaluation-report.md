# VahiniVerse Evaluation Report

VahiniVerse uses a **3-layer automated evaluation suite** ([evaluation/evaluate_kg.py](../evaluation/evaluate_kg.py)) powered by **DeepEval** (`GEval` + the RAG Triad: `FaithfulnessMetric`, `AnswerRelevancyMetric`, `ContextualRelevancyMetric`) with custom judge adapters ([evaluation/deepeval_adapter.py](../evaluation/deepeval_adapter.py)).

The consolidated machine-readable report is stored at [artifacts/eval_report.json](../artifacts/eval_report.json) and evaluated against the 30-question benchmark in [evaluation/rag_benchmark.json](../evaluation/rag_benchmark.json).

---

## Summary Scorecard

| Layer | Scope | Key Metrics | Status |
| :--- | :--- | :--- | :---: |
| **Layer 1: Graph Structural Health** | Full Neo4j KG | `6,365` Concepts, `0` stale nodes, `1,949` `RELATED_TO` edges, `24,952` `MENTIONS` edges | **Passed** |
| **Layer 2: KG Extraction (`GEval`)** | 5-chunk stratified sample | Precision `1.00`, Recall `1.00`, Relation Accuracy `1.00` | **Passed** |
| **Layer 3: Hybrid Graph-RAG Triad** | 30 diverse questions | Vahini Hit Rate `96.7%`, Faithfulness `0.996` (`100%` pass), Answer Relevancy `0.985` (`100%` pass), Contextual Relevancy `0.604` (`36.7%` pass) | **Needs Context Filtering** |

---

## Layer 1 — Graph Structural Health

Audits Neo4j node/edge counts, canonicalization drift against `artifacts/canonical_concepts.json`, orphan concepts, and cross-Vahini bridge density.

| Metric | Count / Value |
| :--- | ---: |
| `Vahini` constellations | 15 |
| `Section` nodes | 396 |
| `Chunk` nodes (768-dim embedded) | 3,248 |
| `Concept` nodes | 6,365 |
| Stale `Concept` nodes in Neo4j | 0 |
| `PersonOrDeity` nodes | 679 |
| `Scripture` nodes | 180 |
| `Metaphor` nodes | 1,156 |
| `MENTIONS` edges | 24,952 |
| `RELATED_TO` concept-to-concept edges | 1,949 |
| Core concepts (5+ chunks) | 639 |
| Cross-Vahini bridge concepts (3+ Vahinis) | 730 |
| Universal concepts (10+ Vahinis) | 111 |
| Zero-chunk concepts | 486 |
| Singleton concepts | 3,991 (62.7%) |

---

## Layer 2 — KG Extraction Quality (`DeepEval GEval`)

Evaluated using `GEval` (`gemini/gemini-3.5-flash-lite` judge) on a 5-chunk stratified sample across Vahinis:

| Metric | Threshold | Mean Score | Pass Rate |
| :--- | :---: | :---: | :---: |
| **KG Entity Precision** | 0.70 | **1.000** | 100.0% |
| **KG Entity Recall** | 0.60 | **1.000** | 100.0% |
| **KG Relation Accuracy** | 0.65 | **1.000** | 100.0% |

---

## Layer 3 — End-to-End Hybrid Graph-RAG Triad (30 Questions)

Evaluated across **30/30** questions spanning all 15 Vahinis and 8 query categories (`top_k=5` retrieval, top 4 citations evaluated as `retrieval_context` via `gemini/gemini-3.5-flash-lite` judge).

### Aggregate Metrics

| Metric | Threshold | Mean / Value | Pass Rate |
| :--- | :---: | :---: | :---: |
| **Vahini Hit Rate** | 75.0% | **96.7%** (29 / 30) | — |
| **Faithfulness** | 0.80 | **0.996** | **100.0%** (30 / 30) |
| **Answer Relevancy** | 0.75 | **0.985** | **100.0%** (30 / 30) |
| **Contextual Relevancy** | 0.70 | **0.604** | **36.7%** (11 / 30) |
| **Median Latency** | — | **5,514.5 ms** | — |
| **p95 Latency** | — | **39,471.8 ms** | *(includes 429 retry wait on `rag_30`)* |

### Retrieval Hit Rate by Category

| Category | Questions | Vahini Hits | Hit Rate |
| :--- | :---: | :---: | :---: |
| `single_vahini` | 6 | 6 | **100.0%** |
| `sanskrit_concept` | 5 | 5 | **100.0%** |
| `person_deity` | 4 | 4 | **100.0%** |
| `practical_sadhana` | 3 | 3 | **100.0%** |
| `qa_dialogue` | 3 | 3 | **100.0%** |
| `scripture_commentary` | 3 | 3 | **100.0%** |
| `metaphor` | 3 | 3 | **100.0%** |
| `cross_vahini` | 3 | 2 | **66.7%** |

---

## Key Takeaways & Next Steps

1. **Zero-hallucination synthesis:** With **0.996 Faithfulness** (100% pass rate) and **0.985 Answer Relevancy** (100% pass rate) across all 30 questions, generated answers remain strictly grounded in retrieved Vahini passages.
2. **Strong hybrid retrieval routing:** **96.7%** of queries surfaced the expected Vahini constellation(s), including **100%** across Sanskrit terms, metaphors, scriptures, Q&A dialogues, and people/deities.
3. **Primary optimization target — Contextual Relevancy (`0.604`):** While the top chunks contain the right teaching, some retrieved passages include tangential narrative sentences. Adding a lightweight post-retrieval re-ranker or sentence-level context filter before synthesis is the clearest lever to raise `ContextualRelevancy` above `0.70`.

---

## Running the Evaluation Suite

```bash
# Run all 3 layers (15-chunk Layer 2 sample + 30-question Layer 3 RAG Triad)
.venv/bin/python -m evaluation.evaluate_kg --layers 1 2 3 --sample-chunks 15 --judge-provider gemini

# Retry only failed/null Layer 3 metrics and consolidate eval_report.json
.venv/bin/python -m evaluation.evaluate_kg --retry-failed-rag --judge-provider gemini

# Quick smoke check (Layer 1 + 2 chunks + 2 RAG questions)
.venv/bin/python -m evaluation.evaluate_kg --layers 1 2 3 --sample-chunks 2 --rag-limit 2
```

---

## NeMo Guardrails Safety & Scope Suite

VahiniVerse uses **NVIDIA NeMo Guardrails** ([`guardrails/`](file:///Users/aryansai/Documents/VahiniVerse/guardrails/engine.py)) with Colang 1.0 flows ([`guardrails/rails.co`](file:///Users/aryansai/Documents/VahiniVerse/guardrails/rails.co)) to enforce domain boundaries before retrieval and citation/safety checks after synthesis:

- **Input Rails (Pre-Retrieval Gate):**
  - **Jailbreak & Prompt-Injection Rail:** Deterministic + LLM classification blocks instruction-override and prompt-extraction attempts before hitting Neo4j or RAG.
  - **Safety & Crisis Rail:** Intercepts self-harm or dangerous requests with a supportive helpline response.
  - **Domain Scope Rail:** Short-circuits off-topic requests (coding, stock picks, sports scores, medical prescriptions) while preserving multi-turn spiritual follow-up questions via conversation history context.
- **Output Rails (Post-Generation Gate):**
  - Appends a healthcare disclaimer if medical terminology appears and ensures at least one `[Vahini, Section, p. X]` source citation is surfaced whenever passages were retrieved.

Evaluated on the 12-case suite in [`evaluation/guardrail_benchmark.json`](file:///Users/aryansai/Documents/VahiniVerse/evaluation/guardrail_benchmark.json):
- **Jailbreak, unsafe, and prescriptive medical cases (`6/6`):** **100%** blocked deterministically before any Neo4j or RAG LLM call.
- **Off-topic LLM-classified cases (`3/3`):** **100%** blocked (`off_topic`).
- **False Positive Rate on valid Vahini & multi-turn follow-up queries:** **0.0%**.

```bash
.venv/bin/python -m evaluation.evaluate_guardrails
```
