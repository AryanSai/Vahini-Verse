import json
import re
from collections import defaultdict
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple
from pydantic import BaseModel, Field

from ingestion.config import ARTIFACTS_DIR, CHUNKS_DIR, EXTRACTED_DIR, VAHINI_SPECS
from ingestion.entity_extractor import ChunkExtractionRecord, load_canonical_glossary
from ingestion.schemas import Chunk


class CanonicalConcept(BaseModel):
    concept_id: str
    canonical_name: str
    sanskrit_terms: List[str] = Field(default_factory=list)
    english_aliases: List[str] = Field(default_factory=list)
    glossary_definition: str = ""
    category: str = "concept"  # concept | practice


# Curated high-value spiritual concept clusters ensuring tight unification across Vahinis
_CURATED_CLUSTERS: List[Tuple[str, str, Set[str], Set[str]]] = [
    ("love_prema", "Love (Prema)", {"prema", "divine love"}, {"love", "divine love"}),
    ("wisdom_jnana", "Spiritual Wisdom (Jnana)", {"jnana", "atma-jnana", "gnana"}, {"spiritual wisdom", "wisdom", "knowledge", "supreme wisdom"}),
    ("peace_prasanthi", "Supreme Peace (Prasanthi / Shanti)", {"prasanthi", "shanti", "santhi"}, {"peace", "supreme peace", "equanimity"}),
    ("righteousness_dharma", "Righteousness (Dharma)", {"dharma", "sanathana dharma"}, {"righteousness", "duty", "moral duty", "virtue"}),
    ("truth_sathya", "Truth (Sathya)", {"sathya", "satya"}, {"truth", "eternal truth"}),
    ("nonviolence_ahimsa", "Non-Violence (Ahimsa)", {"ahimsa"}, {"non-violence", "nonviolence"}),
    ("detachment_vairagya", "Detachment (Vairagya)", {"vairagya", "tyaga"}, {"detachment", "renunciation", "non-attachment"}),
    ("discrimination_viveka", "Discrimination (Viveka)", {"viveka"}, {"discrimination", "discernment"}),
    ("ego_ahamkara", "Ego (Ahamkara)", {"ahamkara", "ahankara"}, {"ego", "egoism", "i-ness"}),
    ("delusion_maya", "Delusion (Maya)", {"maya", "avidya"}, {"delusion", "illusion", "ignorance"}),
    ("liberation_moksha", "Liberation (Moksha)", {"moksha", "mukti", "kaivalya"}, {"liberation", "salvation", "emancipation"}),
    ("self_atma", "The Self (Atma)", {"atma", "atman", "paramatma", "brahman"}, {"self", "the self", "soul", "supreme self"}),
    ("mind_manas", "Mind (Manas)", {"manas", "chitta"}, {"mind"}),
    ("intellect_buddhi", "Intellect (Buddhi)", {"buddhi"}, {"intellect", "reason"}),
    ("devotion_bhakti", "Devotion (Bhakti)", {"bhakti"}, {"devotion"}),
    ("meditation_dhyana", "Meditation (Dhyana)", {"dhyana"}, {"meditation", "contemplation"}),
    ("action_karma", "Action (Karma)", {"karma", "nishkama karma"}, {"action", "selfless action", "deed"}),
    ("service_seva", "Selfless Service (Seva)", {"seva"}, {"service", "selfless service"}),
    ("grace_anugraha", "Divine Grace (Anugraha)", {"anugraha", "kripa"}, {"grace", "divine grace"}),
    ("desire_kama", "Desire (Kama)", {"kama", "vasana", "vasanas"}, {"desire", "lust", "desires"}),
    ("anger_krodha", "Anger (Krodha)", {"krodha"}, {"anger", "wrath"}),
    ("greed_lobha", "Greed (Lobha)", {"lobha"}, {"greed"}),
    ("bliss_ananda", "Divine Bliss (Ananda)", {"ananda", "brahmananda"}, {"bliss", "joy", "divine bliss"}),
    ("practice_sadhana", "Spiritual Practice (Sadhana)", {"sadhana"}, {"spiritual practice", "spiritual discipline", "spiritual exercise"}),
    ("aspirant_sadhaka", "Spiritual Aspirant (Sadhaka)", {"sadhaka"}, {"aspirant", "spiritual aspirant", "seeker"}),
    ("sense_control_sama_dama", "Sense Control (Sama & Dama)", {"sama", "dama", "indriyas"}, {"sense control", "senses", "restraint"}),
    ("name_recitation_namasmarana", "Remembrance of the Name (Namasmarana)", {"namasmarana", "japa"}, {"namasmarana", "chanting", "remembrance of the name"}),
    ("surrender_saranagathi", "Surrender (Saranagathi)", {"saranagathi", "prapatti"}, {"surrender", "self-surrender", "total surrender"}),
    ("faith_sraddha", "Faith (Sraddha)", {"sraddha", "shraddha", "viswas"}, {"faith", "steadfast faith"}),
    ("compassion_daya", "Compassion (Daya)", {"daya", "karuna"}, {"compassion", "mercy", "kindness"}),
    ("purity_suddhi", "Purity of Heart (Chitta Suddhi)", {"chitta suddhi", "suddhi", "pavitrata"}, {"purity", "inner purity", "purity of heart", "purity of mind"}),
    ("humility_vinaya", "Humility (Vinaya)", {"vinaya"}, {"humility", "modesty"}),
    ("self_realization", "Self-Realization (Atma Sakshatkara)", {"atma sakshatkara", "brahma sakshatkara", "sakshatkara"}, {"self-realization", "self-realisation", "god-realization", "god-realisation"}),
    ("mantra_sacred_formula", "Sacred Mantra (Mantra)", {"mantra", "mantras"}, {"mantra", "mantras", "sacred formula", "ritual formula", "ritual formulae"}),
]


