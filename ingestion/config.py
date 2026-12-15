from dataclasses import dataclass
from pathlib import Path
from typing import List


ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
ARTIFACTS_DIR = ROOT_DIR / "artifacts"
PARSED_DIR = ARTIFACTS_DIR / "parsed"
CHUNKS_DIR = ARTIFACTS_DIR / "chunks"
EXTRACTED_DIR = ARTIFACTS_DIR / "extracted"


@dataclass(frozen=True)
class VahiniSpec:
    vahini_id: str
    name: str
    theme: str
    style: str
    files: List[str]


VAHINI_SPECS: List[VahiniSpec] = [
    VahiniSpec(
        vahini_id="bhagavatha_vahini",
        name="Bhagavatha Vahini",
        theme="Stories of Devotees & Divine Avatars",
        style="narrative_epic",
        files=["bhagavatha-vahini.pdf"],
    ),
    VahiniSpec(
        vahini_id="dharma_vahini",
        name="Dharma Vahini",
        theme="Righteousness & Moral Duty",
        style="discourse",
        files=["dharma-vahini.pdf"],
    ),
    VahiniSpec(
        vahini_id="dhyana_vahini",
        name="Dhyana Vahini",
        theme="Meditation & Concentration",
        style="discourse",
        files=["dhyana-vahini.pdf"],
    ),
    VahiniSpec(
        vahini_id="gita_vahini",
        name="Gita Vahini",
        theme="Commentary on the Bhagavad Gita",
        style="chapter_synopsis",
        files=["gita-vahini.pdf"],
    ),
    VahiniSpec(
        vahini_id="jnana_vahini",
        name="Jnana Vahini",
        theme="Spiritual Wisdom & Non-Duality",
        style="numbered_sections",
        files=["jnana-vahini.pdf"],
    ),
    VahiniSpec(
        vahini_id="leela_kaivalya_vahini",
        name="Leela Kaivalya Vahini",
        theme="Divine Play & Absolute Oneness",
        style="discourse",
        files=["leela-kaivalya.pdf"],
    ),
    VahiniSpec(
        vahini_id="prasanthi_vahini",
        name="Prasanthi Vahini",
        theme="Supreme Peace",
        style="discourse",
        files=["prasanthi-vahini.pdf"],
    ),
    VahiniSpec(
        vahini_id="prasnothara_vahini",
        name="Prasnothara Vahini",
        theme="Questions & Answers on Spiritual Truth",
        style="qa_dialogue",
        files=["prasnothara-vahini.pdf"],
    ),
    VahiniSpec(
        vahini_id="prema_vahini",
        name="Prema Vahini",
        theme="Divine Love & Devotion",
        style="numbered_sections",
        files=["prema-vahini.pdf"],
    ),
    VahiniSpec(
        vahini_id="ramakatha_rasavahini",
        name="Ramakatha Rasavahini",
        theme="The Sacred Story of Rama",
        style="narrative_epic",
        files=[
            "ramakatha-rasavahini-part-1.pdf",
            "ramakatha-rasavahini-part-2.pdf",
        ],
    ),
    VahiniSpec(
        vahini_id="sandeha_nivarini",
        name="Sandeha Nivarini",
        theme="Clearance of Spiritual Doubts",
        style="qa_dialogue",
        files=["sandeha-nivarini.pdf"],
    ),
    VahiniSpec(
        vahini_id="sathya_sai_vahini",
        name="Sathya Sai Vahini",
        theme="Human Values, Culture & Self-Realization",
        style="discourse",
        files=["sathya-sai-vahini.pdf"],
    ),
    VahiniSpec(
        vahini_id="sutra_vahini",
        name="Sutra Vahini",
        theme="Brahma Sutras & Vedantic Aphorisms",
        style="discourse",
        files=["sutra-vahini.pdf"],
    ),
    VahiniSpec(
        vahini_id="upanishad_vahini",
        name="Upanishad Vahini",
        theme="Essence of the Upanishads",
        style="discourse",
        files=["upanishad-vahini.pdf"],
    ),
    VahiniSpec(
        vahini_id="vidya_vahini",
        name="Vidya Vahini",
        theme="True Education & Spiritual Knowledge",
        style="discourse",
        files=["vidya-vahini.pdf"],
    ),
]
