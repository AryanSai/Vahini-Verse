import logging
import re
from typing import Any, Dict, List, Optional, Set, Tuple

from backend.services.graph_service import search_concepts
from ingestion.config import VAHINI_SPECS
from providers.embedding_provider import EmbeddingProvider
from providers.llm_provider import LLMProvider
from providers.neo4j_manager import Neo4jManager

logger = logging.getLogger(__name__)

_QA_SYSTEM_PROMPT = """You are a reverent, accurate research assistant for Sri Sathya Sai Baba's Vahinis.
Answer the user's question using ONLY the provided Vahini passages.
Rules:
- Cite the Vahini name, section/chapter, and page number(s) inline when referencing a teaching, e.g. [Prema Vahini, Section 12, p. 18].
- Preserve key Sanskrit terms alongside their English meanings when present in the passages.
- Only reference Knowledge Graph concept relationships when they are directly corroborated by the provided passages.
- Synthesize across multiple Vahinis when relevant passages are provided.
- If the provided passages do not contain enough information to answer, say so honestly instead of inventing details."""

_STOPWORDS: Set[str] = {
    "what", "does", "how", "why", "when", "where", "which", "who", "whom",
    "about", "between", "according", "teach", "teaches", "taught", "say",
    "says", "said", "mean", "means", "explain", "describe", "compare",
    "relationship", "relation", "with", "from", "that", "this", "these",
    "those", "their", "there", "have", "has", "had", "into", "onto",
    "baba", "sathya", "sai", "vahini", "vahinis",
}


def _extract_query_terms(question: str) -> List[str]:
    tokens = re.findall(r"[A-Za-z][A-Za-z-]{2,}", question.lower())
    seen: Set[str] = set()
    terms: List[str] = []
    for tok in tokens:
        if tok not in _STOPWORDS and tok not in seen:
            seen.add(tok)
            terms.append(tok)
    return terms[:6]


def _vector_retrieve(
    question: str, top_k: int, vahini_filter: Optional[List[str]]
) -> List[Dict[str, Any]]:
    try:
        emb = EmbeddingProvider().embed_text(question)
    except Exception as e:
        logger.warning(f"Embedding unavailable for Q&A, falling back to concept search: {e}")
        return []

    try:
        rows = Neo4jManager.execute_read(
            """
            CALL db.index.vector.queryNodes('chunk_embedding_index', $k, $embedding)
            YIELD node AS c, score
            MATCH (c)-[:IN_SECTION]->(s:Section)-[:PART_OF]->(v:Vahini)
            WHERE $vahini_filter IS NULL OR v.id IN $vahini_filter
            OPTIONAL MATCH (c)-[m:MENTIONS {salience: 'primary'}]->(k:Concept)
            RETURN c.id AS chunk_id, c.text AS text, c.chunk_type AS chunk_type,
                   c.page_start AS page_start, c.page_end AS page_end,
                   s.title AS section_title, v.id AS vahini_id, v.name AS vahini_name,
                   collect(DISTINCT k.id) AS primary_concept_ids,
                   score
            ORDER BY score DESC
            LIMIT $limit
            """,
            {
                "k": top_k * 4 if vahini_filter else top_k * 2,
                "embedding": emb,
                "vahini_filter": vahini_filter,
                "limit": top_k,
            },
        )
        return rows
    except Exception as e:
        logger.warning(f"Vector index query failed, falling back to concept search: {e}")
        return []


def _find_seed_concepts(
    question: str, vector_chunks: List[Dict[str, Any]]
) -> List[str]:
    concept_ids: List[str] = []
    for term in _extract_query_terms(question):
        try:
            for hit in search_concepts(term, limit=2):
                if hit["id"] not in concept_ids:
                    concept_ids.append(hit["id"])
        except Exception as e:
            logger.debug(f"Concept search failed for '{term}': {e}")

    for ch in vector_chunks[:4]:
        for cid in ch.get("primary_concept_ids") or []:
            if cid and cid not in concept_ids:
                concept_ids.append(cid)
    return concept_ids[:8]


def _graph_expand_and_retrieve(
    seed_concept_ids: List[str],
    top_k: int,
    vahini_filter: Optional[List[str]],
) -> Tuple[List[Dict[str, Any]], List[str]]:
    """Traverse 1-hop Concept relations and retrieve supporting chunks across Vahinis."""
    if not seed_concept_ids:
        return [], []

    triples = Neo4jManager.execute_read(
        """
        MATCH (a:Concept)-[r:RELATED_TO]-(b:Concept)
        WHERE a.id IN $seed_ids
        RETURN DISTINCT a.canonical_name AS src, r.relation_type AS rel,
               b.canonical_name AS tgt, b.id AS neighbor_id,
               coalesce(r.weight, 1) AS weight
        ORDER BY weight DESC
        LIMIT 12
        """,
        {"seed_ids": seed_concept_ids},
    )

    relation_lines = [
        f"- {t['src']} -[{t['rel']}]-> {t['tgt']}"
        for t in triples
    ]
    expanded_ids = list(dict.fromkeys(
        seed_concept_ids + [t["neighbor_id"] for t in triples[:6] if t.get("neighbor_id")]
    ))

    graph_chunks = Neo4jManager.execute_read(
        """
        MATCH (c:Chunk)-[m:MENTIONS]->(k:Concept)
        WHERE k.id IN $concept_ids
        MATCH (c)-[:IN_SECTION]->(s:Section)-[:PART_OF]->(v:Vahini)
        WHERE $vahini_filter IS NULL OR v.id IN $vahini_filter
        WITH c, s, v,
             count(DISTINCT k) AS matched_concepts,
             sum(CASE
                   WHEN k.id IN $seed_ids AND m.salience = 'primary' THEN 3.0
                   WHEN k.id IN $seed_ids THEN 1.5
                   WHEN m.salience = 'primary' THEN 1.0
                   ELSE 0.5
                 END) AS raw_score
        RETURN c.id AS chunk_id, c.text AS text, c.chunk_type AS chunk_type,
               c.page_start AS page_start, c.page_end AS page_end,
               s.title AS section_title, v.id AS vahini_id, v.name AS vahini_name,
               toFloat(raw_score) AS score
        ORDER BY matched_concepts DESC, score DESC
        LIMIT $limit
        """,
        {
            "concept_ids": expanded_ids,
            "seed_ids": seed_concept_ids,
            "vahini_filter": vahini_filter,
            "limit": top_k,
        },
    )
    return graph_chunks, relation_lines


