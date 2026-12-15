import json
import logging
import os
import re
import time
from pathlib import Path
from typing import Dict, List, Literal, Optional, Set
from dotenv import load_dotenv
from google import genai
from google.genai import types
from pydantic import BaseModel, Field

from ingestion.config import ARTIFACTS_DIR, CHUNKS_DIR, EXTRACTED_DIR
from ingestion.schemas import Chunk
from providers.llm_provider import LLMProvider

load_dotenv()

logger = logging.getLogger(__name__)

RelationType = Literal[
    "LEADS_TO",
    "OPPOSES",
    "REQUIRES",
    "MANIFESTS_AS",
    "ALLEVIATES",
    "CULTIVATES",
]


class ExtractedRelation(BaseModel):
    subject: str = Field(..., description="Source concept name (English or Sanskrit)")
    relation_type: RelationType
    target: str = Field(..., description="Target concept name (English or Sanskrit)")


class ExtractedMetaphor(BaseModel):
    name: str = Field(..., description="Short name for the analogy, e.g. 'Gold and Ornaments'")
    illustrates_concept: str = Field(..., description="Concept illustrated by this metaphor")


class ChunkExtractionLLM(BaseModel):
    primary_concepts: List[str] = Field(
        default_factory=list,
        description="1 to 5 central spiritual concepts taught in this passage",
    )
    passing_concepts: List[str] = Field(
        default_factory=list,
        description="Secondary concepts briefly mentioned",
    )
    practices: List[str] = Field(
        default_factory=list,
        description="Spiritual practices mentioned (e.g. Meditation, Namasmarana, Seva)",
    )
    persons_or_deities: List[str] = Field(
        default_factory=list,
        description="People, sages, or deities (e.g. Rama, Krishna, Arjuna, Prahlada)",
    )
    scriptures: List[str] = Field(
        default_factory=list,
        description="Scriptures cited (e.g. Bhagavad Gita, Upanishads, Vedas)",
    )
    metaphors: List[ExtractedMetaphor] = Field(default_factory=list)
    relations: List[ExtractedRelation] = Field(default_factory=list)


class BatchChunkItem(ChunkExtractionLLM):
    chunk_id: str


class BatchExtractionLLM(BaseModel):
    items: List[BatchChunkItem]


class ChunkExtractionRecord(BaseModel):
    chunk_id: str
    vahini_id: str
    llm_extracted: bool = False
    deterministic_terms: List[str] = Field(default_factory=list)
    llm: ChunkExtractionLLM = Field(default_factory=ChunkExtractionLLM)


_SYSTEM_PROMPT = """You are a careful scholar of Sri Sathya Sai Baba's Vahinis.
For EACH passage in the batch, extract structured knowledge graph entities and relationships strictly grounded in that passage.
Return ONLY valid JSON matching this exact shape:
{
  "items": [
    {
      "chunk_id": "<exact chunk_id>",
      "primary_concepts": ["Love", "Prema"],
      "passing_concepts": ["Mind"],
      "practices": ["Meditation"],
      "persons_or_deities": ["Krishna"],
      "scriptures": ["Bhagavad Gita"],
      "metaphors": [{"name": "Gold and Ornaments", "illustrates_concept": "Atma"}],
      "relations": [{"subject": "Prema", "relation_type": "LEADS_TO", "target": "Peace"}]
    }
  ]
}
Rules:
- Return one object per input chunk_id.
- Allowed relation_type values: LEADS_TO, OPPOSES, REQUIRES, MANIFESTS_AS, ALLEVIATES, CULTIVATES.
- Keep lists concise and high-signal."""


