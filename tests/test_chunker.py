from ingestion.chunker import chunk_vahini
from ingestion.schemas import ParsedBlock, ParsedVahini


def test_chunk_vahini_keeps_qa_pairs_and_sections():
    parsed = ParsedVahini(
        vahini_id="prasnothara_vahini",
        name="Prasnothara Vahini",
        theme="Q&A",
        style="qa_dialogue",
        total_pages=57,
        blocks=[
            ParsedBlock(
                block_id="f1",
                vahini_id="prasnothara_vahini",
                source_file="prasnothara-vahini.pdf",
                page=2,
                block_type="front_matter",
                text="Preface",
            ),
            ParsedBlock(
                block_id="h1",
                vahini_id="prasnothara_vahini",
                source_file="prasnothara-vahini.pdf",
                page=10,
                block_type="heading",
                text="Chapter 1",
            ),
            ParsedBlock(
                block_id="q1",
                vahini_id="prasnothara_vahini",
                source_file="prasnothara-vahini.pdf",
                page=10,
                block_type="qa_question",
                text="Q. Swami! What is the nature of true love (prema)?",
            ),
            ParsedBlock(
                block_id="a1",
                vahini_id="prasnothara_vahini",
                source_file="prasnothara-vahini.pdf",
                page=10,
                block_type="qa_answer",
                text="A. Love is selflessness; it seeks nothing in return.",
            ),
        ],
    )

    sections, chunks = chunk_vahini(parsed)
    assert len(sections) == 1
    assert sections[0].title == "Chapter 1"
    assert len(chunks) == 1
    assert chunks[0].chunk_type == "qa_pair"
    assert "Q. Swami!" in chunks[0].text
    assert "A. Love is selflessness" in chunks[0].text