def _merge_hybrid_results(
    vector_chunks: List[Dict[str, Any]],
    graph_chunks: List[Dict[str, Any]],
    top_k: int,
) -> List[Dict[str, Any]]:
    """Combine vector and graph rankings using Reciprocal Rank Fusion (RRF)."""
    rrf_k = 60.0
    scores: Dict[str, float] = {}
    by_id: Dict[str, Dict[str, Any]] = {}

    for rank, ch in enumerate(vector_chunks):
        cid = ch["chunk_id"]
        by_id[cid] = ch
        scores[cid] = scores.get(cid, 0.0) + 1.2 / (rrf_k + rank + 1)

    for rank, ch in enumerate(graph_chunks):
        cid = ch["chunk_id"]
        if cid not in by_id:
            by_id[cid] = ch
        scores[cid] = scores.get(cid, 0.0) + 1.0 / (rrf_k + rank + 1)

    ranked_ids = sorted(scores.keys(), key=lambda cid: scores[cid], reverse=True)
    merged: List[Dict[str, Any]] = []
    for cid in ranked_ids[:top_k]:
        item = dict(by_id[cid])
        item["score"] = round(scores[cid], 6)
        merged.append(item)
    return merged


def _infer_vahini_filter(question: str) -> Optional[List[str]]:
    """If the question explicitly names one or more Vahinis, focus retrieval on them."""
    q_low = question.lower()
    matched = [
        spec.vahini_id
        for spec in VAHINI_SPECS
        if spec.name.lower() in q_low or spec.vahini_id.replace("_", " ") in q_low
    ]
    return matched or None


def ask_question(
    question: str,
    vahini_filter: Optional[List[str]] = None,
    top_k: int = 8,
) -> Dict[str, Any]:
    effective_filter = vahini_filter if vahini_filter is not None else _infer_vahini_filter(question)
    vector_chunks = _vector_retrieve(question, top_k=top_k, vahini_filter=effective_filter)
    seed_concepts = _find_seed_concepts(question, vector_chunks)
    graph_chunks, relation_lines = _graph_expand_and_retrieve(
        seed_concepts, top_k=top_k, vahini_filter=effective_filter
    )

    if vector_chunks and graph_chunks:
        chunks = _merge_hybrid_results(vector_chunks, graph_chunks, top_k=top_k)
        retrieval_mode = "hybrid_vector_graph"
    elif vector_chunks:
        chunks = vector_chunks[:top_k]
        retrieval_mode = "vector_only"
    elif graph_chunks:
        chunks = graph_chunks[:top_k]
        retrieval_mode = "concept_graph_fallback"
    else:
        chunks = []
        retrieval_mode = "no_hits"

    if not chunks:
        return {
            "answer": "I could not find relevant passages in the Vahinis for that question.",
            "citations": [],
            "highlighted_vahinis": [],
            "retrieval_mode": retrieval_mode,
        }

    context_blocks = []
    for idx, ch in enumerate(chunks, start=1):
        pages = (
            f"p. {ch['page_start']}"
            if ch["page_start"] == ch["page_end"]
            else f"pp. {ch['page_start']}–{ch['page_end']}"
        )
        context_blocks.append(
            f"[{idx}] {ch['vahini_name']} — {ch['section_title']} ({pages}):\n{ch['text']}"
        )

    kg_section = ""
    if relation_lines:
        kg_section = "Knowledge Graph Concept Relationships:\n" + "\n".join(relation_lines) + "\n\n"

    user_prompt = (
        f"Question: {question}\n\n"
        f"{kg_section}"
        f"Passages:\n\n" + "\n\n---\n\n".join(context_blocks)
    )
    answer = LLMProvider().chat(
        system_prompt=_QA_SYSTEM_PROMPT,
        user_message=user_prompt,
        temperature=0.2,
    )

    citations = [
        {
            "chunk_id": ch["chunk_id"],
            "vahini_id": ch["vahini_id"],
            "vahini_name": ch["vahini_name"],
            "section_title": ch["section_title"],
            "page_start": ch["page_start"],
            "page_end": ch["page_end"],
            "text": ch["text"],
            "snippet": ch["text"][:260] + ("..." if len(ch["text"]) > 260 else ""),
            "score": ch.get("score", 0.0),
        }
        for ch in chunks
    ]
    highlighted_vahinis = list(dict.fromkeys(ch["vahini_id"] for ch in chunks))

    return {
        "answer": answer,
        "citations": citations,
        "highlighted_vahinis": highlighted_vahinis,
        "retrieval_mode": retrieval_mode,
    }
