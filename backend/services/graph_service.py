from typing import Any, Dict, List, Optional
from providers.llm_provider import LLMProvider
from providers.neo4j_manager import Neo4jManager


def get_universe() -> Dict[str, Any]:
    """
    Return the macro 15-constellation graph:
    - 15 Vahini constellation nodes with chunk/section/concept counts
    - Top cross-Vahini Concept hubs
    - Vahini <-> Concept hub edges + Vahini <-> Vahini shared-concept bridges
    """
    vahinis = Neo4jManager.execute_read(
        """
        MATCH (v:Vahini)
        OPTIONAL MATCH (v)<-[:PART_OF]-(s:Section)
        OPTIONAL MATCH (s)<-[:IN_SECTION]-(c:Chunk)
        WITH v, count(DISTINCT s) AS section_count, count(DISTINCT c) AS chunk_count
        RETURN v.id AS id, v.name AS name, v.theme AS theme, v.style AS style,
               section_count, chunk_count
        ORDER BY chunk_count DESC
        """
    )

    hub_concepts = Neo4jManager.execute_read(
        """
        MATCH (k:Concept)<-[m:MENTIONS]-(c:Chunk)-[:IN_SECTION]->(:Section)-[:PART_OF]->(v:Vahini)
        WITH k, count(DISTINCT v) AS vahini_count, count(DISTINCT c) AS chunk_count
        WHERE vahini_count >= 3
        RETURN k.id AS id, k.canonical_name AS name, k.sanskrit_terms AS sanskrit_terms,
               k.glossary_definition AS definition, vahini_count, chunk_count
        ORDER BY vahini_count DESC, chunk_count DESC
        LIMIT 35
        """
    )

    hub_ids = [h["id"] for h in hub_concepts]
    links = Neo4jManager.execute_read(
        """
        MATCH (k:Concept)<-[:MENTIONS]-(c:Chunk)-[:IN_SECTION]->(:Section)-[:PART_OF]->(v:Vahini)
        WHERE k.id IN $hub_ids
        RETURN v.id AS source, k.id AS target, count(DISTINCT c) AS weight
        ORDER BY weight DESC
        """,
        {"hub_ids": hub_ids},
    )

    return {
        "vahinis": vahinis,
        "hub_concepts": hub_concepts,
        "links": links,
    }


def get_constellation(vahini_id: str, concept_limit: int = 45) -> Dict[str, Any]:
    """
    Return the zoomed-in constellation for a single Vahini:
    - Vahini root metadata
    - Sections in this Vahini
    - Top Concepts, People/Deities, Scriptures, and Metaphors in this Vahini
    - Section -> Concept edges
    """
    vahini_rows = Neo4jManager.execute_read(
        """
        MATCH (v:Vahini {id: $vahini_id})
        RETURN v.id AS id, v.name AS name, v.theme AS theme, v.style AS style
        """,
        {"vahini_id": vahini_id},
    )
    if not vahini_rows:
        return {"vahini": None, "sections": [], "concepts": [], "links": []}

    sections = Neo4jManager.execute_read(
        """
        MATCH (v:Vahini {id: $vahini_id})<-[:PART_OF]-(s:Section)
        OPTIONAL MATCH (s)<-[:IN_SECTION]-(c:Chunk)
        RETURN s.id AS id, s.title AS title, s.number AS number, s.synopsis AS synopsis,
               count(DISTINCT c) AS chunk_count
        ORDER BY s.id
        """,
        {"vahini_id": vahini_id},
    )

    concepts = Neo4jManager.execute_read(
        """
        MATCH (v:Vahini {id: $vahini_id})<-[:PART_OF]-(:Section)<-[:IN_SECTION]-(c:Chunk)-[m:MENTIONS]->(k:Concept)
        WITH k, count(DISTINCT c) AS chunk_count,
             sum(CASE WHEN m.salience = 'primary' THEN 2 ELSE 1 END) AS score
        RETURN k.id AS id, k.canonical_name AS name, k.sanskrit_terms AS sanskrit_terms,
               k.category AS category, chunk_count, score
        ORDER BY score DESC, chunk_count DESC
        LIMIT $limit
        """,
        {"vahini_id": vahini_id, "limit": concept_limit},
    )

    concept_ids = [c["id"] for c in concepts]
    links = Neo4jManager.execute_read(
        """
        MATCH (v:Vahini {id: $vahini_id})<-[:PART_OF]-(s:Section)<-[:IN_SECTION]-(c:Chunk)-[:MENTIONS]->(k:Concept)
        WHERE k.id IN $concept_ids
        RETURN s.id AS source, k.id AS target, count(DISTINCT c) AS weight
        ORDER BY weight DESC
        LIMIT 250
        """,
        {"vahini_id": vahini_id, "concept_ids": concept_ids},
    )

    return {
        "vahini": vahini_rows[0],
        "sections": sections,
        "concepts": concepts,
        "links": links,
    }