def load_canonical_glossary() -> Dict[str, dict]:
    path = ARTIFACTS_DIR / "canonical_glossary.json"
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def deterministic_term_match(
    chunk: Chunk, glossary: Dict[str, dict]
) -> List[str]:
    """
    Match italic terms, inline English (Sanskrit) pairs, and known glossary terms
    present in the chunk text without any LLM call.
    """
    matched: Set[str] = set()

    for pair in chunk.inline_pairs:
        matched.add(pair.sanskrit.strip().lower())
        matched.add(pair.english.strip().lower())

    for term in chunk.italic_terms:
        clean = term.strip(".,;:!?()[]\"' ").lower()
        if len(clean) >= 3:
            matched.add(clean)

    text_low = chunk.text.lower()
    words = set(re.findall(r"\b[a-z][a-z-]{2,}\b", text_low))
    for w in words:
        if w in glossary:
            matched.add(w)

    return sorted(matched)


def _format_batch_prompt(chunks: List[Chunk], det_map: Dict[str, List[str]]) -> str:
    blocks = []
    for c in chunks:
        hint = ", ".join(det_map[c.chunk_id][:15]) if det_map[c.chunk_id] else "none"
        blocks.append(
            f"### CHUNK {c.chunk_id}\n"
            f"Vahini: {c.vahini_name} | Section: {c.section_title}\n"
            f"Pre-detected terms: {hint}\n"
            f"Text:\n{c.text}"
        )
    return "\n\n---\n\n".join(blocks)


def _extract_batch_gemini(
    client: genai.Client,
    model: str,
    chunks: List[Chunk],
    det_map: Dict[str, List[str]],
    max_retries: int = 5,
) -> Dict[str, ChunkExtractionLLM]:
    user_msg = _format_batch_prompt(chunks, det_map)
    for attempt in range(max_retries):
        try:
            resp = client.models.generate_content(
                model=model,
                contents=user_msg,
                config=types.GenerateContentConfig(
                    system_instruction=_SYSTEM_PROMPT,
                    temperature=0.0,
                    response_mime_type="application/json",
                ),
            )
            raw = json.loads(resp.text)
            allowed_rels = {"LEADS_TO", "OPPOSES", "REQUIRES", "MANIFESTS_AS", "ALLEVIATES", "CULTIVATES"}
            for item in raw.get("items", []):
                item["relations"] = [
                    r for r in item.get("relations", [])
                    if isinstance(r, dict) and r.get("relation_type") in allowed_rels
                ]
            parsed = BatchExtractionLLM.model_validate(raw)
            return {
                item.chunk_id: ChunkExtractionLLM.model_validate(item.model_dump(exclude={"chunk_id"}))
                for item in parsed.items
            }
        except Exception as e:
            err = str(e).lower()
            is_quota = "429" in err or "resource_exhausted" in err or "rate" in err
            if attempt == max_retries - 1:
                logger.warning(f"Gemini batch fallback after {max_retries} attempts: {e}")
                return {}
            sleep_s = 62.0 if is_quota else 4.0 * (attempt + 1)
            logger.warning(f"Gemini batch retry ({attempt + 1}/{max_retries}), sleeping {sleep_s:.0f}s: {e}")
            time.sleep(sleep_s)
    return {}


def _extract_batch_groq(
    llm: LLMProvider,
    chunks: List[Chunk],
    det_map: Dict[str, List[str]],
    max_retries: int = 5,
) -> Dict[str, ChunkExtractionLLM]:
    user_msg = _format_batch_prompt(chunks, det_map)
    for attempt in range(max_retries):
        try:
            parsed = llm.chat_structured(
                system_prompt=_SYSTEM_PROMPT,
                user_message=user_msg,
                response_model=BatchExtractionLLM,
                temperature=0.0,
            )
            return {
                item.chunk_id: ChunkExtractionLLM.model_validate(item.model_dump(exclude={"chunk_id"}))
                for item in parsed.items
            }
        except Exception as e:
            err = str(e).lower()
            is_quota = "429" in err or "rate" in err
            if attempt == max_retries - 1:
                logger.warning(f"Groq batch fallback after {max_retries} attempts: {e}")
                return {}
            sleep_s = 20.0 if is_quota else 3.0 * (attempt + 1)
            logger.warning(f"Groq batch retry ({attempt + 1}/{max_retries}), sleeping {sleep_s:.0f}s: {e}")
            time.sleep(sleep_s)
    return {}


