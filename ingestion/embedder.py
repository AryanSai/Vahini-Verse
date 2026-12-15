import json
import logging
import time
from pathlib import Path
from typing import Dict, List, Optional, Set

from ingestion.config import ARTIFACTS_DIR, CHUNKS_DIR
from ingestion.schemas import Chunk
from providers.embedding_provider import EmbeddingProvider

logger = logging.getLogger(__name__)

EMBEDDINGS_DIR = ARTIFACTS_DIR / "embeddings"


def run_embeddings_for_vahini(
    vahini_id: str,
    provider: Optional[EmbeddingProvider] = None,
    batch_size: int = 40,
    sleep_between_batches: float = 32.0,
) -> Path:
    """
    Generate and cache embeddings for all chunks of a Vahini in
    artifacts/embeddings/{vahini_id}.jsonl (resumable).
    """
    EMBEDDINGS_DIR.mkdir(parents=True, exist_ok=True)
    chunks_path = CHUNKS_DIR / f"{vahini_id}.jsonl"
    out_path = EMBEDDINGS_DIR / f"{vahini_id}.jsonl"

    if not chunks_path.exists():
        raise FileNotFoundError(f"Chunks file not found: {chunks_path}")

    if provider is None:
        provider = EmbeddingProvider()

    done_ids: Set[str] = set()
    if out_path.exists():
        with out_path.open("r", encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    rec = json.loads(line)
                    done_ids.add(rec["chunk_id"])

    chunks: List[Chunk] = []
    with chunks_path.open("r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                chunks.append(Chunk.model_validate_json(line))

    pending = [c for c in chunks if c.chunk_id not in done_ids]
    logger.info(
        f"[{vahini_id}] {len(chunks)} chunks | {len(done_ids)} embedded | {len(pending)} pending"
    )

    with out_path.open("a", encoding="utf-8") as out_f:
        for i in range(0, len(pending), batch_size):
            batch = pending[i : i + batch_size]
            texts = [
                f"{c.vahini_name} | {c.section_title}\n{c.text}" for c in batch
            ]

            delay = 62.0
            vectors: List[List[float]] = []
            for attempt in range(5):
                try:
                    vectors = provider.embed_batch(texts)
                    break
                except Exception as e:
                    if attempt == 4:
                        raise
                    logger.warning(f"Embedding batch retry ({attempt + 1}/5), sleeping {delay:.0f}s: {e}")
                    time.sleep(delay)

            for chunk, vec in zip(batch, vectors):
                out_f.write(
                    json.dumps({"chunk_id": chunk.chunk_id, "embedding": vec}) + "\n"
                )
            out_f.flush()
            if sleep_between_batches > 0 and i + batch_size < len(pending):
                time.sleep(sleep_between_batches)

    return out_path


def load_embeddings_map(vahini_id: str) -> Dict[str, List[float]]:
    path = EMBEDDINGS_DIR / f"{vahini_id}.jsonl"
    if not path.exists():
        return {}
    mapping: Dict[str, List[float]] = {}
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                rec = json.loads(line)
                mapping[rec["chunk_id"]] = rec["embedding"]
    return mapping