def search_concepts(query: str, limit: int = 20) -> List[Dict[str, Any]]:
    """Search Concepts and PersonOrDeity stars by English or Sanskrit name."""
    q = query.strip()
    if not q:
        return []

    concept_rows = Neo4jManager.execute_read(
        """
        CALL db.index.fulltext.queryNodes('concept_search', $ft_query) YIELD node, score
        OPTIONAL MATCH (node)<-[:MENTIONS]-(c:Chunk)
        RETURN node.id AS id, node.canonical_name AS name,
               node.sanskrit_terms AS sanskrit_terms,
               node.english_aliases AS english_aliases,
               node.glossary_definition AS definition,
               count(DISTINCT c) AS chunk_count, score
        ORDER BY score DESC, chunk_count DESC
        LIMIT $limit
        """,
        {"ft_query": f"{q}*", "limit": limit},
    )
    if not concept_rows:
        concept_rows = Neo4jManager.execute_read(
            """
            MATCH (k:Concept)
            WHERE toLower(k.canonical_name) CONTAINS toLower($q)
               OR toLower(coalesce(k.sanskrit_terms_text, '')) CONTAINS toLower($q)
               OR toLower(coalesce(k.english_aliases_text, '')) CONTAINS toLower($q)
            OPTIONAL MATCH (k)<-[:MENTIONS]-(c:Chunk)
            RETURN k.id AS id, k.canonical_name AS name,
                   k.sanskrit_terms AS sanskrit_terms,
                   k.english_aliases AS english_aliases,
                   k.glossary_definition AS definition,
                   count(DISTINCT c) AS chunk_count, 1.0 AS score
            ORDER BY chunk_count DESC
            LIMIT $limit
            """,
            {"q": q, "limit": limit},
        )

    person_rows = Neo4jManager.execute_read(
        """
        MATCH (p:PersonOrDeity)<-[:MENTIONS]-(c:Chunk)
        WHERE toLower(p.name) CONTAINS toLower($q)
        WITH p, count(DISTINCT c) AS chunk_count
        RETURN p.id AS id, p.name AS name,
               [] AS sanskrit_terms,
               [] AS english_aliases,
               'Person / Deity across the Vahinis' AS definition,
               chunk_count,
               CASE WHEN toLower(p.name) = toLower($q) THEN 10.0 ELSE 2.0 END AS score
        ORDER BY score DESC, chunk_count DESC
        LIMIT $limit
        """,
        {"q": q, "limit": limit},
    )

    scripture_rows = Neo4jManager.execute_read(
        """
        MATCH (sc:Scripture)<-[:CITES]-(c:Chunk)
        WHERE toLower(sc.name) CONTAINS toLower($q)
        WITH sc, count(DISTINCT c) AS chunk_count
        RETURN sc.id AS id, sc.name AS name,
               [] AS sanskrit_terms,
               [] AS english_aliases,
               'Scripture cited in the Vahinis' AS definition,
               chunk_count,
               CASE WHEN toLower(sc.name) = toLower($q) THEN 9.0 ELSE 1.8 END AS score
        ORDER BY score DESC, chunk_count DESC
        LIMIT $limit
        """,
        {"q": q, "limit": limit},
    )

    metaphor_rows = Neo4jManager.execute_read(
        """
        MATCH (m:Metaphor)<-[:USES_METAPHOR]-(c:Chunk)
        WHERE toLower(m.name) CONTAINS toLower($q)
        WITH m, count(DISTINCT c) AS chunk_count
        RETURN m.id AS id, m.name AS name,
               [] AS sanskrit_terms,
               [] AS english_aliases,
               'Teaching metaphor across the Vahinis' AS definition,
               chunk_count,
               CASE WHEN toLower(m.name) = toLower($q) THEN 8.5 ELSE 1.6 END AS score
        ORDER BY score DESC, chunk_count DESC
        LIMIT $limit
        """,
        {"q": q, "limit": limit},
    )

    seen_ids = set()
    merged: List[Dict[str, Any]] = []
    for row in sorted(
        person_rows + scripture_rows + metaphor_rows + concept_rows,
        key=lambda r: (r["score"], r["chunk_count"]),
        reverse=True,
    ):
        if row["id"] not in seen_ids:
            seen_ids.add(row["id"])
            merged.append(row)
        if len(merged) >= limit:
            break
    return merged