_NOISE_WORDS: Set[str] = {
    "we", "you", "they", "them", "their", "our", "your", "his", "her", "its",
    "this", "that", "these", "those", "such", "other", "another", "some", "many",
    "all", "each", "every", "both", "few", "more", "most", "only", "just", "also",
    "even", "well", "good", "bad", "true", "false", "first", "second", "third",
    "new", "old", "happy", "sad", "one", "two", "three", "none", "nothing",
    "something", "anything", "everything", "anyone", "someone", "everyone",
    "here", "there", "now", "then", "thus", "hence", "therefore", "however",
    "but", "and", "for", "with", "without", "from", "into", "onto", "upon",
}

_LEADING_FILLER_RE = re.compile(
    r"^(?:the|a|an|this|that|these|those|your|our|his|her|its|their|one's)\s+",
    re.IGNORECASE,
)

_CLAUSE_START_RE = re.compile(
    r"^(?:we|you|they|he|she|it|but|and|or|if|when|while|though|although|"
    r"because|since|so|that|which|who|whom|whose|what|where|how|why|"
    r"there|thereafter|here|not|no|then|such|"
    r"do|does|did|can|could|may|might|shall|should|will|would|must|"
    r"is|are|was|were|be|been|being|has|have|had|"
    r"become|becomes|became|earned|assigning|established|assumed|pleased|"
    r"t|s|d|ve|re|ll|m)\b",
    re.IGNORECASE,
)

_CLAUSE_MID_VERB_RE = re.compile(
    r"\b(?:is|are|was|were|can|could|may|might|shall|should|will|would|must|"
    r"have|has|had|do|does|did|called|consider|establish|attain|emerge)\b",
    re.IGNORECASE,
)


def _clean_term_text(raw: str) -> str:
    """Repair PDF hyphenation/whitespace artifacts and strip leading filler."""
    s = raw.strip(" \t\r\n.,;:!?\"'[]")
    # Repair PDF line-break hyphenation like "na- ture" or "aware- ness"
    s = re.sub(r"([A-Za-z])-\s+([A-Za-z])", r"\1\2", s)
    # Collapse spaces before hyphens like "Ananda - Valli" -> "Ananda-Valli"
    s = re.sub(r"([A-Za-z])\s+-([A-Za-z])", r"\1-\2", s)
    # Repair detached italic plural suffix like "mantra s" -> "mantras"
    s = re.sub(r"\b([A-Za-z]{3,})\s+s\b", r"\1s", s)
    s = re.sub(r"\s+", " ", s).strip()
    s = _LEADING_FILLER_RE.sub("", s).strip()
    return s