def run_extraction_for_vahini(
    vahini_id: str,
    llm: Optional[LLMProvider] = None,
    use_llm: bool = True,
    backend: str = "gemini",
    gemini_model: str = "gemini-3.5-flash-lite",
    batch_size: int = 8,
    sleep_between_calls: float = 1.0,
    force_llm: bool = False,
) -> Path:
    """
    Extract entities & relations for all chunks of a Vahini in batches,
    resuming from existing artifacts/extracted/{vahini_id}.jsonl.
    """
    EXTRACTED_DIR.mkdir(parents=True, exist_ok=True)
    chunks_path = CHUNKS_DIR / f"{vahini_id}.jsonl"
    out_path = EXTRACTED_DIR / f"{vahini_id}.jsonl"

    if not chunks_path.exists():
        raise FileNotFoundError(f"Chunks file not found: {chunks_path}")

    glossary = load_canonical_glossary()

    existing_records: Dict[str, ChunkExtractionRecord] = {}
    if out_path.exists():
        with out_path.open("r", encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    rec = ChunkExtractionRecord.model_validate_json(line)
                    # Backwards-compat: older LLM records had relations/metaphors/persons populated
                    if not rec.llm_extracted and (
                        rec.llm.relations or rec.llm.metaphors or rec.llm.persons_or_deities or rec.llm.scriptures
                    ):
                        rec.llm_extracted = True
                    existing_records[rec.chunk_id] = rec

    chunks: List[Chunk] = []
    with chunks_path.open("r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                chunks.append(Chunk.model_validate_json(line))

    if use_llm:
        pending = [
            c for c in chunks
            if c.chunk_id not in existing_records
            or (force_llm and not existing_records[c.chunk_id].llm_extracted)
        ]
    else:
        pending = [c for c in chunks if c.chunk_id not in existing_records]

    logger.info(
        f"[{vahini_id}] {len(chunks)} chunks | {len(chunks) - len(pending)} ready | {len(pending)} to extract"
    )

    if not pending:
        return out_path

    gemini_client = None
    if use_llm and backend == "gemini":
        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            raise EnvironmentError("GEMINI_API_KEY is not set.")
        gemini_client = genai.Client(
            api_key=api_key,
            http_options=types.HttpOptions(timeout=30000),
        )
    elif use_llm and backend == "groq" and llm is None:
        llm = LLMProvider()

    for i in range(0, len(pending), batch_size):
        batch = pending[i : i + batch_size]
        det_map = {c.chunk_id: deterministic_term_match(c, glossary) for c in batch}

        llm_results: Dict[str, ChunkExtractionLLM] = {}
        if use_llm:
            if backend == "gemini" and gemini_client is not None:
                llm_results = _extract_batch_gemini(gemini_client, gemini_model, batch, det_map)
            elif backend == "groq" and llm is not None:
                llm_results = _extract_batch_groq(llm, batch, det_map)

            if sleep_between_calls > 0 and i + batch_size < len(pending):
                time.sleep(sleep_between_calls)

        for c in batch:
            got_llm = c.chunk_id in llm_results
            llm_obj = llm_results.get(
                c.chunk_id,
                ChunkExtractionLLM(primary_concepts=det_map[c.chunk_id][:8]),
            )
            existing_records[c.chunk_id] = ChunkExtractionRecord(
                chunk_id=c.chunk_id,
                vahini_id=c.vahini_id,
                llm_extracted=bool(use_llm and got_llm),
                deterministic_terms=det_map[c.chunk_id],
                llm=llm_obj,
            )

        # Rewrite checkpoint cleanly in chunk order
        with out_path.open("w", encoding="utf-8") as out_f:
            for c in chunks:
                if c.chunk_id in existing_records:
                    out_f.write(existing_records[c.chunk_id].model_dump_json() + "\n")

        done_count = min(i + batch_size, len(pending))
        logger.info(f"  [{vahini_id}] extracted {done_count}/{len(pending)}")

    return out_path