def get_concept_paragraphs(
    concept_id: str, vahini_id: Optional[str] = None, limit: int = 120
) -> Dict[str, Any]:
    """
    Fetch a canonical Concept (or PersonOrDeity), its related Concepts, and all
    matching Chunks grouped by Vahini constellation (primary teachings first).
    """
    concept_rows = Neo4jManager.execute_read(
        """
        MATCH (k:Concept {id: $concept_id})
        RETURN k.id AS id, k.canonical_name AS name,
               k.sanskrit_terms AS sanskrit_terms,
               k.english_aliases AS english_aliases,
               k.glossary_definition AS definition,
               k.category AS category
        """,
        {"concept_id": concept_id},
    )
    entity_kind = "concept"
    if not concept_rows:
        concept_rows = Neo4jManager.execute_read(
            """
            MATCH (p:PersonOrDeity {id: $concept_id})
            RETURN p.id AS id, p.name AS name,
                   [] AS sanskrit_terms,
                   [] AS english_aliases,
                   '' AS definition,
                   'person_or_deity' AS category
            """,
            {"concept_id": concept_id},
        )
        if concept_rows:
            entity_kind = "person"
    if not concept_rows:
        concept_rows = Neo4jManager.execute_read(
            """
            MATCH (sc:Scripture {id: $concept_id})
            RETURN sc.id AS id, sc.name AS name,
                   [] AS sanskrit_terms,
                   [] AS english_aliases,
                   'Scripture cited across the Vahinis' AS definition,
                   'scripture' AS category
            """,
            {"concept_id": concept_id},
        )
        if concept_rows:
            entity_kind = "scripture"
    if not concept_rows:
        concept_rows = Neo4jManager.execute_read(
            """
            MATCH (m:Metaphor {id: $concept_id})
            RETURN m.id AS id, m.name AS name,
                   [] AS sanskrit_terms,
                   [] AS english_aliases,
                   'Teaching metaphor across the Vahinis' AS definition,
                   'metaphor' AS category
            """,
            {"concept_id": concept_id},
        )
        if concept_rows:
            entity_kind = "metaphor"
    if not concept_rows:
        return {"concept": None, "related_concepts": [], "vahini_groups": [], "total_chunks": 0}

    related: List[Dict[str, Any]] = []
    metaphors: List[Dict[str, Any]] = []
    scriptures: List[Dict[str, Any]] = []
    if entity_kind == "concept":
        related = Neo4jManager.execute_read(
            """
            MATCH (k:Concept {id: $concept_id})-[r:RELATED_TO]-(other:Concept)
            RETURN other.id AS id, other.canonical_name AS name,
                   r.relation_type AS relation_type,
                   coalesce(r.weight, 1) AS weight,
                   CASE WHEN startNode(r) = k THEN 'outgoing' ELSE 'incoming' END AS direction
            ORDER BY coalesce(r.weight, 1) DESC, other.canonical_name
            LIMIT 12
            """,
            {"concept_id": concept_id},
        )
        metaphors = Neo4jManager.execute_read(
            """
            MATCH (m:Metaphor)-[:ILLUSTRATES]->(k:Concept {id: $concept_id})
            OPTIONAL MATCH (c:Chunk)-[:USES_METAPHOR]->(m)
            RETURN m.id AS id, m.name AS name, count(DISTINCT c) AS chunk_count
            ORDER BY chunk_count DESC, m.name
            LIMIT 10
            """,
            {"concept_id": concept_id},
        )
        scriptures = Neo4jManager.execute_read(
            """
            MATCH (k:Concept {id: $concept_id})<-[:MENTIONS]-(c:Chunk)-[:CITES]->(sc:Scripture)
            RETURN sc.id AS id, sc.name AS name, count(DISTINCT c) AS chunk_count
            ORDER BY chunk_count DESC, sc.name
            LIMIT 10
            """,
            {"concept_id": concept_id},
        )
    elif entity_kind == "person":
        scriptures = Neo4jManager.execute_read(
            """
            MATCH (p:PersonOrDeity {id: $concept_id})<-[:MENTIONS]-(c:Chunk)-[:CITES]->(sc:Scripture)
            RETURN sc.id AS id, sc.name AS name, count(DISTINCT c) AS chunk_count
            ORDER BY chunk_count DESC, sc.name
            LIMIT 10
            """,
            {"concept_id": concept_id},
        )
    elif entity_kind == "metaphor":
        related = Neo4jManager.execute_read(
            """
            MATCH (m:Metaphor {id: $concept_id})-[:ILLUSTRATES]->(k:Concept)
            RETURN k.id AS id, k.canonical_name AS name,
                   'ILLUSTRATES' AS relation_type,
                   1 AS weight,
                   'outgoing' AS direction
            ORDER BY k.canonical_name
            LIMIT 12
            """,
            {"concept_id": concept_id},
        )
    elif entity_kind == "scripture":
        related = Neo4jManager.execute_read(
            """
            MATCH (sc:Scripture {id: $concept_id})<-[:CITES]-(c:Chunk)-[:MENTIONS]->(k:Concept)
            WITH k, count(DISTINCT c) AS weight
            RETURN k.id AS id, k.canonical_name AS name,
                   'CITED_WITH' AS relation_type,
                   weight,
                   'outgoing' AS direction
            ORDER BY weight DESC, k.canonical_name
            LIMIT 12
            """,
            {"concept_id": concept_id},
        )

    if entity_kind == "person":
        chunks = Neo4jManager.execute_read(
            """
            MATCH (c:Chunk)-[:MENTIONS]->(p:PersonOrDeity {id: $concept_id})
            MATCH (c)-[:IN_SECTION]->(s:Section)-[:PART_OF]->(v:Vahini)
            WHERE $vahini_id IS NULL OR v.id = $vahini_id
            RETURN c.id AS chunk_id, c.text AS text, c.chunk_type AS chunk_type,
                   c.page_start AS page_start, c.page_end AS page_end,
                   c.italic_terms AS italic_terms,
                   'primary' AS salience, p.name AS surface_form,
                   s.title AS section_title,
                   v.id AS vahini_id, v.name AS vahini_name
            ORDER BY v.name, c.page_start
            LIMIT $limit
            """,
            {"concept_id": concept_id, "vahini_id": vahini_id, "limit": limit},
        )
    elif entity_kind == "scripture":
        chunks = Neo4jManager.execute_read(
            """
            MATCH (c:Chunk)-[:CITES]->(sc:Scripture {id: $concept_id})
            MATCH (c)-[:IN_SECTION]->(s:Section)-[:PART_OF]->(v:Vahini)
            WHERE $vahini_id IS NULL OR v.id = $vahini_id
            RETURN c.id AS chunk_id, c.text AS text, c.chunk_type AS chunk_type,
                   c.page_start AS page_start, c.page_end AS page_end,
                   c.italic_terms AS italic_terms,
                   'primary' AS salience, sc.name AS surface_form,
                   s.title AS section_title,
                   v.id AS vahini_id, v.name AS vahini_name
            ORDER BY v.name, c.page_start
            LIMIT $limit
            """,
            {"concept_id": concept_id, "vahini_id": vahini_id, "limit": limit},
        )
    elif entity_kind == "metaphor":
        chunks = Neo4jManager.execute_read(
            """
            MATCH (c:Chunk)-[:USES_METAPHOR]->(m:Metaphor {id: $concept_id})
            MATCH (c)-[:IN_SECTION]->(s:Section)-[:PART_OF]->(v:Vahini)
            WHERE $vahini_id IS NULL OR v.id = $vahini_id
            RETURN c.id AS chunk_id, c.text AS text, c.chunk_type AS chunk_type,
                   c.page_start AS page_start, c.page_end AS page_end,
                   c.italic_terms AS italic_terms,
                   'primary' AS salience, m.name AS surface_form,
                   s.title AS section_title,
                   v.id AS vahini_id, v.name AS vahini_name
            ORDER BY v.name, c.page_start
            LIMIT $limit
            """,
            {"concept_id": concept_id, "vahini_id": vahini_id, "limit": limit},
        )
    else:
        chunks = Neo4jManager.execute_read(
            """
            MATCH (c:Chunk)-[m:MENTIONS]->(k:Concept {id: $concept_id})
            MATCH (c)-[:IN_SECTION]->(s:Section)-[:PART_OF]->(v:Vahini)
            WHERE $vahini_id IS NULL OR v.id = $vahini_id
            RETURN c.id AS chunk_id, c.text AS text, c.chunk_type AS chunk_type,
                   c.page_start AS page_start, c.page_end AS page_end,
                   c.italic_terms AS italic_terms,
                   m.salience AS salience, m.surface_form AS surface_form,
                   s.title AS section_title,
                   v.id AS vahini_id, v.name AS vahini_name
            ORDER BY CASE WHEN m.salience = 'primary' THEN 0 ELSE 1 END,
                     v.name, c.page_start
            LIMIT $limit
            """,
            {"concept_id": concept_id, "vahini_id": vahini_id, "limit": limit},
        )

    grouped: Dict[str, Dict[str, Any]] = {}
    for ch in chunks:
        vid = ch["vahini_id"]
        if vid not in grouped:
            grouped[vid] = {
                "vahini_id": vid,
                "vahini_name": ch["vahini_name"],
                "chunks": [],
            }
        grouped[vid]["chunks"].append(ch)

    vahini_groups = sorted(
        grouped.values(), key=lambda g: len(g["chunks"]), reverse=True
    )

    return {
        "concept": concept_rows[0],
        "related_concepts": related,
        "metaphors": metaphors,
        "scriptures": scriptures,
        "vahini_groups": vahini_groups,
        "total_chunks": len(chunks),
    }


