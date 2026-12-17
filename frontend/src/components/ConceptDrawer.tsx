"use client";

import {
  ArrowLeft,
  ArrowUpRight,
  BookOpen,
  GitBranch,
  Route,
  ScrollText,
  Sparkles,
  X,
} from "lucide-react";
import { useEffect, useState } from "react";
import { fetchConceptPath, fetchMetaphorExplanation, searchConcepts } from "@/lib/api";
import { cleanInlineText, formatPassageParagraphs } from "@/lib/formatText";
import type {
  ConceptParagraphsResponse,
  ConceptPathResponse,
  ConceptSearchHit,
  MetaphorExplanationResponse,
  RelationCitation,
  RelationExplanationResponse,
} from "@/lib/types";

interface ConceptDrawerProps {
  data: ConceptParagraphsResponse | null;
  loading: boolean;
  relationData: RelationExplanationResponse | null;
  relationLoading: boolean;
  previousConceptName?: string | null;
  onBack?: () => void;
  onClose: () => void;
  onSelectConcept: (conceptId: string) => void;
  onSelectRelation: (
    sourceId: string,
    targetId: string,
    relationType: string,
    otherConceptId: string
  ) => void;
  onClearRelation: () => void;
  onHighlightConcepts?: (conceptIds: string[]) => void;
  onJumpToVahini: (vahiniId: string) => void;
}

