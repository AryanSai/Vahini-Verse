import re
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import pymupdf

from ingestion.config import DATA_DIR, VahiniSpec
from ingestion.glossary_extractor import parse_glossary_blocks
from ingestion.schemas import (
    BlockType,
    InlineTermPair,
    ParsedBlock,
    ParsedVahini,
)

# Common non-Sanskrit parentheticals to ignore when extracting English (Sanskrit) pairs
_IGNORED_PARENTHETICALS = {
    "etc",
    "e.g",
    "i.e",
    "viz",
    "see",
    "fig",
    "vol",
    "no",
    "pp",
    "p",
    "ed",
    "eds",
    "sic",
}

_INLINE_PAIR_RE = re.compile(
    r"\b([A-Za-z][A-Za-z\s'-]{1,45}?)\s*\(([A-Za-z][A-Za-z'-]{1,35})\)"
)

_FRONT_MATTER_HEADINGS = {
    "contents",
    "table of contents",
    "foreword",
    "preface",
    "preface for this edition",
    "preface for the ebook version",
    "preface for this ebook edition",
    "publisher's note",
    "dear reader",
    "greetings",
    "this book",
    "the answer",
}

_CHAPTER_OR_SECTION_RE = re.compile(
    r"^(chapter\s+[ivxlcdm\d]+|\d+\.\s+\S|\d+\s*$|[ivxlcdm]+\.\s+\S)",
    re.IGNORECASE,
)

_QA_Q_RE = re.compile(r"^(?:Q\.|Q:|Question\s*:)\s+", re.IGNORECASE)
_QA_A_RE = re.compile(r"^(?:A\.|A:|Answer\s*:)\s+", re.IGNORECASE)


def _classify_color(color_int: int) -> str:
    r = (color_int >> 16) & 255
    g = (color_int >> 8) & 255
    b = color_int & 255
    if r > 130 and r > g * 1.4 and r > b * 1.4:
        return "red"
    if b > 120 and b > r * 1.3:
        return "blue"
    return "normal"


def _is_italic(flags: int, font_name: str) -> bool:
    return bool(flags & 2) or ("italic" in font_name.lower()) or ("oblique" in font_name.lower())


def _is_bold(flags: int, font_name: str) -> bool:
    return bool(flags & 16) or ("bold" in font_name.lower())


def _clean_whitespace(text: str) -> str:
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


_LEADING_STOPWORDS = {
    "a", "an", "and", "as", "at", "by", "for", "from", "in", "into",
    "is", "are", "was", "were", "of", "on", "or", "that", "the", "this",
    "to", "when", "where", "which", "while", "with", "through",
}


def extract_inline_pairs(text: str, italic_terms: List[str]) -> List[InlineTermPair]:
    """
    Extract `English (Sanskrit)` pairs from text, preferring cases where the
    parenthetical token appears in italic_terms or is hyphenated Sanskrit.
    """
    italic_lower = {t.lower().strip(".,;:!?()[]\"'") for t in italic_terms}
    pairs: List[InlineTermPair] = []
    seen = set()

    for match in _INLINE_PAIR_RE.finditer(text):
        english = match.group(1).strip(" ,;:-")
        words = english.split()
        if len(words) > 5:
            words = words[-3:]
        while words and words[0].lower() in _LEADING_STOPWORDS:
            words.pop(0)
        english = " ".join(words)
        if not english:
            continue
        sanskrit = match.group(2).strip(" ,;:-")
        sanskrit_low = sanskrit.lower()
        if sanskrit_low in _IGNORED_PARENTHETICALS or len(sanskrit_low) < 2:
            continue
        if italic_lower and (sanskrit_low not in italic_lower) and ("-" not in sanskrit):
            # Only accept non-italic parentheticals if no italic metadata was present
            continue

        key = (english.lower(), sanskrit_low)
        if key not in seen:
            seen.add(key)
            pairs.append(
                InlineTermPair(
                    english=english,
                    sanskrit=sanskrit,
                    surface=match.group(0).strip(),
                )
            )
    return pairs


