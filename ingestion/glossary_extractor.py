import re
from typing import Dict, List

from ingestion.schemas import GlossaryEntry, ParsedBlock, ParsedVahini

# Typical glossary patterns in Vahini ebooks:
#   "Atma. The Self; Soul..."
#   "Jnana - Spiritual wisdom..."
#   "Prema: Divine love..."
_GLOSSARY_LINE_RE = re.compile(
    r"^([A-Za-z][A-Za-z0-9\s'/-]{1,45}?)\s*(?:\.|:|-|–|—)\s+(.+)$",
    re.DOTALL,
)


def normalize_term(term: str) -> str:
    return re.sub(r"\s+", " ", term.strip().lower())


def parse_glossary_blocks(blocks: List[ParsedBlock]) -> List[GlossaryEntry]:
    """
    Convert glossary_entry ParsedBlocks into structured GlossaryEntry records.
    Handles multi-line definitions and continuation blocks.
    """
    entries: List[GlossaryEntry] = []

    for block in blocks:
        lines = [ln.strip() for ln in block.text.splitlines() if ln.strip()]
        for line in lines:
            # Skip single-letter alphabetical section dividers (e.g. "A", "B")
            if len(line) <= 2 and line.isalpha():
                continue

            match = _GLOSSARY_LINE_RE.match(line)
            if match:
                term = match.group(1).strip()
                definition = match.group(2).strip()
                # Heuristic: if first character is uppercase and there's a bold term
                # or it's a known capitalized Sanskrit proper noun
                is_proper = term[0].isupper() and not term.isupper()
                entries.append(
                    GlossaryEntry(
                        term=term,
                        normalized_term=normalize_term(term),
                        definition=definition,
                        vahini_id=block.vahini_id,
                        page=block.page,
                        is_proper_noun=is_proper,
                    )
                )
            elif entries:
                # Continuation of previous glossary definition
                entries[-1].definition = f"{entries[-1].definition} {line}".strip()

    return entries


def build_corpus_glossary(parsed_vahinis: List[ParsedVahini]) -> Dict[str, dict]:
    """
    Aggregate glossary definitions across all 15 Vahinis into a single lookup
    keyed by normalized_term.
    """
    corpus: Dict[str, dict] = {}
    for vahini in parsed_vahinis:
        for entry in vahini.glossary:
            key = entry.normalized_term
            if key not in corpus:
                corpus[key] = {
                    "normalized_term": key,
                    "surface_forms": [entry.term],
                    "definitions": [
                        {
                            "vahini_id": entry.vahini_id,
                            "definition": entry.definition,
                            "page": entry.page,
                        }
                    ],
                }
            else:
                if entry.term not in corpus[key]["surface_forms"]:
                    corpus[key]["surface_forms"].append(entry.term)
                corpus[key]["definitions"].append(
                    {
                        "vahini_id": entry.vahini_id,
                        "definition": entry.definition,
                        "page": entry.page,
                    }
                )
    return corpus
