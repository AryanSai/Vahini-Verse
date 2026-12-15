"use client";

import { ArrowUpRight, BookOpen, Sparkles, X } from "lucide-react";
import { cleanInlineText, formatPassageParagraphs } from "@/lib/formatText";
import type { ConceptParagraphsResponse } from "@/lib/types";

interface ConceptDrawerProps {
  data: ConceptParagraphsResponse | null;
  loading: boolean;
  onClose: () => void;
  onSelectConcept: (conceptId: string) => void;
  onJumpToVahini: (vahiniId: string) => void;
}

export default function ConceptDrawer({
  data,
  loading,
  onClose,
  onSelectConcept,
  onJumpToVahini,
}: ConceptDrawerProps) {
  if (!loading && !data) return null;

  return (
    <aside className="celestial-panel-gold fixed bottom-4 right-4 top-[68px] z-30 flex w-[calc(100%-2rem)] max-w-xl flex-col overflow-hidden rounded-xl bg-[#0b0c10]/92">
      {/* Header */}
      <div className="flex items-start justify-between border-b border-zinc-800/80 px-5 py-4">
        <div className="min-w-0">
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
                  {data.related_concepts.map((rel, i) => (
                    <button
                      key={`${rel.id}-${i}`}
                      onClick={() => onSelectConcept(rel.id)}
                      className="rounded-full border border-slate-700/80 bg-slate-900/85 px-3 py-1 text-xs text-slate-200 transition hover:border-amber-400/60 hover:bg-amber-500/10 hover:text-amber-200"
                    >
                      <span className="text-slate-400">{rel.relation_type}:</span>{" "}
                      {rel.name}
                    </button>
                  ))}
                </div>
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
                      {group.chunks.map((ch) => (
                        <div
                          key={ch.chunk_id}
                          className="rounded-lg border border-zinc-800/90 bg-[#090a0f]/85 p-3"
                        >
                          <div className="mb-2 flex items-center justify-between gap-2 text-[11px] text-slate-400">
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
                          <div className="space-y-2.5 text-[13px] leading-[1.65] text-slate-200">
                            {formatPassageParagraphs(ch.text).map((para, idx) => (
                              <p key={idx} className="text-left">
                                {para}
                              </p>
                            ))}
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </>
        ) : null}
      </div>
    </aside>
  );
}
