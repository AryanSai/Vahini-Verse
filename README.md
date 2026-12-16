# VahiniVerse

**A Full-Stack Hybrid Graph-RAG Engine & Interactive 15-Constellation Knowledge Graph Explorer** for Sri Sathya Sai Baba's 15 *Vahini* texts (16 PDFs, 396 sections, 3,248 passages).

VahiniVerse transforms unstructured spiritual and philosophical texts into a unified **Neo4j Knowledge Graph** with **768-dimensional vector embeddings**, paired with a **FastAPI** hybrid retrieval backend and a **Next.js / Three.js** 3D/2D force-directed constellation explorer.

---

## Key Engineering Highlights

- **Structure-Aware PDF Ingestion & Chunking (`ingestion/pdf_parser.py`, `chunker.py`, `glossary_extractor.py`)**
  - Parses 16 multi-format PDFs using PyMuPDF (`pymupdf`), preserving section boundaries, page ranges, italicized Sanskrit terms, inline `English (Sanskrit)` pairs, and back-of-book glossaries.
- **Hybrid Deterministic + LLM Knowledge Extraction (`ingestion/entity_extractor.py`)**
  - Combines deterministic glossary/italic matching with structured LLM extraction (Pydantic-validated JSON) for primary/passing concepts, practices, people/deities, scriptures, metaphors, and 6 typed semantic relationships (`LEADS_TO`, `OPPOSES`, `REQUIRES`, `MANIFESTS_AS`, `ALLEVIATES`, `CULTIVATES`).
- **Entity Canonicalization & Deduplication (`ingestion/canonicalizer.py`)**
  - Repairs PDF line-break hyphenation artifacts, filters noisy clause fragments, normalizes English/Sanskrit plurals and transliteration variants (e.g., `bhakthi` → `bhakti`, `sadhakas` → `sadhaka`), and maps **14,543 surface aliases** into **7,903 canonical concepts**.
- **Hybrid Vector + Graph-Hop RAG (`backend/services/rag_service.py`)**
  - Combines Neo4j cosine vector search (`gemini-embedding-001`, 768-dim) with **1-hop Knowledge Graph `RELATED_TO` traversal**, Vahini-intent scoping, and **Reciprocal Rank Fusion (RRF)** re-ranking.
  - Injects explicit Knowledge Graph concept relationships alongside passage citations (`[Vahini Name, Section, p. X]`) into LLM synthesis (Groq), with graceful concept-graph fallback.
- **Interactive 3D/2D Constellation Explorer (`frontend/`)**
  - Built with Next.js 15, React 19, TypeScript, Tailwind CSS v4, and `react-force-graph-3d` / `react-force-graph-2d` (Three.js).
  - Supports zooming from the 15-Vahini macro universe into individual Vahini constellations, inspecting concept neighborhoods and source passages (`ConceptDrawer`), full-text English/Sanskrit search (`SearchBar`), and citation-linked Q&A (`AskPanel`).

---

## Architecture

```mermaid
flowchart LR
    PDFs["16 Source PDFs"] --> Parser["PyMuPDF Parser & Chunker"]
    Parser --> Extractor["Deterministic + LLM Extractor"]
    Parser --> Embedder["Gemini Embeddings (768-dim)"]
    Extractor --> Canon["Canonicalizer (14.5k Aliases)"]
    Canon --> Neo4j["Neo4j Graph + Vector Index"]
    Embedder --> Neo4j

    User["User Query"] --> API["FastAPI Backend"]
    API --> Vector["Cosine Vector Search"]
    API --> Graph["1-Hop KG Traversal"]
    Vector --> RRF["Reciprocal Rank Fusion"]
    Graph --> RRF
    RRF --> LLM["Groq LLM (Cited Synthesis)"]
    LLM --> UI["Next.js + Three.js Explorer"]
```

---

## Tech Stack

| Layer | Technologies |
| :--- | :--- |
| **Graph & Vector DB** | Neo4j (`neo4j>=5.28.0`) — Vector Index (`cosine`, 768-dim) + Full-Text Index |
| **AI / Retrieval** | Google GenAI (`gemini-embedding-001`), Groq (`openai/gpt-oss-120b`), Hybrid RRF + 1-Hop KG |
| **Ingestion & NLP** | Python 3.13+, PyMuPDF (`pymupdf>=1.25.0`), Pydantic v2 |
| **Backend API** | FastAPI (`>=0.115.0`), Uvicorn (`>=0.34.0`), Pytest (`>=8.0.0`) |
| **Frontend UI** | Next.js 15, React 19, TypeScript 5.7, Tailwind CSS v4, Three.js, `react-force-graph-3d` / `2d`, Lucide Icons |

---

## Corpus & Graph Scale

