from typing import Any, Dict, List, Optional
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
    """Search Concepts by English or Sanskrit name using full-text index with fallback."""
    q = query.strip()
    if not q:
        return []

    rows = Neo4jManager.execute_read(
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
    if rows:
        return rows

    return Neo4jManager.execute_read(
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


def get_concept_paragraphs(
    concept_id: str, vahini_id: Optional[str] = None, limit: int = 120
) -> Dict[str, Any]:
    """
    Fetch a canonical Concept, its related Concepts, and all matching Chunks
    grouped by Vahini constellation (primary teachings first).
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
    if not concept_rows:
        return {"concept": None, "related_concepts": [], "vahini_groups": [], "total_chunks": 0}

    related = Neo4jManager.execute_read(
        """
        MATCH (k:Concept {id: $concept_id})-[r:RELATED_TO]-(other:Concept)
        RETURN other.id AS id, other.canonical_name AS name,
               r.relation_type AS relation_type,
               CASE WHEN startNode(r) = k THEN 'outgoing' ELSE 'incoming' END AS direction
        LIMIT 20
        """,
        {"concept_id": concept_id},
    )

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
        "vahini_groups": vahini_groups,
        "total_chunks": len(chunks),
    }