def _extract_page_blocks(
    page: pymupdf.Page,
    vahini_id: str,
    source_file: str,
    part: int,
    page_num: int,
    style: str,
    state: Dict[str, str],
    last_block_type: Optional[str],
) -> Tuple[List[ParsedBlock], Optional[str]]:
    """
    Parse a single PDF page into layout-aware ParsedBlock items, updating `state`.
    """
    page_dict = page.get_text("dict")
    page_height = page.rect.height
    parsed_blocks: List[ParsedBlock] = []
    pending_dropcap: Optional[str] = None

    for idx, raw_block in enumerate(page_dict.get("blocks", [])):
        if raw_block.get("type", 0) != 0:
            continue

        bbox = raw_block.get("bbox", (0, 0, 0, 0))
        y0, y1 = bbox[1], bbox[3]

        line_texts: List[str] = []
        italic_buf: List[str] = []
        bold_buf: List[str] = []
        italic_terms: List[str] = []
        bold_terms: List[str] = []

        color_counts: Dict[str, int] = {"red": 0, "blue": 0, "normal": 0}
        font_sizes: List[float] = []

        for line in raw_block.get("lines", []):
            span_strs: List[str] = []
            for span in line.get("spans", []):
                txt = span.get("text", "")
                if not txt:
                    continue
                span_strs.append(txt)
                stripped = txt.strip()
                if not stripped:
                    continue

                flags = span.get("flags", 0)
                font_name = span.get("font", "")
                color_role = _classify_color(span.get("color", 0))
                color_counts[color_role] += len(stripped)
                font_sizes.append(float(span.get("size", 11.0)))

                if _is_italic(flags, font_name):
                    italic_buf.append(stripped)
                else:
                    if italic_buf:
                        term = " ".join(italic_buf).strip("().,;:!?\"' ")
                        if term:
                            italic_terms.append(term)
                        italic_buf = []

                if _is_bold(flags, font_name):
                    bold_buf.append(stripped)
                else:
                    if bold_buf:
                        term = " ".join(bold_buf).strip("().,;:!?\"' ")
                        if term:
                            bold_terms.append(term)
                        bold_buf = []

            if span_strs:
                line_texts.append("".join(span_strs))

        if italic_buf:
            term = " ".join(italic_buf).strip("().,;:!?\"' ")
            if term:
                italic_terms.append(term)
        if bold_buf:
            term = " ".join(bold_buf).strip("().,;:!?\"' ")
            if term:
                bold_terms.append(term)

        text = _clean_whitespace("\n".join(line_texts))
        if not text:
            continue

        # Skip isolated page numbers / running footers at extreme margins
        if (y0 < 42 or y1 > page_height - 42) and (text.isdigit() or len(text) <= 4):
            continue

        dominant_color = max(color_counts, key=color_counts.get)  # type: ignore[arg-type]
        avg_size = sum(font_sizes) / len(font_sizes) if font_sizes else 11.0
        text_lower = text.lower().strip(".: ")

        # Capture large single-letter drop-caps (e.g. 38pt red "S" before "piritual")
        if len(text) == 1 and text.isalpha() and avg_size >= 24.0:
            pending_dropcap = text
            continue

        if pending_dropcap:
            text = pending_dropcap + text
            pending_dropcap = None

        # State transitions: Glossary & Front Matter -> Body
        if text_lower == "glossary" and (dominant_color == "red" or avg_size >= 13.0 or len(text) < 20):
            state["section"] = "glossary"
            continue

        if state["section"] == "glossary":
            block_type: BlockType = "glossary_entry"
        else:
            if state["section"] == "front_matter":
                is_front_heading = text_lower in _FRONT_MATTER_HEADINGS
                is_body_chapter = (
                    not is_front_heading
                    and (dominant_color == "red" or avg_size >= 13.5)
                    and bool(_CHAPTER_OR_SECTION_RE.match(text))
                )
                is_body_title = (
                    not is_front_heading
                    and page_num >= 7
                    and dominant_color == "red"
                    and avg_size >= 17.0
                )
                if is_body_chapter or is_body_title or text_lower == "the inner meaning":
                    state["section"] = "body"

            if state["section"] == "front_matter":
                block_type = "front_matter"
            elif dominant_color == "red":
                if _CHAPTER_OR_SECTION_RE.match(text) or avg_size >= 13.0:
                    block_type = "heading"
                else:
                    block_type = "subheading"
            elif dominant_color == "blue":
                if style == "chapter_synopsis" and last_block_type == "heading":
                    block_type = "synopsis"
                else:
                    block_type = "verse"
            elif _QA_Q_RE.match(text):
                block_type = "qa_question"
            elif _QA_A_RE.match(text):
                block_type = "qa_answer"
            else:
                block_type = "prose"

        # Deduplicate italic/bold terms preserving order
        dedup_italic = list(dict.fromkeys(italic_terms))
        dedup_bold = list(dict.fromkeys(bold_terms))
        inline_pairs = extract_inline_pairs(text, dedup_italic)

        parsed_blocks.append(
            ParsedBlock(
                block_id=f"{vahini_id}_p{part}_{page_num}_{idx}",
                vahini_id=vahini_id,
                source_file=source_file,
                part=part,
                page=page_num,
                block_type=block_type,
                text=text,
                italic_terms=dedup_italic,
                bold_terms=dedup_bold,
                inline_pairs=inline_pairs,
            )
        )
        last_block_type = block_type

    return parsed_blocks, last_block_type


def parse_vahini(spec: VahiniSpec, data_dir: Path = DATA_DIR) -> ParsedVahini:
    """Parse all PDF files belonging to a single Vahini into blocks and glossary entries."""
    all_blocks: List[ParsedBlock] = []
    total_pages = 0

    for part_idx, filename in enumerate(spec.files, start=1):
        pdf_path = data_dir / filename
        if not pdf_path.exists():
            raise FileNotFoundError(f"Missing PDF for {spec.vahini_id}: {pdf_path}")

        state = {"section": "front_matter"}
        last_block_type: Optional[str] = None

        with pymupdf.open(pdf_path) as doc:
            total_pages += len(doc)
            for page_idx in range(len(doc)):
                page = doc[page_idx]
                page_blocks, last_block_type = _extract_page_blocks(
                    page=page,
                    vahini_id=spec.vahini_id,
                    source_file=filename,
                    part=part_idx,
                    page_num=page_idx + 1,
                    style=spec.style,
                    state=state,
                    last_block_type=last_block_type,
                )
                all_blocks.extend(page_blocks)

    glossary_blocks = [b for b in all_blocks if b.block_type == "glossary_entry"]
    glossary_entries = parse_glossary_blocks(glossary_blocks)

    return ParsedVahini(
        vahini_id=spec.vahini_id,
        name=spec.name,
        theme=spec.theme,
        style=spec.style,
        total_pages=total_pages,
        blocks=all_blocks,
        glossary=glossary_entries,
    )