def find_concept_path(source_id: str, target_id: str) -> Dict[str, Any]:
    """Find the shortest multi-hop RELATED_TO path (up to 4 hops) between two Concepts."""
    if source_id == target_id:
        return {"found": False, "nodes": [], "steps": []}

    rows = Neo4jManager.execute_read(
        """
        MATCH (a:Concept {id: $source_id}), (b:Concept {id: $target_id}),
              p = shortestPath((a)-[:RELATED_TO*1..4]-(b))
        RETURN [n IN nodes(p) | {id: n.id, name: n.canonical_name}] AS nodes,
               [r IN relationships(p) | {
                   source_id: startNode(r).id,
                   source_name: startNode(r).canonical_name,
                   target_id: endNode(r).id,
                   target_name: endNode(r).canonical_name,
                   relation_type: r.relation_type,
                   weight: coalesce(r.weight, 1)
               }] AS steps
        LIMIT 1
        """,
        {"source_id": source_id, "target_id": target_id},
    )
    if not rows:
        return {"found": False, "nodes": [], "steps": []}
    return {
        "found": True,
        "nodes": rows[0]["nodes"],
        "steps": rows[0]["steps"],
    }


_METAPHOR_EXPLAIN_PROMPT = """You are a reverent, accurate scholar of Sri Sathya Sai Baba's Vahinis.
Explain the meaning of the spiritual metaphor below and how it illustrates the connected concept(s), using ONLY the provided Vahini passages.
Rules:
- Explain the analogy clearly in 2-4 concise sentences.
- Cite the Vahini name, section/chapter, and page number(s) inline, e.g. [Jnana Vahini, Section 4, p. 12].
- If the passages only touch on the metaphor briefly, describe only what is stated without inventing details."""


