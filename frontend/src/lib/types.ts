export interface VahiniNode {
  id: string;
  name: string;
  theme: string;
  style: string;
  section_count: number;
  chunk_count: number;
}

export interface HubConceptNode {
  id: string;
  name: string;
  sanskrit_terms: string[];
  definition: string;
  vahini_count: number;
  chunk_count: number;
}

export interface GraphLink {
  source: string;
  target: string;
  weight: number;
}

export interface UniverseResponse {
  vahinis: VahiniNode[];
  hub_concepts: HubConceptNode[];
  links: GraphLink[];
}

export interface SectionNode {
  id: string;
  title: string;
  number: string;
  synopsis: string;
  chunk_count: number;
}

export interface ConstellationConceptNode {
  id: string;
  name: string;
  sanskrit_terms: string[];
  category: string;
  chunk_count: number;
  score: number;
}

export interface ConstellationResponse {
  vahini: {
    id: string;
    name: string;
    theme: string;
    style: string;
  };
  sections: SectionNode[];
  concepts: ConstellationConceptNode[];
  links: GraphLink[];
}

export interface ConceptSearchHit {
  id: string;
  name: string;
  sanskrit_terms: string[];
  english_aliases: string[];
  definition: string;
  chunk_count: number;
  score: number;
}

export interface RelatedConcept {
  id: string;
  name: string;
  relation_type: string;
  direction: "outgoing" | "incoming";
  weight?: number;
}

export interface ChunkItem {
  chunk_id: string;
  text: string;
  chunk_type: "prose" | "qa_pair" | "verse_commentary";
  page_start: number;
  page_end: number;
  italic_terms: string[];
  salience: "primary" | "passing";
  surface_form: string;
  section_title: string;
  vahini_id: string;
  vahini_name: string;
}

export interface VahiniGroup {
  vahini_id: string;
  vahini_name: string;
  chunks: ChunkItem[];
}

export interface LinkedEntityItem {
  id: string;
  name: string;
  chunk_count: number;
}

export interface ConceptParagraphsResponse {
  concept: {
    id: string;
    name: string;
    sanskrit_terms: string[];
    english_aliases: string[];
    definition: string;
    category: string;
  };
  related_concepts: RelatedConcept[];
  metaphors?: LinkedEntityItem[];
  scriptures?: LinkedEntityItem[];
  vahini_groups: VahiniGroup[];
  total_chunks: number;
}

export interface ConceptPathStep {
  source_id: string;
  source_name: string;
  target_id: string;
  target_name: string;
  relation_type: string;
  weight: number;
}

export interface ConceptPathResponse {
  found: boolean;
  nodes: { id: string; name: string }[];
  steps: ConceptPathStep[];
}

export interface MetaphorExplanationResponse {
  id: string;
  name: string;
  illustrates: string[];
  explanation: string;
  citations: RelationCitation[];
}

export interface AskCitation {
  chunk_id: string;
  vahini_id: string;
  vahini_name: string;
  section_title: string;
  page_start: number;
  page_end: number;
  text?: string;
  snippet: string;
  score: number;
}

export interface ChatTurn {
  role: "user" | "assistant";
  content: string;
}

export interface AskResponse {
  answer: string;
  citations: AskCitation[];
  highlighted_vahinis: string[];
  retrieval_mode: string;
  guardrail_triggered?: boolean;
  guardrail_reason?: string | null;
  compacted_summary?: string | null;
  compacted?: boolean;
}

export interface RelationCitation {
  chunk_id: string;
  vahini_id: string;
  vahini_name: string;
  section_title: string;
  page_start: number;
  page_end: number;
  text?: string;
  snippet: string;
}

export interface RelationExplanationResponse {
  source: { id: string; name: string };
  target: { id: string; name: string };
  relation_type: string;
  weight: number;
  explanation: string;
  citations: RelationCitation[];
  highlighted_vahinis: string[];
}
