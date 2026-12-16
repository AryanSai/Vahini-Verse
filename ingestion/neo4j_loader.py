import json
import logging
import re
from typing import Any, Dict, List

from ingestion.canonicalizer import CanonicalConcept, build_canonical_concepts
from ingestion.config import ARTIFACTS_DIR, CHUNKS_DIR, EXTRACTED_DIR, VAHINI_SPECS
from ingestion.embedder import load_embeddings_map
from ingestion.entity_extractor import ChunkExtractionRecord, load_canonical_glossary
from ingestion.schemas import Chunk, SectionInfo
from providers.neo4j_manager import Neo4jManager

logger = logging.getLogger(__name__)

BATCH_SIZE = 150


_INVALID_PERSONS = {
    "me", "he", "she", "him", "her", "we", "us", "they", "them", "you", "it",
    "who", "whom", "one", "man", "men", "people",
}


_POSITIVE_VIRTUES = {
    "love_prema", "wisdom_jnana", "peace_prasanthi", "righteousness_dharma",
    "truth_sathya", "nonviolence_ahimsa", "devotion_bhakti", "liberation_moksha",
    "self_atma", "bliss_ananda", "grace_anugraha", "detachment_vairagya",
    "discrimination_viveka", "meditation_dhyana", "service_seva",
    "surrender_saranagathi", "faith_sraddha", "compassion_daya",
    "purity_suddhi", "humility_vinaya", "self_realization",
}


def _batched(items: List[Dict[str, Any]], size: int = BATCH_SIZE):
    for i in range(0, len(items), size):
        yield items[i : i + size]


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", text.strip().lower()).strip("_")[:64] or "entity"


def ensure_schema(embedding_dim: int | None = None) -> None:
    """Create uniqueness constraints, full-text index, and optional vector index."""
    constraints = [
        "CREATE CONSTRAINT vahini_id IF NOT EXISTS FOR (v:Vahini) REQUIRE v.id IS UNIQUE",
        "CREATE CONSTRAINT section_id IF NOT EXISTS FOR (s:Section) REQUIRE s.id IS UNIQUE",
        "CREATE CONSTRAINT chunk_id IF NOT EXISTS FOR (c:Chunk) REQUIRE c.id IS UNIQUE",
        "CREATE CONSTRAINT concept_id IF NOT EXISTS FOR (k:Concept) REQUIRE k.id IS UNIQUE",
        "CREATE CONSTRAINT person_id IF NOT EXISTS FOR (p:PersonOrDeity) REQUIRE p.id IS UNIQUE",
        "CREATE CONSTRAINT scripture_id IF NOT EXISTS FOR (sc:Scripture) REQUIRE sc.id IS UNIQUE",
        "CREATE CONSTRAINT metaphor_id IF NOT EXISTS FOR (m:Metaphor) REQUIRE m.id IS UNIQUE",
    ]
    for cypher in constraints:
        Neo4jManager.execute_write(cypher)

    Neo4jManager.execute_write(
        """
        CREATE FULLTEXT INDEX concept_search IF NOT EXISTS
        FOR (k:Concept)
        ON EACH [k.canonical_name, k.sanskrit_terms_text, k.english_aliases_text, k.glossary_definition]
        """
    )

    if embedding_dim:
        Neo4jManager.execute_write(
            f"""
            CREATE VECTOR INDEX chunk_embedding_index IF NOT EXISTS
            FOR (c:Chunk) ON (c.embedding)
            OPTIONS {{
              indexConfig: {{
                `vector.dimensions`: {int(embedding_dim)},
                `vector.similarity_function`: 'cosine'
              }}
            }}
            """
        )


