import logging
import re
from typing import Any, Dict, Iterator, List, Optional, Set, Tuple

from backend.services.graph_service import search_concepts
from guardrails.engine import apply_output_guardrail, evaluate_input_guardrail
from ingestion.config import VAHINI_SPECS
from providers.embedding_provider import EmbeddingProvider
from providers.llm_provider import LLMProvider
from providers.neo4j_manager import Neo4jManager

logger = logging.getLogger(__name__)

_QA_SYSTEM_PROMPT = """You are a reverent, accurate research assistant for Sri Sathya Sai Baba's Vahinis.
Answer the user's question using ONLY the provided Vahini passages (and use the prior conversation summary/turns only to understand what the seeker is referring to).
Rules:
- Cite the Vahini name, section/chapter, and page number(s) inline when referencing a teaching, e.g. [Prema Vahini, Section 12, p. 18].
- Preserve key Sanskrit terms alongside their English meanings when present in the passages.
- Only reference Knowledge Graph concept relationships when they are directly corroborated by the provided passages.
- Synthesize across multiple Vahinis when relevant passages are provided.
- Build naturally on prior turns when the user asks follow-up questions without repeating everything already covered.
- If the provided passages do not contain enough information to answer, say so honestly instead of inventing details."""

COMPACT_THRESHOLD_TURNS = 20  # 10 user + assistant rounds
KEEP_RECENT_TURNS = 6         # keep last 3 rounds verbatim after compaction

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


def _apply_vahini_diversity(
    chunks: List[Dict[str, Any]],
    top_k: int,
    max_per_vahini: Optional[int],
) -> List[Dict[str, Any]]:
    """Cap chunks per Vahini so cross-Vahini queries surface multiple constellations."""
    if not max_per_vahini or max_per_vahini <= 0:
        return chunks[:top_k]

    selected: List[Dict[str, Any]] = []
    overflow: List[Dict[str, Any]] = []
    counts: Dict[str, int] = {}

    for ch in chunks:
        vid = ch.get("vahini_id") or ""
        if counts.get(vid, 0) < max_per_vahini:
            counts[vid] = counts.get(vid, 0) + 1
            selected.append(ch)
        else:
            overflow.append(ch)
        if len(selected) >= top_k:
            return selected

    for ch in overflow:
        if len(selected) >= top_k:
            break
        selected.append(ch)
    return selected