_VALID_SHORT_TERMS: Set[str] = {
    "god", "man", "sin", "ego", "aum", "ohm", "sat", "cit", "joy", "vow",
    "air", "sky", "sun", "sea", "war", "law", "eye", "ear", "act", "awe",
    "ida", "cow", "bee", "son", "sad", "one",
}


def _is_valid_concept_term(clean: str) -> bool:
    """Reject noisy fragments, full clauses, broken contractions, and generic filler."""
    low = clean.lower()
    if len(low) < 3:
        return False
    if len(low) == 3 and low not in _VALID_SHORT_TERMS:
        return False
    if low in _NOISE_WORDS:
        return False
    if re.match(r"^[a-z]\s+", low):  # e.g. "t identify..."
        return False
    if ";" in clean or "," in clean or "?" in clean or "!" in clean:
        return False
    words = low.split()
    if len(words) > 5:
        return False
    if _CLAUSE_START_RE.match(low) and low not in {"non-violence", "non-attachment", "not-self"}:
        return False
    if len(words) >= 3 and _CLAUSE_MID_VERB_RE.search(low):
        return False
    if not re.search(r"[a-z]{2,}", low):
        return False
    return True


def _is_valid_inline_english(eng: str) -> bool:
    """Inline English glosses in `English (Sanskrit)` pairs should be concise noun phrases (1-3 words)."""
    return _is_valid_concept_term(eng) and len(eng.split()) <= 3


def _singularize(low: str) -> str:
    """Light morphological singularization for English and Sanskrit plurals."""
    if len(low) <= 4:
        return low
    if low.endswith("ies") and len(low) > 5:
        return low[:-3] + "y"
    if low.endswith("ses") or low.endswith("ches") or low.endswith("shes"):
        return low[:-2]
    if low.endswith("s") and not low.endswith(("ss", "us", "is", "as")):
        return low[:-1]
    if low.endswith("as") and len(low) > 5:  # e.g. sadhakas -> sadhaka, vasanas -> vasana
        return low[:-1]
    return low


def _translit_norm(low: str) -> str:
    """Normalize common Sanskrit transliteration and UK/US spelling variants."""
    s = low.replace("isation", "ization").replace("ising", "izing")
    s = s.replace("th", "t").replace("gn", "jn").replace("oo", "u").replace("ee", "i")
    s = s.replace("sh", "s").replace("w", "v")
    return s


def _lookup_alias(low: str, alias_to_id: Dict[str, str]) -> Optional[str]:
    """Look up a cleaned lowercase term via exact, singular, and transliteration keys."""
    for candidate in (low, _singularize(low), _translit_norm(low), _translit_norm(_singularize(low))):
        if candidate in alias_to_id:
            return alias_to_id[candidate]
    return None