def load_graph_to_neo4j(vahini_filter: List[str] | None = None) -> None:
    """Load Vahinis, Sections, Chunks, Concepts, Entities, and Relationships into Neo4j."""
    Neo4jManager.verify_connectivity()

    # Load or build canonical concepts
    cc_path = ARTIFACTS_DIR / "canonical_concepts.json"
    if cc_path.exists():
        raw_cc = json.loads(cc_path.read_text(encoding="utf-8"))
        concepts = {
            k: CanonicalConcept.model_validate(v)
            for k, v in raw_cc["concepts"].items()
        }
        alias_to_id: Dict[str, str] = raw_cc["alias_to_id"]
    else:
        concepts, alias_to_id = build_canonical_concepts()

    glossary = load_canonical_glossary()
    specs = [
        s for s in VAHINI_SPECS if not vahini_filter or s.vahini_id in vahini_filter
    ]

    # Detect embedding dimension if any embeddings exist
    embedding_dim = None
    for spec in specs:
        emb_map = load_embeddings_map(spec.vahini_id)
        if emb_map:
            embedding_dim = len(next(iter(emb_map.values())))
            break

    ensure_schema(embedding_dim=embedding_dim)

    if not vahini_filter:
        Neo4jManager.execute_write("MATCH ()-[r:RELATED_TO]->() DELETE r")
        logger.info("Cleared existing RELATED_TO edges for idempotent weight calculation.")

    # 1. Upsert 15 Vahini Constellation nodes
    vahini_rows = [
        {
            "id": s.vahini_id,
            "name": s.name,
            "theme": s.theme,
            "style": s.style,
        }
        for s in specs
    ]
    Neo4jManager.execute_write(
        """
        UNWIND $rows AS row
        MERGE (v:Vahini {id: row.id})
        SET v.name = row.name,
            v.theme = row.theme,
            v.style = row.style
        """,
        {"rows": vahini_rows},
    )
    logger.info(f"Upserted {len(vahini_rows)} Vahini constellation nodes.")

    # 2. Upsert Concept nodes (only those referenced or in curated/glossary)
    used_concept_ids = set()
    concept_rows = [
        {
            "id": c.concept_id,
            "canonical_name": c.canonical_name,
            "sanskrit_terms": c.sanskrit_terms,
            "english_aliases": c.english_aliases,
            "sanskrit_terms_text": " ".join(c.sanskrit_terms),
            "english_aliases_text": " ".join(c.english_aliases),
            "glossary_definition": c.glossary_definition,
            "category": c.category,
        }
        for c in concepts.values()
    ]
    for batch in _batched(concept_rows):
        Neo4jManager.execute_write(
            """
            UNWIND $rows AS row
            MERGE (k:Concept {id: row.id})
            SET k.canonical_name = row.canonical_name,
                k.sanskrit_terms = row.sanskrit_terms,
                k.english_aliases = row.english_aliases,
                k.sanskrit_terms_text = row.sanskrit_terms_text,
                k.english_aliases_text = row.english_aliases_text,
                k.glossary_definition = row.glossary_definition,
                k.category = row.category
            """,
            {"rows": batch},
        )
    logger.info(f"Upserted {len(concept_rows)} canonical Concept nodes.")

    # 3. Per-Vahini Sections, Chunks, Mentions, Entities & Relations
    for spec in specs:
        sec_path = CHUNKS_DIR / f"{spec.vahini_id}_sections.json"
        chunks_path = CHUNKS_DIR / f"{spec.vahini_id}.jsonl"
        ext_path = EXTRACTED_DIR / f"{spec.vahini_id}.jsonl"

        if not chunks_path.exists():
            logger.warning(f"Skipping {spec.vahini_id}: no chunks file.")
            continue

        sections = (
            [SectionInfo.model_validate(s) for s in json.loads(sec_path.read_text(encoding="utf-8"))]
            if sec_path.exists()
            else []
        )
        chunks = [
            Chunk.model_validate_json(line)
            for line in chunks_path.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        extractions: Dict[str, ChunkExtractionRecord] = {}
        if ext_path.exists():
            for line in ext_path.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    rec = ChunkExtractionRecord.model_validate_json(line)
                    extractions[rec.chunk_id] = rec
        emb_map = load_embeddings_map(spec.vahini_id)

        # Sections
        sec_rows = [
            {
                "id": s.section_id,
                "vahini_id": s.vahini_id,
                "title": s.title,
                "number": s.number or "",
                "synopsis": s.synopsis or "",
            }
            for s in sections
        ]
        for batch in _batched(sec_rows):
            Neo4jManager.execute_write(
                """
                UNWIND $rows AS row
                MERGE (s:Section {id: row.id})
                SET s.title = row.title,
                    s.number = row.number,
                    s.synopsis = row.synopsis
                WITH s, row
                MATCH (v:Vahini {id: row.vahini_id})
                MERGE (s)-[:PART_OF]->(v)
                """,
                {"rows": batch},
            )

        # Chunks + NEXT_CHUNK
        chunk_rows = []
        next_rows = []
        for idx, c in enumerate(chunks):
            row = {
                "id": c.chunk_id,
                "vahini_id": c.vahini_id,
                "vahini_name": c.vahini_name,
                "section_id": c.section_id,
                "section_title": c.section_title,
                "subsection_title": c.subsection_title or "",
                "chunk_type": c.chunk_type,
                "text": c.text,
                "page_start": c.page_start,
                "page_end": c.page_end,
                "italic_terms": c.italic_terms,
                "token_estimate": c.token_estimate,
                "embedding": emb_map.get(c.chunk_id),
            }
            chunk_rows.append(row)
            if idx > 0:
                next_rows.append({"prev_id": chunks[idx - 1].chunk_id, "next_id": c.chunk_id})

        for batch in _batched(chunk_rows):
            Neo4jManager.execute_write(
                """
                UNWIND $rows AS row
                MERGE (c:Chunk {id: row.id})
                SET c.vahini_id = row.vahini_id,
                    c.vahini_name = row.vahini_name,
                    c.section_title = row.section_title,
                    c.subsection_title = row.subsection_title,
                    c.chunk_type = row.chunk_type,
                    c.text = row.text,
                    c.page_start = row.page_start,
                    c.page_end = row.page_end,
                    c.italic_terms = row.italic_terms,
                    c.token_estimate = row.token_estimate
                FOREACH (_ IN CASE WHEN row.embedding IS NOT NULL THEN [1] ELSE [] END |
                    SET c.embedding = row.embedding
                )
                WITH c, row
                MATCH (s:Section {id: row.section_id})
                MERGE (c)-[:IN_SECTION]->(s)
                """,
                {"rows": batch},
            )

        for batch in _batched(next_rows):
            Neo4jManager.execute_write(
                """
                UNWIND $rows AS row
                MATCH (a:Chunk {id: row.prev_id}), (b:Chunk {id: row.next_id})
                MERGE (a)-[:NEXT_CHUNK]->(b)
                """,
                {"rows": batch},
            )

        # Mentions, People, Scriptures, Metaphors, Concept Relations
        mention_rows: List[Dict[str, Any]] = []
        person_rows: List[Dict[str, Any]] = []
        scripture_rows: List[Dict[str, Any]] = []
        metaphor_rows: List[Dict[str, Any]] = []
        relation_rows: List[Dict[str, Any]] = []

        for c in chunks:
            rec = extractions.get(c.chunk_id)
            if not rec:
                continue

            seen_cid = set()
            for term in rec.llm.primary_concepts + rec.llm.practices:
                cid = alias_to_id.get(term.strip().lower())
                if cid and cid not in seen_cid:
                    seen_cid.add(cid)
                    used_concept_ids.add(cid)
                    mention_rows.append(
                        {
                            "chunk_id": c.chunk_id,
                            "concept_id": cid,
                            "salience": "primary",
                            "surface_form": term,
                        }
                    )

            for term in rec.llm.passing_concepts + rec.deterministic_terms:
                cid = alias_to_id.get(term.strip().lower())
                if cid and cid not in seen_cid:
                    seen_cid.add(cid)
                    used_concept_ids.add(cid)
                    mention_rows.append(
                        {
                            "chunk_id": c.chunk_id,
                            "concept_id": cid,
                            "salience": "passing",
                            "surface_form": term,
                        }
                    )

            for person in rec.llm.persons_or_deities:
                p_clean = person.strip()
                if p_clean and p_clean.lower() not in _INVALID_PERSONS and len(p_clean) >= 3:
                    person_rows.append(
                        {"chunk_id": c.chunk_id, "id": _slug(p_clean), "name": p_clean}
                    )

            for sc in rec.llm.scriptures:
                sc_clean = sc.strip()
                if sc_clean:
                    scripture_rows.append(
                        {"chunk_id": c.chunk_id, "id": _slug(sc_clean), "name": sc_clean}
                    )

            for met in rec.llm.metaphors:
                m_name = met.name.strip()
                target_cid = alias_to_id.get(met.illustrates_concept.strip().lower())
                if m_name:
                    metaphor_rows.append(
                        {
                            "chunk_id": c.chunk_id,
                            "id": _slug(m_name),
                            "name": m_name,
                            "concept_id": target_cid,
                        }
                    )

            for rel in rec.llm.relations:
                src_id = alias_to_id.get(rel.subject.strip().lower())
                tgt_id = alias_to_id.get(rel.target.strip().lower())
                if (
                    rel.relation_type == "OPPOSES"
                    and src_id in _POSITIVE_VIRTUES
                    and tgt_id in _POSITIVE_VIRTUES
                ):
                    continue
                if src_id and tgt_id and src_id != tgt_id:
                    relation_rows.append(
                        {
                            "src_id": src_id,
                            "tgt_id": tgt_id,
                            "relation_type": rel.relation_type,
                            "chunk_id": c.chunk_id,
                        }
                    )

        for batch in _batched(mention_rows):
            Neo4jManager.execute_write(
                """
                UNWIND $rows AS row
                MATCH (c:Chunk {id: row.chunk_id}), (k:Concept {id: row.concept_id})
                MERGE (c)-[r:MENTIONS]->(k)
                SET r.salience = row.salience,
                    r.surface_form = row.surface_form
                """,
                {"rows": batch},
            )

        for batch in _batched(person_rows):
            Neo4jManager.execute_write(
                """
                UNWIND $rows AS row
                MATCH (c:Chunk {id: row.chunk_id})
                MERGE (p:PersonOrDeity {id: row.id})
                ON CREATE SET p.name = row.name
                MERGE (c)-[:MENTIONS]->(p)
                """,
                {"rows": batch},
            )

        for batch in _batched(scripture_rows):
            Neo4jManager.execute_write(
                """
                UNWIND $rows AS row
                MATCH (c:Chunk {id: row.chunk_id})
                MERGE (sc:Scripture {id: row.id})
                ON CREATE SET sc.name = row.name
                MERGE (c)-[:CITES]->(sc)
                """,
                {"rows": batch},
            )

        for batch in _batched(metaphor_rows):
            Neo4jManager.execute_write(
                """
                UNWIND $rows AS row
                MATCH (c:Chunk {id: row.chunk_id})
                MERGE (m:Metaphor {id: row.id})
                ON CREATE SET m.name = row.name
                MERGE (c)-[:USES_METAPHOR]->(m)
                FOREACH (_ IN CASE WHEN row.concept_id IS NOT NULL THEN [1] ELSE [] END |
                    MERGE (k:Concept {id: row.concept_id})
                    MERGE (m)-[:ILLUSTRATES]->(k)
                )
                """,
                {"rows": batch},
            )

        for batch in _batched(relation_rows):
            Neo4jManager.execute_write(
                """
                UNWIND $rows AS row
                MATCH (a:Concept {id: row.src_id}), (b:Concept {id: row.tgt_id})
                MERGE (a)-[r:RELATED_TO {relation_type: row.relation_type}]->(b)
                ON CREATE SET r.evidence_chunk_ids = [row.chunk_id], r.weight = 1
                ON MATCH SET r.weight = coalesce(r.weight, 1) + 1,
                             r.evidence_chunk_ids = CASE
                               WHEN size(coalesce(r.evidence_chunk_ids, [])) < 10
                                 AND NOT row.chunk_id IN coalesce(r.evidence_chunk_ids, [])
                               THEN coalesce(r.evidence_chunk_ids, []) + row.chunk_id
                               ELSE r.evidence_chunk_ids
                             END
                """,
                {"rows": batch},
            )

        logger.info(
            f"Loaded {spec.name}: {len(sections)} sections, {len(chunks)} chunks, "
            f"{len(mention_rows)} mentions, {len(relation_rows)} concept relations."
        )

    if not vahini_filter:
        res = Neo4jManager.execute_write(
            """
            MATCH (k:Concept)
            WHERE NOT k.id IN $valid_ids
            DETACH DELETE k
            RETURN count(*) AS deleted
            """,
            {"valid_ids": list(concepts.keys())},
        )
        logger.info(f"Pruned stale Concept nodes not in canonical_concepts.json: {res}")

        Neo4jManager.execute_write(
            """
            MATCH (p:PersonOrDeity)
            WHERE toLower(p.name) IN $invalid OR size(p.name) < 3
            DETACH DELETE p
            """,
            {"invalid": list(_INVALID_PERSONS)},
        )
