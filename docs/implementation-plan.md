# VahiniVerse: Knowledge Graph & Constellation Explorer Plan

## 1. What We Observed in the Corpus (`data/`)

The `data/` directory contains **16 PDFs totaling 1,499 pages**, representing **15 distinct Vahinis** (`ramakatha-rasavahini-part-1.pdf` and `ramakatha-rasavahini-part-2.pdf` together form *Ramakatha Rasavahini*):

| Vahini | PDF(s) | Pages | Structural Style |
| :--- | :--- | ---: | :--- |
| Ramakatha Rasavahini | `ramakatha-rasavahini-part-1.pdf`, `part-2.pdf` | 212 + 165 | Narrative epic (Chapters + red subheadings + *The Inner Meaning* allegory) |
| Bhagavatha Vahini | `bhagavatha-vahini.pdf` | 175 | Narrative / Chapters |
| Gita Vahini | `gita-vahini.pdf` | 137 | Roman-numeral Chapters (`Chapter I`–`XXVII`) + blue chapter synopsis blocks |
| Sathya Sai Vahini | `sathya-sai-vahini.pdf` | 133 | Discourse / Chapters |
| Sandeha Nivarini | `sandeha-nivarini.pdf` | 77 | Q&A / Dialogue |
| Dharma Vahini | `dharma-vahini.pdf` | 73 | Discourse / Chapters |
| Upanishad Vahini | `upanishad-vahini.pdf` | 73 | Discourse / Commentary |
| Vidya Vahini | `vidya-vahini.pdf` | 69 | Discourse / Chapters |
| Prema Vahini | `prema-vahini.pdf` | 67 | 73 numbered sections (red headers) |
| Dhyana Vahini | `dhyana-vahini.pdf` | 63 | Discourse / Chapters |
| Sutra Vahini | `sutra-vahini.pdf` | 61 | Aphorism / Commentary |
| Prasnothara Vahini | `prasnothara-vahini.pdf` | 57 | 15 Chapters of `Q.` / `A.` dialogue pairs |
| Jnana Vahini | `jnana-vahini.pdf` | 53 | 47 numbered sections (red headers) |
| Prasanthi Vahini | `prasanthi-vahini.pdf` | 53 | Discourse / Chapters |
| Leela Kaivalya Vahini | `leela-kaivalya.pdf` | 31 | Discourse / Chapters |

### Key Editorial Conventions (Critical for Parsing & Entity Extraction)
All sampled PDFs are from the Sri Sathya Sai Sadhana Trust Revised/Ebook editions (2010–2014) and share strict typographic conventions documented in their Forewords:

1. **Inline `English (Sanskrit)` Pairs**: Sanskrit words were replaced with English equivalents while retaining the original Sanskrit term immediately after in italics and parentheses—e.g. `spiritual wisdom (jnana)`, `love (prema)`, `liberation (moksha)`, `delusion (maya)`, `inborn desires (samskaras)`.
2. **Standalone Italicized Sanskrit**: Widely adopted Sanskrit terms (`dharma`, `guru`, `yoga`, `moksha`, `Atma`) appear directly in italics without parentheses, and compounds are hyphenated (`Atma-jnana`, `nir-vikalpa-samadhi`).
3. **Visual Hierarchy via Color & Font**:
   - **Red headings**: Chapter/section titles and subheadings.
   - **Bolded sub-concepts**: Inline topic anchors (e.g., `Sleep (laya).`).
   - **Blue indented blocks**: Verse quotes (with italic Sanskrit transliteration) or chapter synopses (as in *Gita Vahini*).
4. **End-of-Book Glossaries**: Each book ends with a structured **Glossary** (e.g., 12–17 pages per book) defining Sanskrit terms, people, places, and scriptures, and distinguishing lowercase concepts from capitalized proper nouns (e.g., `rama` vs. `Rama`).

---

## 2. Architecture Overview

```mermaid
flowchart LR
    PDFs["16 PDFs (15 Vahinis, 1,499 pp.)"] --> Parser["PyMuPDF Layout & Style Parser"]
    Parser --> Glossary["Glossary & Term Normalizer"]
    Parser --> Chunker["Hierarchical Chunker"]
    Glossary --> Extractor["Hybrid Entity & Relation Extractor"]
    Chunker --> Extractor
    Extractor --> Neo4j["Neo4j Knowledge Graph + Vector Index"]
    Neo4j --> API["FastAPI / Next.js Backend (GraphRAG + Entity Lookup)"]
    API --> UI["Next.js 15-Constellation Interactive Explorer"]
```

---

## 3. Phase 1 — Layout-Aware PDF Parsing & Glossary Harvesting

Instead of plain text extraction (which loses italics, colors, and section boundaries), we will use **PyMuPDF (`fitz`)** to extract spans with font flags (`italic`, `bold`), RGB colors (`red` headings, `blue` verses/synopses), and bounding boxes:

1. **Front Matter / Body / Glossary Split**:
   - Separate `Foreword`/`Preface`/`Contents`, main body, and trailing `Glossary` pages per PDF.
   - Merge `ramakatha-rasavahini-part-1.pdf` and `ramakatha-rasavahini-part-2.pdf` under the single Vahini `Ramakatha Rasavahini` (preserving `part: 1 | 2` and original page numbers).
