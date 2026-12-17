<div align="center">

# VahiniVerse

**A Seeker's Atlas of the Inner Worlds — Hybrid Graph-RAG Engine & Revolving 3D Constellation Explorer for Sri Sathya Sai Baba's 15 *Vahini* Texts**

[![Python](https://img.shields.io/badge/Python-3.13+-3776AB?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688?style=flat-square&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Neo4j](https://img.shields.io/badge/Neo4j-Graph%20%2B%20Vector-008CC1?style=flat-square&logo=neo4j&logoColor=white)](https://neo4j.com/)
[![Next.js](https://img.shields.io/badge/Next.js-15-000000?style=flat-square&logo=next.js&logoColor=white)](https://nextjs.org/)
[![Three.js](https://img.shields.io/badge/Three.js-3D%20Constellations-000000?style=flat-square&logo=three.js&logoColor=white)](https://threejs.org/)
[![DeepEval](https://img.shields.io/badge/DeepEval-RAG%20%2B%20KG%20Eval-6366F1?style=flat-square)](https://docs.confident-ai.com/)
[![NeMo Guardrails](https://img.shields.io/badge/NeMo%20Guardrails-Colang%20Input%2FOutput-76B900?style=flat-square&logo=nvidia&logoColor=white)](https://github.com/NVIDIA/NeMo-Guardrails)

<img src="docs/screenshots/01-hero-cover.png" alt="VahiniVerse 2.5D Parallax Opening Cover" width="100%" />

</div>

---

## Overview

**VahiniVerse** transforms Sri Sathya Sai Baba's **15 *Vahini* volumes** (16 PDFs, 396 sections, 3,248 passages) into an interconnected **Neo4j Knowledge Graph** with **768-dimensional vector embeddings**, paired with a **FastAPI** hybrid retrieval backend, a **4K 2.5D parallax storytelling homepage (`/`)**, and an interactive **3D Revolving Constellation Explorer (`/explore`)**.

Instead of searching flat PDFs, seekers navigate a living night sky where each *Vahini* forms a revolving constellation, concepts link across English and Sanskrit terminology, and every AI-synthesized answer stays strictly grounded in retrieved source passages (`[Vahini Name, Section, p. X]`).

---

## Visual Tour

### 1. 4K Multi-Plane 2.5D Parallax Storytelling (`/`)
Scroll through five nocturnal observatory scenes (`3840x2160` multi-plane WebP layers with physical one-way transitions, optical depth, and WCAG-verified typography):

<table>
  <tr>
    <td width="50%">
      <img src="docs/screenshots/02-story-corpus.png" alt="A Seeker's Atlas of the Inner Worlds" />
      <p align="center"><sub><b>The Corpus & Idea</b> — 16 volumes & 3,248 passages mapped into 7,885 concepts</sub></p>
    </td>
    <td width="50%">
      <img src="docs/screenshots/03-grounded-rag.png" alt="Guided Directly by His Spoken Words" />
      <p align="center"><sub><b>Grounded Hybrid Graph-RAG</b> — 768-dim vector search + 1-hop KG traversal + RRF</sub></p>
    </td>
  </tr>
  <tr>
    <td width="50%">
      <img src="docs/screenshots/04-constellation-bridges.png" alt="Chart Paths Through Fifteen Constellations" />
      <p align="center"><sub><b>Cross-Vahini Bridges</b> — 839 bridge concepts connecting all 15 constellations</sub></p>
    </td>
    <td width="50%">
      <img src="docs/screenshots/05-finale.png" alt="Begin Your Journey Into the Vahinis" />
      <p align="center"><sub><b>Finale & Launchpad</b> — Direct entry to the Constellation Explorer & Seeker's Guide</sub></p>
    </td>
  </tr>
</table>

### 2. Living Night-Sky Constellation Explorer (`/explore`)
- **Revolving 3D Universe:** All 15 *Vahini* constellations and 35 shared **Core Ideas** gently orbit in a 2,200-star Three.js night sky layered over the 4K observatory backdrop.
- **Click-to-Inspect Neighborhoods:** Zoom into any *Vahini* constellation to explore its sections, concepts, Sanskrit-English definitions, shortest paths between teachings, and source paragraphs (`ConceptDrawer`).
- **Grounded `Ask the Vahinis` Chatbox:** Right-docked Q&A panel (`AskPanel`) that scopes to all 15 *Vahinis* or a single constellation, illuminates cited constellations in 3D, and links every claim to exact passages.

<table>
  <tr>
    <td width="50%">
      <img src="docs/screenshots/06-constellation-explorer.png" alt="3D Revolving 15-Vahini Constellation Explorer" />
      <p align="center"><sub><b>Revolving 15-Vahini Universe</b> — 15 Vahinis & 35 Core Ideas in a 3D night sky</sub></p>
    </td>
    <td width="50%">
      <img src="docs/screenshots/07-ask-vahinis-chat.png" alt="Ask the Vahinis Grounded Q&A Chatbox" />
      <p align="center"><sub><b>Ask the Vahinis</b> — Right-docked grounded Q&A illuminating cited constellations</sub></p>
    </td>
  </tr>
</table>

---

## Key Engineering Highlights

- **Structure-Aware PDF Ingestion & Chunking (`ingestion/pdf_parser.py`, `chunker.py`, `glossary_extractor.py`)**
  - Parses 16 multi-format PDFs using PyMuPDF (`pymupdf`), preserving section boundaries, page ranges, italicized Sanskrit terms, inline `English (Sanskrit)` pairs, and back-of-book glossaries.
- **Hybrid Deterministic + LLM Knowledge Extraction (`ingestion/entity_extractor.py`)**
  - Combines deterministic glossary/italic matching with structured LLM extraction (Pydantic-validated JSON) for primary/passing concepts, practices, people/deities, scriptures, metaphors, and 6 typed semantic relationships (`LEADS_TO`, `OPPOSES`, `REQUIRES`, `MANIFESTS_AS`, `ALLEVIATES`, `CULTIVATES`).
- **Entity Canonicalization & Deduplication (`ingestion/canonicalizer.py`)**
  - Repairs PDF line-break hyphenation artifacts, filters noisy clause fragments, normalizes English/Sanskrit plurals and transliteration variants (e.g., `bhakthi` -> `bhakti`, `sadhakas` -> `sadhaka`), and maps **14,543 surface aliases** into **7,903 canonical concepts**.
- **Hybrid Vector + Graph-Hop RAG & SSE Streaming (`backend/services/rag_service.py`, `backend/routers/qa.py`)**
  - Combines Neo4j cosine vector search (`gemini-embedding-001`, 768-dim) with **1-hop Knowledge Graph `RELATED_TO` traversal**, Vahini-intent scoping, and **Reciprocal Rank Fusion (RRF)** re-ranking.
  - Streams answers token-by-token over **Server-Sent Events (`/api/ask/stream`)** while illuminating cited constellations in 3D as soon as retrieval metadata arrives, and injects explicit Knowledge Graph concept relationships alongside passage citations (`[Vahini Name, Section, p. X]`).
- **Safety & Scope Enforcement via NeMo Guardrails (`guardrails/config.yml`, `rails.co`, `actions.py`)**
  - **Pre-Retrieval Input Rails (Colang 1.0):** Combines zero-latency deterministic rules with a decoupled **Gemini Flash Lite** (`GUARDRAIL_MODEL=gemini-3.5-flash-lite`) scope classifier to block prompt injections/jailbreaks, unsafe/self-harm requests, and off-topic queries (coding, finance, sports, medical prescriptions) *before* touching Neo4j or RAG synthesis—while preserving multi-turn spiritual follow-ups via conversation context.
  - **Post-Generation Output Rails:** Enforces grounded `[Vahini, Section, p. X]` citations when passages are retrieved, appends healthcare disclaimers on medical terminology, and surfaces `guardrail_triggered` / `guardrail_reason` badges in `AskPanel`.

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

    User["Seeker Query"] --> InRail["NeMo Guardrails (Input Rails)"]
    InRail -->|Allowed| API["FastAPI Backend"]
    InRail -->|Blocked| UI["Next.js 15 + Three.js Explorer"]
    API --> Vector["Cosine Vector Search"]
    API --> Graph["1-Hop KG Traversal"]
    Vector --> RRF["Reciprocal Rank Fusion"]
    Graph --> RRF
    RRF --> LLM["Groq LLM (SSE Stream)"]
    LLM --> OutRail["Output Rails (Citations & Tone)"]
    OutRail --> UI
```

---

## Tech Stack

| Layer | Technologies |
| :--- | :--- |
| **Graph & Vector DB** | Neo4j (`neo4j>=5.28.0`) — Vector Index (`cosine`, 768-dim) + Full-Text Index |
| **AI / Retrieval** | Google GenAI (`gemini-embedding-001`), Groq (`openai/gpt-oss-120b` SSE), Hybrid RRF + 1-Hop KG |
| **Safety & Eval** | NVIDIA NeMo Guardrails (`0.25+`, Colang 1.0 + `gemini-3.5-flash-lite`), DeepEval (`4.3+`) |
| **Ingestion & NLP** | Python 3.13+, PyMuPDF (`pymupdf>=1.25.0`), Pydantic v2 |
| **Backend API** | FastAPI (`>=0.115.0`), Uvicorn (`>=0.34.0`), Pytest (`>=8.0.0`) |
| **Frontend UI** | Next.js 15, React 19, TypeScript 5.7, Tailwind CSS v4, Three.js, `react-force-graph-3d` / `2d`, Lucide Icons |

---

## Corpus & Graph Scale

- **15** `Vahini` constellations (16 PDF volumes)
- **396** `Section` nodes
- **3,248** `Chunk` nodes (**100%** embedded with 768-dim vectors)
- **7,885 -> 6,365** canonicalized `Concept` nodes (**0** stale nodes; **730** cross-Vahini bridge concepts)
- **679** `PersonOrDeity` nodes, **180** `Scripture` nodes, **1,156** `Metaphor` nodes
- **24,952** `MENTIONS` edges and **1,949** typed `RELATED_TO` concept-to-concept edges

---

## Evaluation & Iterative Improvements

To validate Knowledge Graph quality and end-to-end RAG accuracy, VahiniVerse includes a **3-layer DeepEval evaluation suite** (`evaluation/evaluate_kg.py`) covering Graph Structural Health, `GEval` KG Extraction Quality, and the 30-question Hybrid Graph-RAG Triad (`evaluation/rag_benchmark.json`). See [docs/evaluation-report.md](docs/evaluation-report.md) for the full breakdown.

| Layer / Metric | Result (30-Case Consolidated) |
| :--- | :---: |
| **Neo4j `Concept` nodes** | **6,365** (`0` stale nodes) |
| **Zero-chunk orphan concepts** | **486** (down from 1,495) |
| **Layer 2 `GEval` Extraction (5 chunks)** | Precision **1.00** · Recall **1.00** · Relation **1.00** |
| **RAG Vahini Hit Rate (30 Qs, 8 categories)** | **96.7%** (29 / 30; 100% in 7/8 categories) |
| **DeepEval Faithfulness (30 Qs)** | **0.996** (**100.0%** pass rate) |
| **DeepEval Answer Relevancy (30 Qs)** | **0.985** (**100.0%** pass rate) |
| **DeepEval Contextual Relevancy (30 Qs)** | **0.604** (**36.7%** pass rate) |
| **NeMo Guardrails (12-case Adversarial/Scope Suite)** | **100%** accuracy (`12/12`) · **100%** block rate · **0.0%** false positive rate |

---

## Project Structure

```text
VahiniVerse/
├── data/                  # 16 source Vahini PDFs
├── ingestion/             # Modular ETL pipeline (parse -> extract -> canonicalize -> embed -> load)
├── guardrails/            # NeMo Guardrails Colang flows, input/output rails, and actions
├── evaluation/            # 3-layer DeepEval KG & 30-case RAG Triad + Guardrails eval suite
├── providers/             # Swappable LLM, Embedding, and Neo4j drivers
├── backend/               # FastAPI service (graph, concepts, and hybrid Q&A routers)
├── frontend/              # Next.js 15 + 4K 2.5D Parallax Homepage + Three.js Explorer
│   ├── public/assets/     # 4K multi-plane WebP scene & foreground layers
│   └── src/
│       ├── app/           # / (Parallax Landing) and /explore (Constellation Explorer)
│       └── components/    # ParallaxLanding, ConstellationCanvas, AskPanel, ConceptDrawer, SearchBar
├── docs/screenshots/      # Visual tour captures
└── tests/                 # Pytest unit tests for parser, chunker, canonicalizer, and RAG
```

---

## Quickstart

### 1. Environment Setup
Copy `.env.example` to `.env` and configure your Neo4j instance, Groq API key, and Gemini API key:
```bash
cp .env.example .env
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

### 3. Start the Backend API & Frontend
```bash
# Terminal 1: FastAPI backend
uvicorn backend.main:app --reload --port 8000

# Terminal 2: Next.js frontend
cd frontend && npm install && npm run dev
```
Open `http://localhost:3000` for the 2.5D Parallax Homepage and `http://localhost:3000/explore` for the Revolving Constellation Explorer.

---

## Author

Built by **Aryan Sai** — AI engineer and alumnus of Sri Sathya Sai Educational Institutions.

- **GitHub:** [github.com/AryanSai/Vahini-Verse](https://github.com/AryanSai/Vahini-Verse)
- **Profile:** [@AryanSai](https://github.com/AryanSai)
- **LinkedIn:** [linkedin.com/in/aryansai](https://www.linkedin.com/in/aryansai/)