def explain_metaphor(metaphor_id: str) -> Optional[Dict[str, Any]]:
    """Explain a Metaphor node using the Vahini passages that use it."""
    met_rows = Neo4jManager.execute_read(
        """
        MATCH (m:Metaphor {id: $metaphor_id})
        OPTIONAL MATCH (m)-[:ILLUSTRATES]->(k:Concept)
        RETURN m.id AS id, m.name AS name,
               collect(DISTINCT k.canonical_name) AS illustrates
        LIMIT 1
        """,
        {"metaphor_id": metaphor_id},
    )
    if not met_rows:
        return None
    met = met_rows[0]

    chunks = Neo4jManager.execute_read(
        """
        MATCH (c:Chunk)-[:USES_METAPHOR]->(m:Metaphor {id: $metaphor_id})
        MATCH (c)-[:IN_SECTION]->(s:Section)-[:PART_OF]->(v:Vahini)
        RETURN c.id AS chunk_id, c.text AS text,
               c.page_start AS page_start, c.page_end AS page_end,
               s.title AS section_title, v.id AS vahini_id, v.name AS vahini_name
        ORDER BY v.name, c.page_start
        LIMIT 5
        """,
        {"metaphor_id": metaphor_id},
    )

    if not chunks:
        explanation = f"No passages were found for the metaphor '{met['name']}'."
    else:
        blocks = []
        for idx, ch in enumerate(chunks, start=1):
            pages = (
                f"p. {ch['page_start']}"
                if ch["page_start"] == ch["page_end"]
                else f"pp. {ch['page_start']}–{ch['page_end']}"
            )
            blocks.append(
                f"[{idx}] {ch['vahini_name']} — {ch['section_title']} ({pages}):\n{ch['text']}"
            )
        illustrates_str = ", ".join(met["illustrates"]) if met["illustrates"] else "spiritual truth"
        user_msg = (
            f"Metaphor: {met['name']}\n"
            f"Illustrates: {illustrates_str}\n\n"
            f"Passages:\n\n" + "\n\n---\n\n".join(blocks)
        )
        explanation = LLMProvider().chat(
            system_prompt=_METAPHOR_EXPLAIN_PROMPT,
            user_message=user_msg,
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
            "snippet": ch["text"][:240] + ("..." if len(ch["text"]) > 240 else ""),
        }
        for ch in chunks
    ]
    return {
        "id": met["id"],
        "name": met["name"],
        "illustrates": met["illustrates"],
        "explanation": explanation,
        "citations": citations,
    }


