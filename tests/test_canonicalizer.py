from ingestion.canonicalizer import build_alias_index, resolve_concept
from ingestion.entity_extractor import deterministic_term_match
from ingestion.schemas import Chunk, InlineTermPair


def test_deterministic_term_match_uses_inline_pairs_and_glossary():
    chunk = Chunk(
        chunk_id="prema_vahini_chunk_0001",
        vahini_id="prema_vahini",
        vahini_name="Prema Vahini",
        section_id="prema_vahini_sec_1",
        section_title="1. Prema",
        chunk_type="prose",
        text="True spiritual wisdom (jnana) and love (prema) destroy ego.",
        page_start=8,
        page_end=8,
        italic_terms=["jnana", "prema"],
        inline_pairs=[
            InlineTermPair(
                english="spiritual wisdom",
                sanskrit="jnana",
                surface="spiritual wisdom (jnana)",
            ),
            InlineTermPair(
                english="love",
                sanskrit="prema",
                surface="love (prema)",
            ),
        ],
    )
    glossary = {"ego": {"definitions": [{"definition": "Ahamkara"}]}}
    matched = deterministic_term_match(chunk, glossary)

    assert "jnana" in matched
    assert "prema" in matched
    assert "love" in matched
    assert "ego" in matched


def test_canonicalizer_unifies_love_and_prema():
    glossary = {
        "prema": {"definitions": [{"definition": "Divine love", "vahini_id": "prema_vahini", "page": 55}]},
        "jnana": {"definitions": [{"definition": "Spiritual wisdom", "vahini_id": "jnana_vahini", "page": 45}]},
    }
    concepts, alias_to_id = build_alias_index(glossary)

    assert alias_to_id["love"] == "love_prema"
    assert alias_to_id["prema"] == "love_prema"
    assert resolve_concept("Love (Prema)", concepts, alias_to_id, glossary) == "love_prema"
    assert resolve_concept("jnana", concepts, alias_to_id, glossary) == "wisdom_jnana"


def test_canonicalizer_cleans_noise_and_unifies_variants():
    glossary = {}
    concepts, alias_to_id = build_alias_index(glossary)

    # Noise / clause / broken contraction should be rejected
    assert resolve_concept("we", concepts, alias_to_id, glossary) is None
    assert resolve_concept("t identify the man-god", concepts, alias_to_id, glossary) is None
    assert resolve_concept("we shall celebrate the rites", concepts, alias_to_id, glossary) is None
    assert resolve_concept("Do You Consider His Plays", concepts, alias_to_id, glossary) is None
    assert resolve_concept("Do You Consider His Plays (Leelas)", concepts, alias_to_id, glossary) == "divine_play_leela"
    assert resolve_concept("Can She Be Called Housewife (Grihini)", concepts, alias_to_id, glossary) == "grihini"
    assert resolve_concept("Gayatri Is That Which Protects", concepts, alias_to_id, glossary) is None

    # Plurals and transliteration variants should unify to curated clusters
    assert resolve_concept("sadhakas", concepts, alias_to_id, glossary) == "aspirant_sadhaka"
    assert resolve_concept("bhakthi", concepts, alias_to_id, glossary) == "devotion_bhakti"
    assert resolve_concept("good na- ture", concepts, alias_to_id, glossary) == "good_nature"
