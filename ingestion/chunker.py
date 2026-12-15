import re
from typing import List, Optional, Tuple

from ingestion.schemas import (
    Chunk,
    ChunkType,
    InlineTermPair,
    ParsedBlock,
    ParsedVahini,
    SectionInfo,
)

TARGET_MIN_TOKENS = 120
TARGET_MAX_TOKENS = 380
HARD_MAX_TOKENS = 480

_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+")


def estimate_tokens(text: str) -> int:
    return max(1, int(len(text.split()) * 1.3))


def _dedup_pairs(pairs: List[InlineTermPair]) -> List[InlineTermPair]:
    seen = set()
    out: List[InlineTermPair] = []
    for p in pairs:
        key = (p.english.lower(), p.sanskrit.lower())
        if key not in seen:
            seen.add(key)
            out.append(p)
    return out


def _split_long_text(text: str, max_tokens: int = HARD_MAX_TOKENS) -> List[str]:
    if estimate_tokens(text) <= max_tokens:
        return [text]

    sentences = _SENTENCE_SPLIT_RE.split(text)
    parts: List[str] = []
    buf: List[str] = []

    for sent in sentences:
        candidate = " ".join(buf + [sent]).strip()
        if buf and estimate_tokens(candidate) > max_tokens:
            parts.append(" ".join(buf).strip())
            buf = [sent]
        else:
            buf.append(sent)

    if buf:
        parts.append(" ".join(buf).strip())
    return parts


def chunk_vahini(parsed: ParsedVahini) -> Tuple[List[SectionInfo], List[Chunk]]:
    """
    Convert a ParsedVahini into hierarchical Sections and atomic Chunks
    (prose, qa_pair, or verse_commentary).
    """
    sections: List[SectionInfo] = []
    chunks: List[Chunk] = []

    current_section = SectionInfo(
        section_id=f"{parsed.vahini_id}_sec_0",
        vahini_id=parsed.vahini_id,
        title="Introduction",
        number="0",
    )
    sections.append(current_section)
    current_subsection: Optional[str] = None
    sec_counter = 0
    chunk_counter = 0

    buf_blocks: List[ParsedBlock] = []
    buf_type: ChunkType = "prose"
    active_question: Optional[str] = None

    def flush_buffer() -> None:
        nonlocal buf_blocks, buf_type, chunk_counter
        if not buf_blocks:
            return

        combined_text = "\n\n".join(b.text for b in buf_blocks).strip()
        italic_terms = list(
            dict.fromkeys(t for b in buf_blocks for t in b.italic_terms)
        )
        inline_pairs = _dedup_pairs(
            [p for b in buf_blocks for p in b.inline_pairs]
        )
        page_start = min(b.page for b in buf_blocks)
        page_end = max(b.page for b in buf_blocks)
        source_files = list(dict.fromkeys(b.source_file for b in buf_blocks))

        text_parts = _split_long_text(combined_text)
        for idx, part_text in enumerate(text_parts):
            if idx > 0 and buf_type == "qa_pair" and active_question:
                part_text = f"[Question context: {active_question}]\n\n{part_text}"

            chunk_counter += 1
            chunks.append(
                Chunk(
                    chunk_id=f"{parsed.vahini_id}_chunk_{chunk_counter:04d}",
                    vahini_id=parsed.vahini_id,
                    vahini_name=parsed.name,
                    section_id=current_section.section_id,
                    section_title=current_section.title,
                    subsection_title=current_subsection,
                    chunk_type=buf_type,
                    text=part_text,
                    page_start=page_start,
                    page_end=page_end,
                    source_files=source_files,
                    italic_terms=italic_terms,
                    inline_pairs=inline_pairs,
                    token_estimate=estimate_tokens(part_text),
                )
            )

        buf_blocks = []
        buf_type = "prose"

    for block in parsed.blocks:
        if block.block_type in ("front_matter", "glossary_entry"):
            continue

        if block.block_type == "heading":
            flush_buffer()
            active_question = None
            current_subsection = None
            sec_counter += 1
            num_match = re.match(r"^(?:chapter\s+)?([ivxlcdm\d]+)", block.text, re.I)
            current_section = SectionInfo(
                section_id=f"{parsed.vahini_id}_sec_{sec_counter}",
                vahini_id=parsed.vahini_id,
                title=block.text,
                number=num_match.group(1) if num_match else str(sec_counter),
            )
            sections.append(current_section)
            continue

        if block.block_type == "subheading":
            flush_buffer()
            active_question = None
            current_subsection = block.text
            continue

        if block.block_type == "synopsis":
            if current_section.synopsis:
                current_section.synopsis += f"\n{block.text}"
            else:
                current_section.synopsis = block.text
            continue

        if block.block_type == "qa_question":
            flush_buffer()
            buf_type = "qa_pair"
            active_question = block.text
            buf_blocks = [block]
            continue

        if block.block_type == "qa_answer":
            if buf_type == "qa_pair" and buf_blocks:
                buf_blocks.append(block)
            else:
                flush_buffer()
                buf_type = "qa_pair"
                buf_blocks = [block]
            continue

        if block.block_type == "verse":
            flush_buffer()
            buf_type = "verse_commentary"
            active_question = None
            buf_blocks = [block]
            continue

        # Prose block
        if buf_type == "qa_pair" and buf_blocks:
            candidate_tokens = estimate_tokens(
                "\n\n".join(b.text for b in buf_blocks) + "\n\n" + block.text
            )
            if candidate_tokens <= HARD_MAX_TOKENS:
                buf_blocks.append(block)
                continue
            flush_buffer()
            active_question = None

        elif buf_type == "verse_commentary" and buf_blocks:
            candidate_tokens = estimate_tokens(
                "\n\n".join(b.text for b in buf_blocks) + "\n\n" + block.text
            )
            if candidate_tokens <= TARGET_MAX_TOKENS:
                buf_blocks.append(block)
                continue
            flush_buffer()

        if buf_blocks:
            current_tokens = estimate_tokens("\n\n".join(b.text for b in buf_blocks))
            candidate_tokens = current_tokens + estimate_tokens(block.text)
            if current_tokens < TARGET_MIN_TOKENS or candidate_tokens <= TARGET_MAX_TOKENS:
                buf_blocks.append(block)
            else:
                flush_buffer()
                buf_blocks = [block]
                buf_type = "prose"
        else:
            buf_blocks = [block]
            buf_type = "prose"

    flush_buffer()

    # Drop empty default Introduction section if no chunks belong to it
    used_section_ids = {c.section_id for c in chunks}
    sections = [s for s in sections if s.section_id in used_section_ids or s.synopsis]
    return sections, chunks
