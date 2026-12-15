from typing import List, Literal, Optional
from pydantic import BaseModel, Field


BlockType = Literal[
    "heading",
    "subheading",
    "synopsis",
    "verse",
    "qa_question",
    "qa_answer",
    "prose",
    "glossary_entry",
    "front_matter",
]

ChunkType = Literal["prose", "qa_pair", "verse_commentary"]


class InlineTermPair(BaseModel):
    """Represents an inline English (Sanskrit) pair found in the PDF."""

    english: str
    sanskrit: str
    surface: str


class ParsedBlock(BaseModel):
    """A layout-aware text block extracted from a Vahini PDF page."""

    block_id: str
    vahini_id: str
    source_file: str
    part: int = 1
    page: int
    block_type: BlockType
    text: str
    italic_terms: List[str] = Field(default_factory=list)
    bold_terms: List[str] = Field(default_factory=list)
    inline_pairs: List[InlineTermPair] = Field(default_factory=list)


class GlossaryEntry(BaseModel):
    """A single definition harvested from a Vahini's end-of-book Glossary."""

    term: str
    normalized_term: str
    definition: str
    vahini_id: str
    page: int
    is_proper_noun: bool = False


class ParsedVahini(BaseModel):
    """Complete parsed representation of one Vahini (1 or 2 PDF parts)."""

    vahini_id: str
    name: str
    theme: str
    style: str
    total_pages: int
    blocks: List[ParsedBlock] = Field(default_factory=list)
    glossary: List[GlossaryEntry] = Field(default_factory=list)


class SectionInfo(BaseModel):
    """Chapter or numbered section metadata."""

    section_id: str
    vahini_id: str
    title: str
    number: Optional[str] = None
    synopsis: Optional[str] = None


class Chunk(BaseModel):
    """Hierarchical chunk ready for entity extraction and Neo4j ingestion."""

    chunk_id: str
    vahini_id: str
    vahini_name: str
    section_id: str
    section_title: str
    subsection_title: Optional[str] = None
    chunk_type: ChunkType
    text: str
    page_start: int
    page_end: int
    source_files: List[str] = Field(default_factory=list)
    italic_terms: List[str] = Field(default_factory=list)
    inline_pairs: List[InlineTermPair] = Field(default_factory=list)
    token_estimate: int = 0
