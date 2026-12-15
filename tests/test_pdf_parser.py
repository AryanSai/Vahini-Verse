from ingestion.glossary_extractor import parse_glossary_blocks
from ingestion.pdf_parser import extract_inline_pairs
from ingestion.schemas import ParsedBlock


def test_extract_inline_pairs_with_italics():
    text = (
        "When spiritual wisdom (jnana) dawns, delusion (maya) vanishes, "
        "and divine love (prema) shines (see above)."
    )
    pairs = extract_inline_pairs(text, italic_terms=["jnana", "maya", "prema"])
    extracted = {(p.english.lower(), p.sanskrit.lower()) for p in pairs}

    assert ("spiritual wisdom", "jnana") in extracted
    assert ("delusion", "maya") in extracted
    assert ("divine love", "prema") in extracted
    assert all(p.sanskrit.lower() != "above" for p in pairs)


def test_parse_glossary_blocks_handles_continuations():
    blocks = [
        ParsedBlock(
            block_id="b1",
            vahini_id="jnana_vahini",
            source_file="jnana-vahini.pdf",
            page=41,
            block_type="glossary_entry",
            text="A\nAtma. The Self; Soul; the Spark of the Divine.\nJnana - Spiritual wisdom.",
        ),
        ParsedBlock(
            block_id="b2",
            vahini_id="jnana_vahini",
            source_file="jnana-vahini.pdf",
            page=41,
            block_type="glossary_entry",
            text="Highest knowledge of Reality.",
        ),
    ]
    entries = parse_glossary_blocks(blocks)
    assert len(entries) == 2
    assert entries[0].normalized_term == "atma"
    assert entries[1].normalized_term == "jnana"
    assert "Highest knowledge of Reality." in entries[1].definition