export default function ConceptDrawer({
  data,
  loading,
  relationData,
  relationLoading,
  previousConceptName,
  onBack,
  onClose,
  onSelectConcept,
  onSelectRelation,
  onClearRelation,
  onHighlightConcepts,
  onJumpToVahini,
}: ConceptDrawerProps) {
  const [activeEvidence, setActiveEvidence] = useState<RelationCitation | null>(
    null
  );
  const [pathQuery, setPathQuery] = useState("");
  const [pathHits, setPathHits] = useState<ConceptSearchHit[]>([]);
  const [pathResult, setPathResult] = useState<ConceptPathResponse | null>(null);
  const [pathLoading, setPathLoading] = useState(false);
  const [metaphorModalOpen, setMetaphorModalOpen] = useState(false);
  const [metaphorLoading, setMetaphorLoading] = useState(false);
  const [metaphorData, setMetaphorData] =
    useState<MetaphorExplanationResponse | null>(null);
  const [expandedPassages, setExpandedPassages] = useState<Record<string, boolean>>({});

  useEffect(() => {
    setActiveEvidence(null);
  }, [relationData, data?.concept.id]);

  useEffect(() => {
    setPathQuery("");
    setPathHits([]);
    setPathResult(null);
    setMetaphorModalOpen(false);
    setMetaphorData(null);
  }, [data?.concept.id]);

  useEffect(() => {
    const q = pathQuery.trim();
    if (q.length < 2) {
      setPathHits([]);
      return;
    }
    const timer = setTimeout(async () => {
      try {
        const res = await searchConcepts(q, 6);
        setPathHits(res.results.filter((h) => h.id !== data?.concept.id));
      } catch {
        setPathHits([]);
      }
    }, 200);
    return () => clearTimeout(timer);
  }, [pathQuery, data?.concept.id]);

  if (!loading && !data) return null;

  const handleOpenMetaphor = async (metaphorId: string) => {
    setMetaphorModalOpen(true);
    setMetaphorLoading(true);
    setMetaphorData(null);
    try {
      const res = await fetchMetaphorExplanation(metaphorId);
      setMetaphorData(res);
    } catch {
      setMetaphorData(null);
    } finally {
      setMetaphorLoading(false);
    }
  };

  const handleTracePath = async (target: ConceptSearchHit) => {
    if (!data) return;
    setPathQuery(target.name);
    setPathHits([]);
    setPathLoading(true);
    try {
      const res = await fetchConceptPath(data.concept.id, target.id);
      setPathResult(res);
      if (res.found && res.nodes.length > 0) {
        onHighlightConcepts?.(res.nodes.map((n) => n.id));
      }
    } catch {
      setPathResult({ found: false, nodes: [], steps: [] });
    } finally {
      setPathLoading(false);
    }
  };

  return (
    <aside className="celestial-panel-gold fixed bottom-4 right-4 top-[68px] z-30 flex w-[calc(100%-2rem)] max-w-xl flex-col overflow-hidden rounded-xl bg-[#0b0c10]/92">
      {/* Header */}
      <div className="flex items-start justify-between border-b border-zinc-800/80 px-5 py-4">
        <div className="min-w-0">
          {previousConceptName && onBack && (
            <button
              type="button"
              onClick={onBack}
              className="mb-2 inline-flex items-center gap-1 rounded-md border border-slate-700/80 bg-slate-900/80 px-2 py-0.5 text-[11px] font-medium text-amber-300 transition hover:border-amber-400/60 hover:text-amber-200"
            >
              <ArrowLeft className="h-3 w-3" />
              <span>Back to {previousConceptName}</span>
            </button>
          )}
          <div className="flex items-center gap-2">
            <Sparkles className="h-3.5 w-3.5 text-amber-400" />
            <span className="font-mono-telemetry text-[10px] font-medium uppercase tracking-widest text-amber-300/85">
              Star Dossier
            </span>
            {data?.concept.category && (
              <span className="font-mono-telemetry rounded-full border border-slate-700/80 bg-slate-900/80 px-2 py-0.5 text-[10px] text-slate-400">
                {data.concept.category}
              </span>
            )}
          </div>
          <h2 className="font-display mt-1 truncate text-2xl font-semibold tracking-wide text-slate-50">
            {loading ? "Aligning Star Dossier..." : data?.concept.name}
          </h2>
          {data && data.concept.sanskrit_terms.length > 0 && (
            <div className="mt-1.5 flex flex-wrap gap-1.5">
              {data.concept.sanskrit_terms.map((term) => (
                <span
                  key={term}
                  className="font-display rounded-full border border-amber-500/30 bg-amber-500/10 px-2.5 py-0.5 text-sm italic text-amber-200"
                >
                  {term}
                </span>
              ))}
            </div>
          )}
        </div>
        <button
          onClick={onClose}
          className="rounded-lg p-1.5 text-slate-400 transition hover:bg-slate-800/80 hover:text-slate-100"
          aria-label="Close drawer"
        >
          <X className="h-5 w-5" />
        </button>
      </div>

      {/* Body */}
      <div className="flex-1 space-y-5 overflow-y-auto px-5 py-4">
        {loading ? (
          <div className="flex flex-col items-center justify-center gap-3 py-16 text-center">
            <Sparkles className="animate-pulse-star h-5 w-5 text-amber-400" />
            <p className="text-xs text-slate-400">
              Gathering passages across the 15 Vahini constellations...
            </p>
          </div>
        ) : data ? (
          <>
            {data.concept.definition && (
              <div className="rounded-xl border border-zinc-800/90 border-l-2 border-l-amber-400/75 bg-[#12141b]/80 p-3.5">
                <div className="font-mono-telemetry text-[10px] font-semibold uppercase tracking-widest text-amber-300/80">
                  Glossary Definition
                </div>
                <p className="mt-1.5 text-sm leading-relaxed text-slate-200">
                  {cleanInlineText(data.concept.definition)}
                </p>
              </div>
            )}

            {data.related_concepts.length > 0 && (
              <div>
                <div className="font-mono-telemetry text-[10px] font-semibold uppercase tracking-widest text-slate-400">
                  Connected Stars ({data.related_concepts.length})
                </div>
                <div className="mt-2 flex flex-wrap gap-1.5">
                  {data.related_concepts.map((rel, i) => {
                    const srcId =
                      rel.direction === "outgoing" ? data.concept.id : rel.id;
                    const tgtId =
                      rel.direction === "outgoing" ? rel.id : data.concept.id;
                    const isActive =
                      relationData &&
                      relationData.source.id === srcId &&
                      relationData.target.id === tgtId &&
                      relationData.relation_type === rel.relation_type;

                    return (
                      <button
                        key={`${rel.id}-${i}`}
                        onClick={() =>
                          onSelectRelation(srcId, tgtId, rel.relation_type, rel.id)
                        }
                        title={
                          rel.direction === "outgoing"
                            ? `${data.concept.name} ${rel.relation_type} ${rel.name} (click to explain)`
                            : `${rel.name} ${rel.relation_type} ${data.concept.name} (click to explain)`
                        }
                        className={`rounded-full border px-3 py-1 text-xs transition ${
                          isActive
                            ? "border-amber-400 bg-amber-500/20 text-amber-100"
                            : "border-slate-700/80 bg-slate-900/85 text-slate-200 hover:border-amber-400/60 hover:bg-amber-500/10 hover:text-amber-200"
                        }`}
                      >
                        {rel.direction === "outgoing" ? (
                          <span className="text-amber-300/85">{rel.relation_type} →</span>
                        ) : (
                          <span className="text-sky-300/85">← {rel.relation_type}</span>
                        )}{" "}
                        {rel.name}
                      </button>
                    );
                  })}
                </div>
              </div>
            )}

            {(relationLoading || relationData) && (
              <div className="rounded-xl border border-amber-500/35 bg-[#12141b]/95 p-3.5">
                <div className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-1.5 font-mono-telemetry text-[10px] font-semibold uppercase tracking-widest text-amber-300">
                    <GitBranch className="h-3.5 w-3.5" />
                    <span>Relationship Insight</span>
                  </div>
                  <button
                    onClick={onClearRelation}
                    className="rounded p-0.5 text-slate-400 transition hover:bg-slate-800 hover:text-slate-100"
                    aria-label="Close relationship insight"
                  >
                    <X className="h-3.5 w-3.5" />
                  </button>
                </div>

                {relationLoading ? (
                  <div className="mt-3 flex items-center gap-2 text-xs text-slate-300">
                    <Sparkles className="animate-pulse-star h-3.5 w-3.5 text-amber-400" />
                    <span>Reading evidence passages to explain this connection...</span>
                  </div>
                ) : relationData ? (
                  <div className="mt-2.5 space-y-2.5">
                    <div className="flex flex-wrap items-center gap-1.5 text-xs font-medium text-slate-100">
                      <span className="rounded bg-slate-800 px-2 py-0.5 text-amber-200">
                        {relationData.source.name}
                      </span>
                      <span className="font-mono-telemetry text-[10px] text-amber-400">
                        —[{relationData.relation_type}]→
                      </span>
                      <span className="rounded bg-slate-800 px-2 py-0.5 text-sky-200">
                        {relationData.target.name}
                      </span>
                    </div>

                    <p className="text-[13px] leading-relaxed text-slate-200">
                      {cleanInlineText(relationData.explanation)}
                    </p>

                    {relationData.citations.length > 0 && (
                      <div className="space-y-1.5 border-t border-zinc-800/80 pt-2">
                        <div className="font-mono-telemetry text-[10px] uppercase tracking-wider text-slate-400">
                          Evidence ({relationData.citations.length})
                        </div>
                        {relationData.citations.map((cit) => (
                          <button
                            key={cit.chunk_id}
                            type="button"
                            onClick={() => setActiveEvidence(cit)}
                            className="w-full rounded-lg border border-zinc-800/80 bg-[#090a0f]/80 px-2.5 py-2 text-left text-[11px] text-slate-300 transition hover:border-amber-400/50 hover:bg-[#11131b]"
                          >
                            <div className="flex items-center justify-between gap-2 font-medium text-sky-300">
                              <span className="truncate">
                                {cit.vahini_name} · {cleanInlineText(cit.section_title)} (p. {cit.page_start})
                              </span>
                              <span className="shrink-0 text-[10px] text-amber-300/80">
                                Read →
                              </span>
                            </div>
                            <p className="mt-0.5 line-clamp-2 text-slate-400">
                              {cleanInlineText(cit.snippet)}
                            </p>
                          </button>
                        ))}
                      </div>
                    )}

                    <div className="pt-1">
                      <button
                        onClick={() => {
                          const otherId =
                            relationData.source.id === data.concept.id
                              ? relationData.target.id
                              : relationData.source.id;
                          onSelectConcept(otherId);
                        }}
                        className="inline-flex items-center gap-1 text-xs font-medium text-amber-300 transition hover:text-amber-200"
                      >
                        <span>
                          Open{" "}
                          {relationData.source.id === data.concept.id
                            ? relationData.target.name
                            : relationData.source.name}{" "}
                          Dossier
                        </span>
                        <ArrowUpRight className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  </div>
                ) : null}
              </div>
            )}

            {(data.metaphors?.length ?? 0) > 0 && (
              <div>
                <div className="flex items-center gap-1.5 font-mono-telemetry text-[10px] font-semibold uppercase tracking-widest text-slate-400">
                  <Sparkles className="h-3 w-3 text-purple-300" />
                  <span>Metaphors Illustrating This Star ({data.metaphors!.length})</span>
                </div>
                <div className="mt-2 flex flex-wrap gap-1.5">
                  {data.metaphors!.map((met) => (
                    <button
                      key={met.id}
                      type="button"
                      onClick={() => handleOpenMetaphor(met.id)}
                      title="Click to read what this metaphor means"
                      className="rounded-full border border-purple-500/35 bg-purple-500/10 px-2.5 py-0.5 text-xs text-purple-200 transition hover:border-purple-400 hover:bg-purple-500/20"
                    >
                      {met.name}
                    </button>
                  ))}
                </div>
              </div>
            )}

            {(data.scriptures?.length ?? 0) > 0 && (
              <div>
                <div className="flex items-center gap-1.5 font-mono-telemetry text-[10px] font-semibold uppercase tracking-widest text-slate-400">
                  <ScrollText className="h-3 w-3 text-sky-300" />
                  <span>Scriptures Cited ({data.scriptures!.length})</span>
                </div>
                <div className="mt-2 flex flex-wrap gap-1.5">
                  {data.scriptures!.map((sc) => (
                    <button
                      key={sc.id}
                      type="button"
                      onClick={() => onSelectConcept(sc.id)}
                      title={`Explore passages citing ${sc.name}`}
                      className="rounded-full border border-sky-500/30 bg-sky-500/10 px-2.5 py-0.5 text-xs text-sky-200 transition hover:border-sky-400 hover:bg-sky-500/20"
                    >
                      {sc.name}
                      <span className="ml-1 text-[10px] text-sky-300/70">
                        · {sc.chunk_count}
                      </span>
                    </button>
                  ))}
                </div>
              </div>
            )}

            {data.concept.category !== "person_or_deity" && (
              <div className="rounded-xl border border-zinc-800/90 bg-[#12141b]/75 p-3">
                <div className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-1.5 font-mono-telemetry text-[10px] font-semibold uppercase tracking-widest text-slate-400">
                    <Route className="h-3.5 w-3.5 text-amber-300" />
                    <span>Trace Path to Another Star</span>
                  </div>
                  {pathResult && (
                    <button
                      type="button"
                      onClick={() => {
                        setPathQuery("");
                        setPathResult(null);
                        onHighlightConcepts?.([]);
                      }}
                      className="text-[10px] text-slate-400 hover:text-slate-200"
                    >
                      Clear
                    </button>
                  )}
                </div>

                <div className="relative mt-2">
                  <input
                    type="text"
                    value={pathQuery}
                    onChange={(e) => setPathQuery(e.target.value)}
                    placeholder="Type a target concept (e.g. Moksha, Peace, Maya)..."
                    className="w-full rounded-lg border border-zinc-700/80 bg-[#090a0f] px-3 py-1.5 text-xs text-slate-100 placeholder-slate-500 focus:border-amber-400/60 focus:outline-none"
                  />
                  {pathHits.length > 0 && (
                    <div className="absolute left-0 right-0 top-full z-20 mt-1 max-h-44 overflow-y-auto rounded-lg border border-zinc-700 bg-[#0b0c10] p-1 shadow-xl">
                      {pathHits.map((hit) => (
                        <button
                          key={hit.id}
                          type="button"
                          onClick={() => handleTracePath(hit)}
                          className="flex w-full items-center justify-between rounded px-2.5 py-1.5 text-left text-xs text-slate-200 hover:bg-slate-800/80"
                        >
                          <span className="truncate">{hit.name}</span>
                          <span className="font-mono-telemetry ml-2 shrink-0 text-[10px] text-slate-500">
                            {hit.chunk_count}
                          </span>
                        </button>
                      ))}
                    </div>
                  )}
                </div>

                {pathLoading && (
                  <p className="mt-2 text-xs text-slate-400">
                    Finding shortest Knowledge Graph path...
                  </p>
                )}

                {pathResult && !pathLoading && (
                  <div className="mt-2.5">
                    {!pathResult.found ? (
                      <p className="text-xs text-slate-400">
                        No 1–4 hop relationship path found between these stars.
                      </p>
                    ) : (
                      <div className="space-y-1.5">
                        {pathResult.steps.map((step, idx) => (
                          <div
                            key={idx}
                            className="flex flex-wrap items-center gap-1.5 rounded-lg border border-zinc-800/80 bg-[#090a0f]/80 px-2.5 py-1.5 text-[11px]"
                          >
                            <button
                              type="button"
                              onClick={() => onSelectConcept(step.source_id)}
                              className="font-medium text-amber-200 hover:underline"
                            >
                              {step.source_name}
                            </button>
                            <button
                              type="button"
                              onClick={() =>
                                onSelectRelation(
                                  step.source_id,
                                  step.target_id,
                                  step.relation_type,
                                  step.target_id
                                )
                              }
                              title="Click to explain this hop"
                              className="font-mono-telemetry rounded bg-amber-500/15 px-1.5 py-0.5 text-[10px] text-amber-300 hover:bg-amber-500/25"
                            >
                              —[{step.relation_type}]→
                            </button>
                            <button
                              type="button"
                              onClick={() => onSelectConcept(step.target_id)}
                              className="font-medium text-sky-200 hover:underline"
                            >
                              {step.target_name}
                            </button>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                )}
              </div>
            )}

            <div>
              <div className="mb-3 flex items-center justify-between">
                <span className="font-mono-telemetry text-[10px] font-semibold uppercase tracking-widest text-slate-400">
                  Passages Across {data.vahini_groups.length} Vahinis ({data.total_chunks})
                </span>
              </div>

              <div className="space-y-4">
                {data.vahini_groups.map((group) => (
                  <div
                    key={group.vahini_id}
                    className="rounded-xl border border-zinc-800/90 bg-[#12141b]/60 p-3.5"
                  >
                    <div className="mb-2.5 flex items-center justify-between">
                      <button
                        onClick={() => onJumpToVahini(group.vahini_id)}
                        className="group flex items-center gap-1.5 text-sm font-semibold text-sky-300 transition hover:text-sky-200"
                      >
                        <BookOpen className="h-4 w-4" />
                        <span className="font-display text-base">{group.vahini_name}</span>
                        <ArrowUpRight className="h-3.5 w-3.5 opacity-60 transition group-hover:translate-x-0.5 group-hover:-translate-y-0.5 group-hover:opacity-100" />
                      </button>
                      <span className="font-mono-telemetry text-[11px] text-slate-400">
                        {group.chunks.length} passage{group.chunks.length === 1 ? "" : "s"}
                      </span>
                    </div>

                    <div className="space-y-2.5">
                      {group.chunks.map((ch) => {
                        const isExpanded = Boolean(expandedPassages[ch.chunk_id]);
                        return (
                          <button
                            key={ch.chunk_id}
                            type="button"
                            onClick={() =>
                              setExpandedPassages((prev) => ({
                                ...prev,
                                [ch.chunk_id]: !isExpanded,
                              }))
                            }
                            className="group block w-full rounded-lg border border-zinc-800/90 bg-[#090a0f]/85 p-3 text-left transition hover:border-sky-400/45 hover:bg-[#0d1018]"
                          >
                            <div className="mb-1.5 flex items-center justify-between gap-2 text-[11px] text-slate-400">
                              <span className="truncate font-medium text-slate-300">
                                {cleanInlineText(ch.section_title)}
                              </span>
                              <div className="flex shrink-0 items-center gap-1.5">
                                {ch.salience === "primary" && (
                                  <span className="rounded-full border border-amber-500/30 bg-amber-500/15 px-2 py-0.5 text-[10px] font-medium text-amber-300">
                                    Primary
                                  </span>
                                )}
                                <span className="font-mono-telemetry text-[10px]">
                                  p. {ch.page_start}
                                  {ch.page_end !== ch.page_start ? `–${ch.page_end}` : ""}
                                </span>
                              </div>
                            </div>
                            {isExpanded ? (
                              <div className="space-y-2.5 text-[13px] leading-[1.65] text-slate-200">
                                {formatPassageParagraphs(ch.text).map((para, idx) => (
                                  <p key={idx} className="text-left">
                                    {para}
                                  </p>
                                ))}
                                <div className="pt-0.5 text-[11px] font-medium text-amber-300/80">
                                  Click to collapse ↑
                                </div>
                              </div>
                            ) : (
                              <div>
                                <p className="line-clamp-3 text-[13px] leading-[1.6] text-slate-300">
                                  {cleanInlineText(ch.text)}
                                </p>
                                <div className="mt-1.5 text-[11px] font-medium text-sky-300/80 group-hover:text-sky-200">
                                  Click to read full passage →
                                </div>
                              </div>
                            )}
                          </button>
                        );
                      })}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </>
        ) : null}
      </div>

      {/* Metaphor Insight Modal */}
      {metaphorModalOpen && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4 backdrop-blur-sm"
          onClick={() => setMetaphorModalOpen(false)}
        >
          <div
            className="celestial-panel-gold relative flex max-h-[80vh] w-full max-w-lg flex-col overflow-hidden rounded-xl bg-[#0b0c10] shadow-2xl"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-start justify-between gap-3 border-b border-zinc-800/80 px-5 py-3.5">
              <div className="min-w-0">
                <div className="font-mono-telemetry text-[10px] font-semibold uppercase tracking-widest text-purple-300">
                  Metaphor Insight
                </div>
                <div className="font-display mt-0.5 text-lg font-semibold text-slate-50">
                  {metaphorLoading
                    ? "Reading passages..."
                    : metaphorData?.name ?? "Metaphor"}
                </div>
                {metaphorData && metaphorData.illustrates.length > 0 && (
                  <div className="mt-1 flex flex-wrap gap-1">
                    {metaphorData.illustrates.map((cName) => (
                      <span
                        key={cName}
                        className="rounded-full border border-amber-500/30 bg-amber-500/10 px-2 py-0.5 text-[10px] text-amber-200"
                      >
                        Illustrates: {cName}
                      </span>
                    ))}
                  </div>
                )}
              </div>
              <button
                type="button"
                onClick={() => setMetaphorModalOpen(false)}
                className="rounded-lg p-1.5 text-slate-400 transition hover:bg-slate-800 hover:text-slate-100"
                aria-label="Close metaphor insight"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            <div className="flex-1 space-y-3 overflow-y-auto px-5 py-4">
              {metaphorLoading ? (
                <div className="flex items-center gap-2 py-6 text-xs text-slate-300">
                  <Sparkles className="animate-pulse-star h-4 w-4 text-purple-300" />
                  <span>Synthesizing metaphor explanation from Vahini passages...</span>
                </div>
              ) : metaphorData ? (
                <>
                  <p className="text-[13px] leading-[1.7] text-slate-200">
                    {cleanInlineText(metaphorData.explanation)}
                  </p>
                  {metaphorData.citations.length > 0 && (
                    <div className="space-y-1.5 border-t border-zinc-800/80 pt-3">
                      <div className="font-mono-telemetry text-[10px] uppercase tracking-wider text-slate-400">
                        Passages Using This Metaphor ({metaphorData.citations.length})
                      </div>
                      {metaphorData.citations.map((cit) => (
                        <button
                          key={cit.chunk_id}
                          type="button"
                          onClick={() => {
                            setMetaphorModalOpen(false);
                            setActiveEvidence(cit);
                          }}
                          className="w-full rounded-lg border border-zinc-800/80 bg-[#090a0f]/80 px-2.5 py-2 text-left text-[11px] text-slate-300 transition hover:border-purple-400/50 hover:bg-[#11131b]"
                        >
                          <div className="flex items-center justify-between gap-2 font-medium text-sky-300">
                            <span className="truncate">
                              {cit.vahini_name} · {cleanInlineText(cit.section_title)} (p. {cit.page_start})
                            </span>
                            <span className="shrink-0 text-[10px] text-purple-300/80">
                              Read →
                            </span>
                          </div>
                          <p className="mt-0.5 line-clamp-2 text-slate-400">
                            {cleanInlineText(cit.snippet)}
                          </p>
                        </button>
                      ))}
                    </div>
                  )}
                </>
              ) : (
                <p className="text-xs text-rose-300">
                  Could not load metaphor explanation.
                </p>
              )}
            </div>
          </div>
        </div>
      )}

      {/* Full Evidence Passage Pop-up Modal */}
      {activeEvidence && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4 backdrop-blur-sm"
          onClick={() => setActiveEvidence(null)}
        >
          <div
            className="celestial-panel-gold relative flex max-h-[80vh] w-full max-w-lg flex-col overflow-hidden rounded-xl bg-[#0b0c10] shadow-2xl"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-start justify-between gap-3 border-b border-zinc-800/80 px-5 py-3.5">
              <div className="min-w-0">
                <div className="font-mono-telemetry text-[10px] font-semibold uppercase tracking-widest text-amber-300">
                  Evidence Passage
                </div>
                <div className="font-display mt-0.5 truncate text-base font-semibold text-sky-300">
                  {activeEvidence.vahini_name}
                </div>
                <div className="mt-0.5 text-xs text-slate-400">
                  {cleanInlineText(activeEvidence.section_title)} · p.{" "}
                  {activeEvidence.page_start}
                  {activeEvidence.page_end !== activeEvidence.page_start
                    ? `–${activeEvidence.page_end}`
                    : ""}
                </div>
              </div>
              <button
                type="button"
                onClick={() => setActiveEvidence(null)}
                className="rounded-lg p-1.5 text-slate-400 transition hover:bg-slate-800 hover:text-slate-100"
                aria-label="Close evidence passage"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            <div className="flex-1 space-y-3 overflow-y-auto px-5 py-4 text-[13px] leading-[1.7] text-slate-200">
              {formatPassageParagraphs(
                activeEvidence.text || activeEvidence.snippet
              ).map((para, idx) => (
                <p key={idx}>{para}</p>
              ))}
            </div>
          </div>
        </div>
      )}
    </aside>
  );
}
