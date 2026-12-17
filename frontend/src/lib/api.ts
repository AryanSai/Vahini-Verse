import type {
  AskResponse,
  ChatTurn,
  ConceptParagraphsResponse,
  ConceptPathResponse,
  ConceptSearchHit,
  ConstellationResponse,
  MetaphorExplanationResponse,
  RelationExplanationResponse,
  UniverseResponse,
} from "./types";

async function fetchJson<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(url, init);
  if (!res.ok) {
    const detail = await res.text();
    throw new Error(`API error ${res.status}: ${detail}`);
  }
  return res.json() as Promise<T>;
}

export function fetchUniverse(): Promise<UniverseResponse> {
  return fetchJson<UniverseResponse>("/api/graph/universe");
}

export function fetchConstellation(
  vahiniId: string,
  conceptLimit = 45
): Promise<ConstellationResponse> {
  return fetchJson<ConstellationResponse>(
    `/api/graph/constellations/${encodeURIComponent(vahiniId)}?concept_limit=${conceptLimit}`
  );
}

export function searchConcepts(
  query: string,
  limit = 15
): Promise<{ query: string; results: ConceptSearchHit[] }> {
  return fetchJson<{ query: string; results: ConceptSearchHit[] }>(
    `/api/concepts/search?q=${encodeURIComponent(query)}&limit=${limit}`
  );
}

export function fetchConceptParagraphs(
  conceptId: string,
  vahiniId?: string | null
): Promise<ConceptParagraphsResponse> {
  const qs = vahiniId ? `?vahini_id=${encodeURIComponent(vahiniId)}` : "";
  return fetchJson<ConceptParagraphsResponse>(
    `/api/concepts/${encodeURIComponent(conceptId)}/paragraphs${qs}`
  );
}

export function fetchRelationExplanation(
  sourceId: string,
  targetId: string,
  relationType: string
): Promise<RelationExplanationResponse> {
  return fetchJson<RelationExplanationResponse>(
    `/api/concepts/${encodeURIComponent(sourceId)}/relations/${encodeURIComponent(targetId)}?relation_type=${encodeURIComponent(relationType)}`
  );
}

export function fetchConceptPath(
  fromId: string,
  toId: string
): Promise<ConceptPathResponse> {
  return fetchJson<ConceptPathResponse>(
    `/api/concepts/path?from_id=${encodeURIComponent(fromId)}&to_id=${encodeURIComponent(toId)}`
  );
}

export function fetchMetaphorExplanation(
  metaphorId: string
): Promise<MetaphorExplanationResponse> {
  return fetchJson<MetaphorExplanationResponse>(
    `/api/concepts/metaphors/${encodeURIComponent(metaphorId)}`
  );
}

export function askVahinis(
  question: string,
  vahiniFilter?: string[] | null,
  topK = 8,
  history: ChatTurn[] = [],
  compactedSummary?: string | null
): Promise<AskResponse> {
  return fetchJson<AskResponse>("/api/ask", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      question,
      vahini_filter: vahiniFilter && vahiniFilter.length > 0 ? vahiniFilter : null,
      top_k: topK,
      history,
      compacted_summary: compactedSummary ?? null,
    }),
  });
}

export interface AskStreamMetadata {
  citations: AskResponse["citations"];
  highlighted_vahinis: string[];
  retrieval_mode: string;
  compacted_summary?: string | null;
  compacted?: boolean;
}

export interface AskStreamHandlers {
  onMetadata?: (meta: AskStreamMetadata) => void;
  onDelta?: (delta: string) => void;
  onDone?: (res: AskResponse) => void;
}

export async function askVahinisStream(
  question: string,
  vahiniFilter: string[] | null | undefined,
  topK = 8,
  history: ChatTurn[] = [],
  compactedSummary: string | null | undefined,
  handlers: AskStreamHandlers
): Promise<void> {
  const res = await fetch("/api/ask/stream", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      question,
      vahini_filter: vahiniFilter && vahiniFilter.length > 0 ? vahiniFilter : null,
      top_k: topK,
      history,
      compacted_summary: compactedSummary ?? null,
    }),
  });

  if (!res.ok) {
    const text = await res.text();
    throw new Error(`API ${res.status}: ${text}`);
  }
  if (!res.body) {
    throw new Error("Streaming response body unavailable");
  }

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });

    const frames = buffer.split("\n\n");
    buffer = frames.pop() ?? "";

    for (const frame of frames) {
      const dataLine = frame
        .split("\n")
        .find((line) => line.startsWith("data: "));
      if (!dataLine) continue;

      const payload = JSON.parse(dataLine.slice(6));
      if (payload.type === "metadata") {
        handlers.onMetadata?.(payload as AskStreamMetadata);
      } else if (payload.type === "delta") {
        handlers.onDelta?.(payload.delta ?? "");
      } else if (payload.type === "done") {
        handlers.onDone?.(payload as AskResponse);
      } else if (payload.type === "error") {
        throw new Error(payload.detail || "Streaming Q&A failed");
      }
    }
  }
}