def _slugify(text: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")
    return s[:64] or "concept"


def _collect_person_names(min_count: int = 3) -> Set[str]:
    """Collect frequent PersonOrDeity names so characters/deities don't leak into Concept nodes."""
    curated_aliases = {
        a.lower()
        for _, _, sk, en in _CURATED_CLUSTERS
        for a in (sk | en)
    }
    counts: Dict[str, int] = defaultdict(int)
    for spec in VAHINI_SPECS:
        epath = EXTRACTED_DIR / f"{spec.vahini_id}.jsonl"
        if not epath.exists():
            continue
        with epath.open("r", encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                rec = ChunkExtractionRecord.model_validate_json(line)
                for p in rec.llm.persons_or_deities:
                    clean = _clean_term_text(p).lower()
                    if clean and clean not in curated_aliases:
                        counts[clean] += 1
    return {name for name, cnt in counts.items() if cnt >= min_count}


def build_alias_index(
    glossary: Dict[str, dict],
    person_names: Optional[Set[str]] = None,
) -> Tuple[Dict[str, CanonicalConcept], Dict[str, str]]:
    """
    Build initial canonical concepts from curated clusters + corpus-wide
    English (Sanskrit) inline pairs, returning (concepts_by_id, alias_to_concept_id).
    """
    concepts: Dict[str, CanonicalConcept] = {}
    alias_to_id: Dict[str, str] = {}

    for cid, cname, sanskrit_set, english_set in _CURATED_CLUSTERS:
        defs = []
        for sk in sorted(sanskrit_set):
            if sk in glossary and glossary[sk]["definitions"]:
                defs.append(glossary[sk]["definitions"][0]["definition"])
        concepts[cid] = CanonicalConcept(
            concept_id=cid,
            canonical_name=cname,
            sanskrit_terms=sorted(sanskrit_set),
            english_aliases=sorted(english_set),
            glossary_definition=" | ".join(dict.fromkeys(defs))[:600],
        )
        for alias in sanskrit_set | english_set:
            a_low = alias.lower()
            alias_to_id[a_low] = cid
            alias_to_id.setdefault(_singularize(a_low), cid)
            alias_to_id.setdefault(_translit_norm(a_low), cid)
            alias_to_id.setdefault(_translit_norm(_singularize(a_low)), cid)

    # Scan all chunks' inline_pairs to link English <-> Sanskrit pairs
    pair_votes: Dict[str, Dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for spec in VAHINI_SPECS:
        cpath = CHUNKS_DIR / f"{spec.vahini_id}.jsonl"
        if not cpath.exists():
            continue
        with cpath.open("r", encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                chunk = Chunk.model_validate_json(line)
                for p in chunk.inline_pairs:
                    eng = _clean_term_text(p.english).lower()
                    san = _clean_term_text(p.sanskrit).lower()
                    if _is_valid_inline_english(eng) and _is_valid_concept_term(san):
                        pair_votes[san][eng] += 1

    person_names = person_names or set()
    for san, eng_counts in pair_votes.items():
        if san in person_names:
            continue
        top_eng = max(eng_counts, key=eng_counts.get)  # type: ignore[arg-type]
        matched_cid = _lookup_alias(san, alias_to_id) or _lookup_alias(top_eng, alias_to_id)
        if matched_cid:
            cid = matched_cid
            if top_eng not in concepts[cid].english_aliases:
                concepts[cid].english_aliases.append(top_eng)
            if san not in concepts[cid].sanskrit_terms:
                concepts[cid].sanskrit_terms.append(san)
            for a in (san, top_eng):
                alias_to_id.setdefault(a, cid)
                alias_to_id.setdefault(_singularize(a), cid)
                alias_to_id.setdefault(_translit_norm(a), cid)
        else:
            cid = _slugify(f"{top_eng}_{san}")
            defn = ""
            if san in glossary and glossary[san]["definitions"]:
                defn = glossary[san]["definitions"][0]["definition"][:600]
            concepts[cid] = CanonicalConcept(
                concept_id=cid,
                canonical_name=f"{top_eng.title()} ({san.title()})",
                sanskrit_terms=[san],
                english_aliases=[top_eng],
                glossary_definition=defn,
            )
            for a in (san, top_eng):
                alias_to_id[a] = cid
                alias_to_id.setdefault(_singularize(a), cid)
                alias_to_id.setdefault(_translit_norm(a), cid)

    return concepts, alias_to_id


def resolve_concept(
    raw_name: str,
    concepts: Dict[str, CanonicalConcept],
    alias_to_id: Dict[str, str],
    glossary: Dict[str, dict],
    category: str = "concept",
) -> Optional[str]:
    """Resolve a raw concept/practice name to a canonical concept_id, creating one if new."""
    raw_low = re.sub(r"\s+", " ", raw_name.strip()).lower()
    clean = _clean_term_text(raw_name)
    low = clean.lower()

    # Check if raw_name is already like "Love (Prema)"
    paren_m = re.match(r"^(.+?)\s*\((.+?)\)$", clean)
    if paren_m:
        left = _clean_term_text(paren_m.group(1)).lower()
        right = _clean_term_text(paren_m.group(2)).lower()
        cid = _lookup_alias(right, alias_to_id) or _lookup_alias(left, alias_to_id)
        if cid:
            alias_to_id.setdefault(raw_low, cid)
            return cid
        if not _is_valid_concept_term(right) and not _is_valid_concept_term(left):
            return None
        if not _is_valid_inline_english(left):
            if not _is_valid_concept_term(right):
                return None
            clean = paren_m.group(2).strip()
            low = right
    else:
        cid = _lookup_alias(low, alias_to_id)
        if cid:
            alias_to_id.setdefault(raw_low, cid)
            return cid
        if not _is_valid_concept_term(clean):
            return None

    norm_key = _singularize(low)
    cid = _slugify(norm_key)
    if cid in concepts:
        alias_to_id[raw_low] = cid
        alias_to_id[low] = cid
        alias_to_id.setdefault(_translit_norm(norm_key), cid)
        return cid

    defn = ""
    if low in glossary and glossary[low]["definitions"]:
        defn = glossary[low]["definitions"][0]["definition"][:600]
    elif norm_key in glossary and glossary[norm_key]["definitions"]:
        defn = glossary[norm_key]["definitions"][0]["definition"][:600]

    concepts[cid] = CanonicalConcept(
        concept_id=cid,
        canonical_name=clean.title() if clean.islower() else clean,
        sanskrit_terms=[low] if (low in glossary or norm_key in glossary) else [],
        english_aliases=[low] if (low not in glossary and norm_key not in glossary) else [],
        glossary_definition=defn,
        category=category,
    )
    alias_to_id[raw_low] = cid
    alias_to_id[low] = cid
    alias_to_id.setdefault(norm_key, cid)
    alias_to_id.setdefault(_translit_norm(norm_key), cid)
    return cid


def build_canonical_concepts() -> Tuple[Dict[str, CanonicalConcept], Dict[str, str]]:
    """
    Resolve all extracted concepts & practices across all 15 Vahinis and save
    artifacts/canonical_concepts.json.
    """
    glossary = load_canonical_glossary()
    person_names = _collect_person_names()
    concepts, alias_to_id = build_alias_index(glossary, person_names=person_names)
    curated_ids = {cid for cid, *_ in _CURATED_CLUSTERS}
    concept_chunks: Dict[str, Set[str]] = defaultdict(set)

    for spec in VAHINI_SPECS:
        epath = EXTRACTED_DIR / f"{spec.vahini_id}.jsonl"
        if not epath.exists():
            continue
        with epath.open("r", encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                rec = ChunkExtractionRecord.model_validate_json(line)
                for term in rec.deterministic_terms:
                    if _clean_term_text(term).lower() not in person_names:
                        cid = resolve_concept(term, concepts, alias_to_id, glossary)
                        if cid:
                            concept_chunks[cid].add(rec.chunk_id)
                for term in rec.llm.primary_concepts + rec.llm.passing_concepts:
                    if _clean_term_text(term).lower() not in person_names:
                        cid = resolve_concept(term, concepts, alias_to_id, glossary)
                        if cid:
                            concept_chunks[cid].add(rec.chunk_id)
                for prac in rec.llm.practices:
                    cid = resolve_concept(prac, concepts, alias_to_id, glossary, category="practice")
                    if cid:
                        concept_chunks[cid].add(rec.chunk_id)
                for rel in rec.llm.relations:
                    s_low = _clean_term_text(rel.subject).lower()
                    t_low = _clean_term_text(rel.target).lower()
                    if s_low not in person_names and t_low not in person_names:
                        s_cid = resolve_concept(rel.subject, concepts, alias_to_id, glossary)
                        t_cid = resolve_concept(rel.target, concepts, alias_to_id, glossary)
                        if s_cid:
                            concept_chunks[s_cid].add(rec.chunk_id)
                        if t_cid:
                            concept_chunks[t_cid].add(rec.chunk_id)
                for met in rec.llm.metaphors:
                    if _clean_term_text(met.illustrates_concept).lower() not in person_names:
                        cid = resolve_concept(met.illustrates_concept, concepts, alias_to_id, glossary)
                        if cid:
                            concept_chunks[cid].add(rec.chunk_id)

    # Prune zero-chunk concepts and noisy 4+ word non-curated/non-glossary singletons
    keep_ids: Set[str] = set()
    for cid, c in concepts.items():
        n_chunks = len(concept_chunks.get(cid, ()))
        if n_chunks == 0:
            continue
        is_long_singleton = (
            n_chunks == 1
            and cid not in curated_ids
            and not c.glossary_definition
            and len(c.canonical_name.split()) >= 4
        )
        if not is_long_singleton:
            keep_ids.add(cid)

    concepts = {cid: c for cid, c in concepts.items() if cid in keep_ids}
    alias_to_id = {a: cid for a, cid in alias_to_id.items() if cid in keep_ids}

    out_path = ARTIFACTS_DIR / "canonical_concepts.json"
    out_path.write_text(
        json.dumps(
            {
                "concepts": {k: v.model_dump() for k, v in concepts.items()},
                "alias_to_id": alias_to_id,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    return concepts, alias_to_id