_RELATION_EXPLAIN_PROMPT = """You are a reverent, accurate scholar of Sri Sathya Sai Baba's Vahinis.
Explain the spiritual relationship between the two concepts below using ONLY the provided Vahini passages.
Rules:
- State clearly how the source concept relates to the target concept according to the passages (2-4 concise sentences).
- Cite the Vahini name, section/chapter, and page number(s) inline, e.g. [Jnana Vahini, Section 4, p. 12].
- Preserve Sanskrit terms alongside their English meanings when present.
- If the passages only imply the link indirectly, say so honestly without inventing details."""


def explain_concept_relation(
    source_id: str,
    target_id: str,
    relation_type: str,
) -> Optional[Dict[str, Any]]:
    """Explain a directed Concept -> Concept relationship using its evidence passages."""
    edge_rows = Neo4jManager.execute_read(
        """
        MATCH (a:Concept {id: $source_id})-[r:RELATED_TO {relation_type: $relation_type}]->(b:Concept {id: $target_id})
        RETURN a.id AS src_id, a.canonical_name AS src_name,
               b.id AS tgt_id, b.canonical_name AS tgt_name,
               r.relation_type AS relation_type,
               coalesce(r.weight, 1) AS weight,
               coalesce(r.evidence_chunk_ids, []) AS evidence_chunk_ids
        LIMIT 1
        """,
        {"source_id": source_id, "target_id": target_id, "relation_type": relation_type},
    )
    if not edge_rows:
        return None

    edge = edge_rows[0]
    ev_ids: List[str] = list(edge["evidence_chunk_ids"] or [])[:6]

    chunks = Neo4jManager.execute_read(
        """
        MATCH (c:Chunk)-[:IN_SECTION]->(s:Section)-[:PART_OF]->(v:Vahini)
        WHERE c.id IN $ev_ids
        RETURN c.id AS chunk_id, c.text AS text,
               c.page_start AS page_start, c.page_end AS page_end,
               s.title AS section_title, v.id AS vahini_id, v.name AS vahini_name
        LIMIT 6
        """,
        {"ev_ids": ev_ids},
    )

    # Supplement with co-mention chunks if evidence_chunk_ids is sparse
    if len(chunks) < 3:
        existing_ids = [c["chunk_id"] for c in chunks]
        extra = Neo4jManager.execute_read(
            """
            MATCH (a:Concept {id: $source_id})<-[:MENTIONS]-(c:Chunk)-[:MENTIONS]->(b:Concept {id: $target_id})
            WHERE NOT c.id IN $existing_ids
            MATCH (c)-[:IN_SECTION]->(s:Section)-[:PART_OF]->(v:Vahini)
            RETURN c.id AS chunk_id, c.text AS text,
                   c.page_start AS page_start, c.page_end AS page_end,
                   s.title AS section_title, v.id AS vahini_id, v.name AS vahini_name
            LIMIT $needed
            """,
            {
                "source_id": source_id,
                "target_id": target_id,
                "existing_ids": existing_ids,
                "needed": 4 - len(chunks),
            },
        )
        chunks.extend(extra)

    if not chunks:
        explanation = (
            f"The Knowledge Graph links {edge['src_name']} -[{relation_type}]-> {edge['tgt_name']}, "
            "but no supporting passages were found for this edge."
        )
    else:
        blocks = []
        for idx, ch in enumerate(chunks, start=1):
            pages = (
                f"p. {ch['page_start']}"
                if ch["page_start"] == ch["page_end"]
                else f"pp. {ch['page_start']}–{ch['page_end']}"
            )
            blocks.append(
                f"[{idx}] {ch['vahini_name']} — {ch['section_title']} ({pages}):\n{ch['text']}"
            )
        user_msg = (
            f"Relationship: {edge['src_name']} -[{relation_type}]-> {edge['tgt_name']}\n\n"
            f"Evidence Passages:\n\n" + "\n\n---\n\n".join(blocks)
        )
        explanation = LLMProvider().chat(
            system_prompt=_RELATION_EXPLAIN_PROMPT,
            user_message=user_msg,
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
            "snippet": ch["text"][:240] + ("..." if len(ch["text"]) > 240 else ""),
        }
        for ch in chunks
    ]
    highlighted_vahinis = list(dict.fromkeys(ch["vahini_id"] for ch in chunks))

    return {
        "source": {"id": edge["src_id"], "name": edge["src_name"]},
        "target": {"id": edge["tgt_id"], "name": edge["tgt_name"]},
        "relation_type": edge["relation_type"],
        "weight": edge["weight"],
        "explanation": explanation,
        "citations": citations,
        "highlighted_vahinis": highlighted_vahinis,
    }