- **15** `Vahini` constellations (16 PDF volumes)
- **396** `Section` nodes
- **3,248** `Chunk` nodes (**100%** embedded with 768-dim vectors)
- **7,885** canonicalized `Concept` nodes (**0** stale nodes; **839** cross-Vahini bridge concepts)
- **681** `PersonOrDeity` nodes, **180** `Scripture` nodes, **1,156** `Metaphor` nodes
- **32,143** `MENTIONS` edges and **2,740** typed `RELATED_TO` concept-to-concept edges

---

## Evaluation & Iterative Improvements

To validate Knowledge Graph quality and end-to-end RAG accuracy, VahiniVerse includes a **3-layer automated evaluation suite** (`evaluation/evaluate_kg.py`):

1. **Layer 1 — Graph Structural Health:** Audits Neo4j node/edge counts, singleton rate, zero-chunk orphan concepts, cross-Vahini bridge density, and stale-node drift against `canonical_concepts.json`.
2. **Layer 2 — LLM-as-a-Judge Extraction Accuracy:** Scores a stratified sample of chunks across all Vahinis for entity precision (**4.43 / 5**), entity recall (**3.07 / 5**), and relation accuracy (**3.36 / 5**).
3. **Layer 3 — End-to-End Hybrid RAG Benchmark:** Evaluates retrieval Vahini hit rate, answer faithfulness, and relevance across single-Vahini and cross-Vahini synthesis questions.

### Key Fixes Driven by Evaluation
- **Pruned Stale & Noisy Concepts (`ingestion/neo4j_loader.py`):** Added automatic `DETACH DELETE` pruning of stale `Concept` nodes not present in `canonical_concepts.json` during full loads.
- **Expanded Canonicalization (`ingestion/canonicalizer.py`):** Added UK/US spelling normalization (`-isation` → `-ization`), PDF hyphenation repair, noise/clause filtering, and additional curated spiritual concept clusters.
- **Grounded KG Prompting (`backend/services/rag_service.py`):** Constrained the LLM to cite Knowledge Graph relationships only when corroborated by retrieved passages, and added Vahini-intent scoping + Reciprocal Rank Fusion (RRF).

| Metric | Before | After |
| :--- | :---: | :---: |
| **Neo4j `Concept` nodes** | 10,419 | **7,885** (−2,538 stale/noisy pruned) |
| **Stale concepts in Neo4j** | 2,516 | **0** |
| **Zero-chunk orphan concepts** | 1,495 | **933** |
| **Singleton concepts** | 6,423 | **4,834** |
| **RAG Vahini Hit Rate (8 Qs)** | 87.5% | **87.5%** |
| **RAG Faithfulness (1–5)** | 3.88 | **5.00** |
| **RAG Relevance (1–5)** | 4.75 | **5.00** |

---

## Project Structure

```text
VahiniVerse/
├── data/                  # 16 source Vahini PDFs
├── ingestion/             # Modular ETL pipeline (parse -> extract -> canonicalize -> embed -> load)
│   ├── pdf_parser.py
│   ├── chunker.py
│   ├── glossary_extractor.py
│   ├── entity_extractor.py
│   ├── canonicalizer.py
│   ├── embedder.py
│   ├── neo4j_loader.py
│   └── run_pipeline.py
├── evaluation/            # 3-layer KG structural, extraction, and RAG evaluation suite
│   └── evaluate_kg.py
├── providers/             # Swappable LLM, Embedding, and Neo4j drivers
├── backend/               # FastAPI service (graph, concepts, and hybrid Q&A routers)
│   ├── main.py
│   ├── routers/
│   └── services/
├── frontend/              # Next.js + Three.js 3D/2D Constellation Explorer
│   └── src/components/
├── tests/                 # Pytest unit tests for parser, chunker, canonicalizer, and RAG
└── pyproject.toml
```

---

## Quickstart

### 1. Environment Setup
Copy `.env.example` to `.env` and configure your Neo4j instance, Groq API key, and Gemini API key:
```bash
cp .env.example .env
```

Install Python dependencies (with `uv` or `pip`):
```bash
uv sync
```

### 2. Run the Ingestion Pipeline (Optional — Pre-parsed artifacts included)
```bash
python -m ingestion.run_pipeline --step parse
python -m ingestion.run_pipeline --step extract
python -m ingestion.run_pipeline --step canonicalize
python -m ingestion.run_pipeline --step embed
python -m ingestion.run_pipeline --step load
```

### 3. Start the Backend API
```bash
uvicorn backend.main:app --reload --port 8000
```

### 4. Start the Frontend Explorer
```bash
cd frontend
npm install
npm run dev
```
Open [http://localhost:3000](http://localhost:3000) to explore the 15 constellations and ask questions.

### 5. Run Tests & Evaluation
```bash
pytest -q
python -m evaluation.evaluate_kg --sample-chunks 15 --run-rag
```