2. **Glossary Dictionary Construction (First Pass)**:
   - Parse every Glossary entry into `{term, normalized_term, case_sensitive_type, definition, source_vahini}`.
   - Build a corpus-wide canonical dictionary mapping Sanskrit terms, hyphenated compounds, and English equivalents (e.g., `jnana` ↔ `spiritual wisdom`, `prema` ↔ `love`).
3. **Inline `English (Sanskrit)` Pattern Extraction**:
   - Combine regex + italic-span detection to capture `([A-Za-z\s-]+)\s+\(([A-Za-z-]+)\)` where the parenthetical token is italicized.
   - Automatically link the English phrase and Sanskrit term to the same canonical concept node while preserving the exact surface form in the text.

---

## 4. Phase 2 — Hierarchical Chunking Strategy

To support both **exact paragraph lookup** (clicking `Love / Prema` shows every paragraph where Baba discusses it) and **contextual Q&A** (never losing which Vahini, chapter, or question a passage belongs to), we will use a **3-tier hierarchical chunk model**:

1. **Tier 1 — `Vahini` (15 roots)**: Book metadata, Preface/Foreword context, and *Inner Meaning* allegories where present.
2. **Tier 2 — `Section` / `Chapter`**:
   - Numbered sections (`Jnana Vahini` 1–47, `Prema Vahini` 1–73).
   - Chapters + optional `synopsis` (`Gita Vahini`, `Ramakatha Rasavahini` with red subheadings).
   - Chapters (`Prasnothara Vahini` 1–15).
3. **Tier 3 — Atomic `Chunk` (Paragraph / Q&A Pair / Verse+Commentary)**:
   - **Prose**: Paragraph-level chunks (~120–350 tokens). Short adjacent paragraphs (<80 tokens) within the same subheading are merged; overly long paragraphs (>450 tokens) split cleanly on sentence boundaries.
   - **Q&A Dialogues** (`Prasnothara Vahini`, `Sandeha Nivarini`): Keep each `Q.` + `A.` pair together in one atomic chunk (or link multi-paragraph `A.` chunks to their `Q.` header) so answers never lose the question.
   - **Blue Verse Blocks**: Attach verse quotes to the immediately following commentary paragraph (or link via `COMMENTS_ON`) so the verse and Baba's explanation stay connected.
   - Every chunk stores: `vahini_id`, `chapter_title`, `section_number`, `page_start`, `page_end`, `text`, `italic_terms[]`, `inline_translations[]`, and a dense text embedding.

---

## 5. Phase 3 — Knowledge Graph Schema (Neo4j)

### Node Types
- **`Vahini`** (15 nodes — the 15 **Constellations**): `id`, `name`, `theme`, `total_pages`, `style`
- **`Section`** (`Chapter` / `NumberedSection`): `id`, `title`, `number`, `synopsis`
- **`Chunk`** (Paragraph / Q&A pair): `id`, `text`, `page_start`, `page_end`, `chunk_type` (`prose` | `qa_pair` | `verse_commentary`), `embedding`
- **`Concept`** (Canonicalized ideas, e.g., `Love (Prema)`, `Spiritual Wisdom (Jnana)`, `Detachment (Vairagya)`, `Ego (Ahamkara)`):
  - `canonical_name` (e.g., `Love`)
  - `sanskrit_terms` (e.g., `["prema", "bhakti"]` or exact aliases)
  - `english_aliases` (e.g., `["love", "divine love", "devotion"]`)
  - `glossary_definition`
  - `category` (`virtue`, `metaphysics`, `mind_ego`, `obstacle`, `state_of_being`)
