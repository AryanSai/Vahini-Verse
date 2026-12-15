import argparse
import json
import logging
from typing import List

from ingestion.canonicalizer import build_canonical_concepts
from ingestion.chunker import chunk_vahini
from ingestion.config import ARTIFACTS_DIR, CHUNKS_DIR, PARSED_DIR, VAHINI_SPECS
from ingestion.embedder import run_embeddings_for_vahini
from ingestion.entity_extractor import run_extraction_for_vahini
from ingestion.glossary_extractor import build_corpus_glossary
from ingestion.neo4j_loader import load_graph_to_neo4j
from ingestion.pdf_parser import parse_vahini
from ingestion.schemas import ParsedVahini
from providers.neo4j_manager import Neo4jManager

logging.basicConfig(level=logging.INFO, format="%(levelname)s | %(message)s")
logger = logging.getLogger(__name__)


def run_parse_and_chunk(vahini_filter: List[str] | None = None) -> None:
    PARSED_DIR.mkdir(parents=True, exist_ok=True)
    CHUNKS_DIR.mkdir(parents=True, exist_ok=True)
    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)

    specs = [
        s for s in VAHINI_SPECS
        if not vahini_filter or s.vahini_id in vahini_filter
    ]

    parsed_vahinis: List[ParsedVahini] = []
    total_chunks = 0

    for spec in specs:
        logger.info(f"Parsing {spec.name} ({', '.join(spec.files)})...")
        parsed = parse_vahini(spec)
        parsed_vahinis.append(parsed)

        parsed_path = PARSED_DIR / f"{spec.vahini_id}.json"
        parsed_path.write_text(parsed.model_dump_json(indent=2), encoding="utf-8")

        sections, chunks = chunk_vahini(parsed)
        total_chunks += len(chunks)

        chunks_path = CHUNKS_DIR / f"{spec.vahini_id}.jsonl"
        with chunks_path.open("w", encoding="utf-8") as f:
            for chunk in chunks:
                f.write(chunk.model_dump_json() + "\n")

        sections_path = CHUNKS_DIR / f"{spec.vahini_id}_sections.json"
        sections_path.write_text(
            json.dumps([s.model_dump() for s in sections], indent=2),
            encoding="utf-8",
        )

        logger.info(
            f"  -> {parsed.total_pages} pp | {len(parsed.blocks)} blocks | "
            f"{len(parsed.glossary)} glossary entries | {len(sections)} sections | "
            f"{len(chunks)} chunks"
        )

    corpus_glossary = build_corpus_glossary(parsed_vahinis)
    glossary_path = ARTIFACTS_DIR / "canonical_glossary.json"
    glossary_path.write_text(json.dumps(corpus_glossary, indent=2), encoding="utf-8")

    logger.info(
        f"Done: {len(parsed_vahinis)} Vahinis parsed, {total_chunks} total chunks, "
        f"{len(corpus_glossary)} unique glossary terms -> {ARTIFACTS_DIR}"
    )


def run_extract(
    vahini_filter: List[str] | None = None,
    use_llm: bool = True,
    backend: str = "gemini",
    force_llm: bool = False,
) -> None:
    specs = [
        s for s in VAHINI_SPECS
        if not vahini_filter or s.vahini_id in vahini_filter
    ]
    for spec in specs:
        run_extraction_for_vahini(
            spec.vahini_id,
            use_llm=use_llm,
            backend=backend,
            force_llm=force_llm,
        )


def run_embed(vahini_filter: List[str] | None = None) -> None:
    specs = [
        s for s in VAHINI_SPECS
        if not vahini_filter or s.vahini_id in vahini_filter
    ]
    for spec in specs:
        run_embeddings_for_vahini(spec.vahini_id)


def main() -> None:
    parser = argparse.ArgumentParser(description="VahiniVerse Ingestion Pipeline")
    parser.add_argument(
        "--step",
        choices=["parse", "extract", "canonicalize", "embed", "load", "all"],
        default="parse",
        help="Pipeline step to run.",
    )
    parser.add_argument(
        "--vahini",
        nargs="*",
        help="Optional vahini_id(s) to process (e.g. jnana_vahini prema_vahini).",
    )
    parser.add_argument(
        "--no-llm",
        action="store_true",
        help="Skip LLM calls during extract and use deterministic glossary/italic matching only.",
    )
    parser.add_argument(
        "--backend",
        choices=["gemini", "groq"],
        default="gemini",
        help="LLM backend for batched entity extraction.",
    )
    parser.add_argument(
        "--force-llm",
        action="store_true",
        help="Re-extract chunks that only have deterministic extraction so far.",
    )
    args = parser.parse_args()

    try:
        if args.step in ("parse", "all"):
            run_parse_and_chunk(vahini_filter=args.vahini)
        if args.step in ("extract", "all"):
            run_extract(
                vahini_filter=args.vahini,
                use_llm=not args.no_llm,
                backend=args.backend,
                force_llm=args.force_llm,
            )
        if args.step in ("canonicalize", "all"):
            concepts, _ = build_canonical_concepts()
            logger.info(f"Canonicalized {len(concepts)} concepts.")
        if args.step in ("embed", "all"):
            run_embed(vahini_filter=args.vahini)
        if args.step in ("load", "all"):
            load_graph_to_neo4j(vahini_filter=args.vahini)
    finally:
        Neo4jManager.close()


if __name__ == "__main__":
    main()