def _merge_hybrid_results(
    vector_chunks: List[Dict[str, Any]],
    graph_chunks: List[Dict[str, Any]],
    top_k: int,
    max_per_vahini: Optional[int] = None,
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
    for cid in ranked_ids:
        item = dict(by_id[cid])
        item["score"] = round(scores[cid], 6)
        merged.append(item)
    return _apply_vahini_diversity(merged, top_k=top_k, max_per_vahini=max_per_vahini)


def _infer_vahini_filter(question: str) -> Optional[List[str]]:
    """If the question explicitly names one or more Vahinis, focus retrieval on them."""
    q_low = question.lower()
    matched = [
        spec.vahini_id
        for spec in VAHINI_SPECS
        if spec.name.lower() in q_low or spec.vahini_id.replace("_", " ") in q_low
    ]
    return matched or None


def _format_conversation_context(
    history: List[Dict[str, str]],
    compacted_summary: Optional[str],
    max_turns: int = 8,
) -> str:
    parts: List[str] = []
    if compacted_summary:
        parts.append(f"Earlier Conversation Summary:\n{compacted_summary.strip()}")
    recent = history[-max_turns:] if history else []
    if recent:
        lines = []
        for turn in recent:
            label = "Seeker" if turn.get("role") == "user" else "Guide"
            content = (turn.get("content") or "").strip()
            if len(content) > 600:
                content = content[:600] + "..."
            lines.append(f"{label}: {content}")
        parts.append("Recent Conversation:\n" + "\n".join(lines))
    return "\n\n".join(parts)


def _contextualize_question(
    question: str,
    history: List[Dict[str, str]],
    compacted_summary: Optional[str],
) -> str:
    """Rewrite follow-up questions into a standalone search query using prior context."""
    if not history and not compacted_summary:
        return question
    conv_ctx = _format_conversation_context(history, compacted_summary, max_turns=6)
    try:
        rewritten = LLMProvider().chat(
            system_prompt=(
                "Rewrite the seeker's latest question into a concise, standalone search query "
                "for retrieving passages from Sri Sathya Sai Baba's Vahinis. Resolve pronouns "
                "(it, that, this, they, the second point) using the conversation context. "
                "Return ONLY the rewritten standalone question, nothing else."
            ),
            user_message=f"{conv_ctx}\n\nLatest Question: {question}",
            temperature=0.0,
        )
        cleaned = (rewritten or "").strip()
        return cleaned if cleaned else question
    except Exception as e:
        logger.warning(f"Query contextualization failed, using raw question: {e}")
        return question


def _compact_history(
    compacted_summary: Optional[str],
    turns_to_compact: List[Dict[str, str]],
) -> Optional[str]:
    """Compact older Q&A turns into a dense memory block to prevent context rot."""
    if not turns_to_compact:
        return compacted_summary
    formatted = _format_conversation_context(
        turns_to_compact, compacted_summary, max_turns=len(turns_to_compact)
    )
    try:
        summary = LLMProvider().chat(
            system_prompt=(
                "Compress the conversation history into a concise, factual memory (under 220 words) "
                "for an ongoing VahiniVerse study session. Preserve: (1) all questions asked and "
                "key teachings/answers given, (2) exact Sanskrit/English concepts and Vahini names "
                "discussed, and (3) the seeker's current thread of inquiry. Omit filler."
            ),
            user_message=formatted,
            temperature=0.0,
        )
        return (summary or "").strip() or compacted_summary
    except Exception as e:
        logger.warning(f"History compaction failed, keeping previous summary: {e}")
        return compacted_summary


def _prepare_rag_state(
    question: str,
    vahini_filter: Optional[List[str]] = None,
    top_k: int = 8,
    history: Optional[List[Dict[str, str]]] = None,
    compacted_summary: Optional[str] = None,
    use_guardrails: bool = True,
) -> Tuple[Optional[Dict[str, Any]], Optional[Dict[str, Any]]]:
    """Run guardrails, compaction, and hybrid retrieval; return (early_response, prompt_bundle)."""
    hist = history or []

    if use_guardrails:
        input_guard = evaluate_input_guardrail(
            question=question,
            history=hist,
            compacted_summary=compacted_summary,
        )
        if not input_guard["allowed"]:
            return (
                {
                    "answer": input_guard["refusal"],
                    "citations": [],
                    "highlighted_vahinis": [],
                    "retrieval_mode": "guardrail_blocked",
                    "guardrail_triggered": True,
                    "guardrail_reason": input_guard["reason"],
                    "compacted_summary": compacted_summary,
                    "compacted": False,
                },
                None,
            )

    was_compacted = False
    active_summary = compacted_summary
    active_history = hist

    # Compact older rounds once conversation reaches 10+ rounds (20+ turns)
    if len(hist) >= COMPACT_THRESHOLD_TURNS:
        older_turns = hist[:-KEEP_RECENT_TURNS]
        active_summary = _compact_history(compacted_summary, older_turns)
        active_history = hist[-KEEP_RECENT_TURNS:]
        was_compacted = True

    retrieval_query = _contextualize_question(question, active_history, active_summary)
    effective_filter = (
        vahini_filter if vahini_filter is not None else _infer_vahini_filter(retrieval_query)
    )
    vector_chunks = _vector_retrieve(
        retrieval_query, top_k=top_k, vahini_filter=effective_filter
    )
    seed_concepts = _find_seed_concepts(retrieval_query, vector_chunks)
    graph_chunks, relation_lines = _graph_expand_and_retrieve(
        seed_concepts, top_k=top_k, vahini_filter=effective_filter
    )

    max_per_vahini = 2 if effective_filter is None else None
    if vector_chunks and graph_chunks:
        chunks = _merge_hybrid_results(
            vector_chunks, graph_chunks, top_k=top_k, max_per_vahini=max_per_vahini
        )
        retrieval_mode = "hybrid_vector_graph"
    elif vector_chunks:
        chunks = _apply_vahini_diversity(vector_chunks, top_k=top_k, max_per_vahini=max_per_vahini)
        retrieval_mode = "vector_only"
    elif graph_chunks:
        chunks = _apply_vahini_diversity(graph_chunks, top_k=top_k, max_per_vahini=max_per_vahini)
        retrieval_mode = "concept_graph_fallback"
    else:
        chunks = []
        retrieval_mode = "no_hits"

    if not chunks:
        return (
            {
                "answer": "I could not find relevant passages in the Vahinis for that question.",
                "citations": [],
                "highlighted_vahinis": [],
                "retrieval_mode": retrieval_mode,
                "guardrail_triggered": False,
                "guardrail_reason": None,
                "compacted_summary": active_summary,
                "compacted": was_compacted,
            },
            None,
        )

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

    conv_section = _format_conversation_context(active_history, active_summary)
    conv_block = f"{conv_section}\n\n" if conv_section else ""

    user_prompt = (
        f"{conv_block}"
        f"Current Question: {question}\n\n"
        f"{kg_section}"
        f"Passages:\n\n" + "\n\n---\n\n".join(context_blocks)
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

    return (
        None,
        {
            "user_prompt": user_prompt,
            "citations": citations,
            "highlighted_vahinis": highlighted_vahinis,
            "retrieval_mode": retrieval_mode,
            "compacted_summary": active_summary,
            "compacted": was_compacted,
        },
    )


def ask_question(
    question: str,
    vahini_filter: Optional[List[str]] = None,
    top_k: int = 8,
    history: Optional[List[Dict[str, str]]] = None,
    compacted_summary: Optional[str] = None,
    use_guardrails: bool = True,
) -> Dict[str, Any]:
    early, bundle = _prepare_rag_state(
        question=question,
        vahini_filter=vahini_filter,
        top_k=top_k,
        history=history,
        compacted_summary=compacted_summary,
        use_guardrails=use_guardrails,
    )
    if early is not None:
        return early

    assert bundle is not None
    answer = LLMProvider().chat(
        system_prompt=_QA_SYSTEM_PROMPT,
        user_message=bundle["user_prompt"],
        temperature=0.2,
    )

    guardrail_triggered = False
    guardrail_reason: Optional[str] = None
    if use_guardrails:
        output_guard = apply_output_guardrail(answer, bundle["citations"])
        answer = output_guard["answer"]
        guardrail_triggered = bool(output_guard["modified"])
        guardrail_reason = output_guard["reason"]

    return {
        "answer": answer,
        "citations": bundle["citations"],
        "highlighted_vahinis": bundle["highlighted_vahinis"],
        "retrieval_mode": bundle["retrieval_mode"],
        "guardrail_triggered": guardrail_triggered,
        "guardrail_reason": guardrail_reason,
        "compacted_summary": bundle["compacted_summary"],
        "compacted": bundle["compacted"],
    }


def ask_question_stream(
    question: str,
    vahini_filter: Optional[List[str]] = None,
    top_k: int = 8,
    history: Optional[List[Dict[str, str]]] = None,
    compacted_summary: Optional[str] = None,
    use_guardrails: bool = True,
) -> Iterator[Dict[str, Any]]:
    """Stream retrieval metadata, answer token deltas, and final guardrail-checked response."""
    early, bundle = _prepare_rag_state(
        question=question,
        vahini_filter=vahini_filter,
        top_k=top_k,
        history=history,
        compacted_summary=compacted_summary,
        use_guardrails=use_guardrails,
    )
    if early is not None:
        yield {"type": "done", **early}
        return

    assert bundle is not None
    yield {
        "type": "metadata",
        "citations": bundle["citations"],
        "highlighted_vahinis": bundle["highlighted_vahinis"],
        "retrieval_mode": bundle["retrieval_mode"],
        "compacted_summary": bundle["compacted_summary"],
        "compacted": bundle["compacted"],
    }

    chunks_out: List[str] = []
    for delta in LLMProvider().chat_stream(
        system_prompt=_QA_SYSTEM_PROMPT,
        user_message=bundle["user_prompt"],
        temperature=0.2,
    ):
        chunks_out.append(delta)
        yield {"type": "delta", "delta": delta}

    answer = "".join(chunks_out)
    guardrail_triggered = False
    guardrail_reason: Optional[str] = None
    if use_guardrails:
        output_guard = apply_output_guardrail(answer, bundle["citations"])
        answer = output_guard["answer"]
        guardrail_triggered = bool(output_guard["modified"])
        guardrail_reason = output_guard["reason"]

    yield {
        "type": "done",
        "answer": answer,
        "citations": bundle["citations"],
        "highlighted_vahinis": bundle["highlighted_vahinis"],
        "retrieval_mode": bundle["retrieval_mode"],
        "guardrail_triggered": guardrail_triggered,
        "guardrail_reason": guardrail_reason,
        "compacted_summary": bundle["compacted_summary"],
        "compacted": bundle["compacted"],
    }