- **`Practice`** (e.g., `Meditation (Dhyana)`, `Self-Inquiry`, `Namasmarana`, `Seva`)
- **`PersonOrDeity`** (e.g., `Rama`, `Krishna`, `Arjuna`, `Prahlada`, `Shankara`)
- **`Scripture`** (e.g., `Bhagavad Gita`, `Upanishads`, `Vedas`, `Bhagavatha`)
- **`Metaphor`** (Baba's signature teaching analogies, e.g., *Gold & Ornaments*, *Rope & Snake*, *Ocean & Waves*)

### Key Relationships
- **Structural Hierarchy**:
  - `(Chunk)-[:IN_SECTION]->(Section)-[:PART_OF]->(Vahini)`
  - `(Chunk)-[:NEXT_CHUNK]->(Chunk)` (preserves reading order)
- **Entity Mentions (Exact Paragraph Retrieval)**:
  - `(Chunk)-[:MENTIONS {surface_form, sanskrit_form, role, salience}]->(Concept|Practice|PersonOrDeity|Scripture|Metaphor)`
  - `salience` (`primary` vs `passing`) ensures clicking **Love (Prema)** surfaces paragraphs where Baba *teaches* about Love first, followed by passing references, grouped by Vahini constellation.
- **Semantic & Conceptual Graph (Cross-Vahini Bridges)**:
  - `(Concept)-[:RELATED_TO {relation_type, evidence_chunk_id}]->(Concept)`
    - Controlled relation types: `LEADS_TO`, `OPPOSES`, `REQUIRES`, `MANIFESTS_AS`, `ALLEVIATES`, `PART_OF_PATH`
    - Example: `(Prema)-[:LEADS_TO]->(Prasanthi)`, `(Ahamkara)-[:OPPOSES]->(Jnana)`, `(Dhyana)-[:CULTIVATES]->(Shanti)`
  - `(Metaphor)-[:ILLUSTRATES]->(Concept)`
  - `(PersonOrDeity)-[:EXEMPLIFIES]->(Concept)`

### Hybrid Extraction Pipeline (Why Accuracy Will Be High)
1. **Deterministic Pass**: Glossary + italic-span + `English (Sanskrit)` extraction gives near-100% recall on Sanskrit/English terms without LLM hallucination.
2. **LLM Structured Extraction Pass**: Given each `Chunk` + the pre-detected glossary/italic terms in that chunk, an LLM outputs:
   - Which concepts are *central teachings* (`primary`) vs. *passing mentions*
   - Semantic triples `(Subject)-[RELATION]->(Object)` grounded strictly in that chunk
   - Metaphors/analogies used
3. **Entity Resolution / Canonicalization**: Merge synonyms (`prema` / `love` / `divine love` -> single `Concept` node) using the Glossary + embedding similarity + manual/LLM verification on the top ~300–500 concepts.

---

## 6. Phase 4 — Retrieval & Q&A Engine

Two complementary modes powered by Neo4j (Graph + Vector Index):

1. **Entity / Concept Explorer Mode** (Click `"Love"` / `"Prema"`):
   - Cypher query fetches the canonical `Concept` node, its Glossary definition, related Sanskrit terms, connected concepts (`LEADS_TO`, `OPPOSES`), and **all `Chunk`s** connected via `:MENTIONS`, grouped by the 15 `Vahini` constellations and ranked by `salience` + term frequency.
2. **Ask Baba / GraphRAG Q&A Mode**:
   - Extract entities from the user's question -> match `Concept`/`Person`/`Practice` nodes in Neo4j.
   - Run **hybrid retrieval**: Vector similarity on `Chunk.embedding` + 1–2 hop graph expansion from matched entities (pulling in connected concepts, metaphors, and cross-Vahini verses).
   - Synthesize an answer strictly grounded in retrieved chunks with **clickable citations** (`Vahini Name`, `Chapter/Section`, `Page #`) that highlight the corresponding nodes in the constellation UI.

---

## 7. Phase 5 — Interactive "15 Constellations" UI (Next.js)

### Visual & Interaction Model
- **Macro View ("The Vahini Universe")**:
  - 15 distinct luminous **Constellations** arranged in an orbital / clustered layout, each representing one Vahini.
  - Cross-constellation bridges (golden/subtle arcs) connect shared core concepts (e.g., *Prema*, *Dharma*, *Jnana*, *Atma*) across multiple Vahinis.
- **Semantic Zoom (3 Levels)**:
  1. **Level 1 — Universe**: See all 15 Vahinis, their relative sizes, and major shared themes.
  2. **Level 2 — Constellation Zoom**: Clicking a Vahini (e.g., *Jnana Vahini*) smoothly zooms into its constellation, revealing its Chapters/Sections and top Concepts/Practices/Metaphors as stars.
  3. **Level 3 — Star / Concept Focus**: Clicking any Concept (e.g., *Love / Prema*) anywhere in the graph highlights every Vahini constellation where it appears, shows its Sanskrit forms and Glossary definition, and opens a **Source Reader Drawer** listing every matching paragraph grouped by Vahini with page numbers.
- **Integrated Search & Ask Panel**:
  - Instant search across English & Sanskrit terms (`prema`, `love`, `jnana`, `dhyana`) + an "Ask" drawer that traces the cited constellations and paragraphs visually on the graph.
- **Tech Stack**: Next.js (App Router) + TypeScript + `react-force-graph-2d` / `sigma.js` (or `react-force-graph-3d` / Three.js) + Tailwind CSS + Neo4j (`neo4j-driver`).

---

## 8. Proposed Implementation Milestones

1. **Milestone 1 — Ingestion & Parsing Pipeline (`python`)**: PyMuPDF parser for all 16 PDFs, Glossary harvester, `English (Sanskrit)` extractor, and hierarchical JSONL output for all 15 Vahinis.
2. **Milestone 2 — Neo4j Graph & Entity Extraction**: Spin up Neo4j, run hybrid deterministic + LLM entity/relation extraction, canonicalize concepts, generate embeddings, and load the graph.
3. **Milestone 3 — Backend API**: Endpoints for Universe/Constellation graph data, Concept -> all Paragraphs lookup, and Hybrid GraphRAG Q&A.
4. **Milestone 4 — Next.js Constellation UI**: Interactive zoomable 15-constellation graph, Concept/Paragraph reader drawer, Sanskrit-English glossary badges, and Q&A interface.
