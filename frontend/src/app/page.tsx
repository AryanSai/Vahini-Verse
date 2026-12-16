"use client";

import {
  ArrowLeft,
  ChevronDown,
  Compass,
  Maximize2,
  MessageSquare,
  Minus,
  Orbit,
  Plus,
  RotateCcw,
  SlidersHorizontal,
  Sparkles,
  X,
} from "lucide-react";
import { useCallback, useEffect, useMemo, useState } from "react";
import AskPanel from "@/components/AskPanel";
import ConceptDrawer from "@/components/ConceptDrawer";
import ConstellationCanvas, {
  type HoveredNodeInfo,
  type LabelMode,
  type NodeKind,
} from "@/components/ConstellationCanvas";
import NodeLegend from "@/components/NodeLegend";
import SearchBar from "@/components/SearchBar";
import {
  fetchConceptParagraphs,
  fetchConstellation,
  fetchRelationExplanation,
  fetchUniverse,
} from "@/lib/api";
import type {
  ConceptParagraphsResponse,
  ConstellationResponse,
  RelationExplanationResponse,
  UniverseResponse,
} from "@/lib/types";

const KIND_LABELS: Record<NodeKind, string> = {
  vahini: "Vahini",
  hub_concept: "Core Teaching",
  section: "Section",
  concept: "Concept",
};

export default function HomePage() {
  const [universe, setUniverse] = useState<UniverseResponse | null>(null);
  const [constellation, setConstellation] =
    useState<ConstellationResponse | null>(null);
  const [mode, setMode] = useState<"universe" | "constellation">("universe");
  const [activeVahiniId, setActiveVahiniId] = useState<string | null>(null);

  const [conceptData, setConceptData] =
    useState<ConceptParagraphsResponse | null>(null);
  const [conceptLoading, setConceptLoading] = useState(false);
  const [selectedConceptId, setSelectedConceptId] = useState<string | null>(
    null
  );
  const [relationData, setRelationData] =
    useState<RelationExplanationResponse | null>(null);
  const [relationLoading, setRelationLoading] = useState(false);
  const [highlightedConceptIds, setHighlightedConceptIds] = useState<string[]>(
    []
  );
  const [conceptHistory, setConceptHistory] = useState<
    { id: string; name: string }[]
  >([]);

  const [askOpen, setAskOpen] = useState(false);
  const [highlightedVahinis, setHighlightedVahinis] = useState<string[]>([]);
  const [autoOrbit, setAutoOrbit] = useState(true);
  const [showLines, setShowLines] = useState(true);
  const [labelMode, setLabelMode] = useState<LabelMode>("major");
  const [displayOpen, setDisplayOpen] = useState(false);
  const [vahiniMenuOpen, setVahiniMenuOpen] = useState(false);
  const [hintDismissed, setHintDismissed] = useState(false);

  const [visibleKinds, setVisibleKinds] = useState<Record<NodeKind, boolean>>({
    vahini: true,
    hub_concept: true,
    section: true,
    concept: true,
  });

  const [resetTrigger, setResetTrigger] = useState(0);
  const [zoomTrigger, setZoomTrigger] = useState<{ dir: 1 | -1; seq: number } | null>(
    null
  );
  const [hoveredNode, setHoveredNode] = useState<HoveredNodeInfo | null>(null);
  const [focusedNode, setFocusedNode] = useState<{
    id: string;
    label: string;
    connectionCount: number;
  } | null>(null);
  const [clearFocusTrigger, setClearFocusTrigger] = useState(0);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetchUniverse()
      .then((data) => setUniverse(data))
      .catch((err) =>
        setError(err instanceof Error ? err.message : "Failed to load universe")
      );
  }, []);

  const handleSelectVahini = useCallback(async (vahiniId: string) => {
    setActiveVahiniId(vahiniId);
    setMode("constellation");
    setVahiniMenuOpen(false);
    setError(null);
    try {
      const data = await fetchConstellation(vahiniId);
      setConstellation(data);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to load constellation"
      );
    }
  }, []);

  const handleBackToUniverse = useCallback(() => {
    setMode("universe");
    setActiveVahiniId(null);
    setConstellation(null);
  }, []);

  const loadConceptDossier = useCallback(async (conceptId: string) => {
    setSelectedConceptId(conceptId);
    setRelationData(null);
    setHighlightedConceptIds([]);
    setConceptLoading(true);
    setError(null);
    try {
      const data = await fetchConceptParagraphs(conceptId);
      setConceptData(data);
      setHighlightedVahinis(data.vahini_groups.map((g) => g.vahini_id));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load concept");
    } finally {
      setConceptLoading(false);
    }
  }, []);

  const handleSelectConcept = useCallback(
    (conceptId: string) => {
      setConceptHistory([]);
      loadConceptDossier(conceptId);
    },
    [loadConceptDossier]
  );

  const handleNavigateFromDrawer = useCallback(
    (conceptId: string) => {
      if (conceptData?.concept) {
        setConceptHistory((prev) => [
          ...prev,
          { id: conceptData.concept.id, name: conceptData.concept.name },
        ]);
      }
      loadConceptDossier(conceptId);
    },
    [conceptData, loadConceptDossier]
  );

  const handleConceptBack = useCallback(() => {
    if (conceptHistory.length === 0) return;
    const prevStar = conceptHistory[conceptHistory.length - 1];
    setConceptHistory((prev) => prev.slice(0, -1));
    loadConceptDossier(prevStar.id);
  }, [conceptHistory, loadConceptDossier]);

  const handleSelectRelation = useCallback(
    async (
      sourceId: string,
      targetId: string,
      relationType: string,
      otherConceptId: string
    ) => {
      setHighlightedConceptIds(
        selectedConceptId
          ? [selectedConceptId, otherConceptId]
          : [sourceId, targetId]
      );
      setRelationLoading(true);
      setError(null);
      try {
        const res = await fetchRelationExplanation(
          sourceId,
          targetId,
          relationType
        );
        setRelationData(res);
        if (res.highlighted_vahinis.length > 0) {
          setHighlightedVahinis(res.highlighted_vahinis);
        }
      } catch (err) {
        setError(
          err instanceof Error ? err.message : "Failed to explain relationship"
        );
      } finally {
        setRelationLoading(false);
      }
    },
    [selectedConceptId]
  );

  const handleClearRelation = useCallback(() => {
    setRelationData(null);
    setHighlightedConceptIds([]);
    if (conceptData) {
      setHighlightedVahinis(conceptData.vahini_groups.map((g) => g.vahini_id));
    }
  }, [conceptData]);

  const handleCloseConcept = useCallback(() => {
    setConceptData(null);
    setSelectedConceptId(null);
    setRelationData(null);
    setConceptHistory([]);
    setHighlightedConceptIds([]);
    setHighlightedVahinis([]);
  }, []);

  const handleReorient = useCallback(() => {
    setMode("universe");
    setActiveVahiniId(null);
    setConstellation(null);
    setConceptData(null);
    setSelectedConceptId(null);
    setRelationData(null);
    setConceptHistory([]);
    setHighlightedConceptIds([]);
    setHighlightedVahinis([]);
    setDisplayOpen(false);
    setVahiniMenuOpen(false);
    setClearFocusTrigger((n) => n + 1);
    setResetTrigger((n) => n + 1);
  }, []);

  const handleToggleKind = useCallback((kind: NodeKind) => {
    setVisibleKinds((prev) => ({ ...prev, [kind]: !prev[kind] }));
  }, []);

  const nodeCounts = useMemo<Record<NodeKind, number>>(() => {
    if (mode === "universe" && universe) {
      return {
        vahini: universe.vahinis.length,
        hub_concept: universe.hub_concepts.length,
        section: 0,
        concept: 0,
      };
    }
    if (mode === "constellation" && constellation) {
      return {
        vahini: 1,
        hub_concept: 0,
        section: constellation.sections.length,
        concept: constellation.concepts.length,
      };
    }
    return { vahini: 0, hub_concept: 0, section: 0, concept: 0 };
  }, [mode, universe, constellation]);

  return (
    <main className="relative h-screen w-screen overflow-hidden">
      {/* 3D Celestial Cosmos */}
      <ConstellationCanvas
        mode={mode}
        universe={universe}
        constellation={constellation}
        highlightedVahinis={highlightedVahinis}
        highlightedConceptIds={highlightedConceptIds}
        selectedConceptId={selectedConceptId}
        visibleKinds={visibleKinds}
        autoOrbit={autoOrbit}
        showLines={showLines}
        labelMode={labelMode}
        resetTrigger={resetTrigger}
        zoomTrigger={zoomTrigger}
        onSelectVahini={handleSelectVahini}
        onSelectConcept={handleSelectConcept}
        onHoverNode={setHoveredNode}
        onFocusChange={setFocusedNode}
        clearFocusTrigger={clearFocusTrigger}
      />

      {/* Cosmic Initialization Loader */}
      {!universe && !error && (
        <div className="pointer-events-none fixed inset-0 z-30 flex flex-col items-center justify-center gap-4">
          <div className="relative flex h-14 w-14 items-center justify-center">
            <div className="absolute inset-0 animate-spin rounded-full border border-amber-400/25 border-t-amber-300" />
            <Sparkles className="animate-pulse-star h-5 w-5 text-amber-300" />
          </div>
          <div className="text-center">
            <p className="font-display text-xl font-semibold tracking-wide text-amber-100">
              Charting the 15 Vahini Constellations
            </p>
            <p className="font-mono-telemetry mt-1 text-[10px] uppercase tracking-widest text-slate-400">
              Aligning VahiniVerse Star Atlas...
            </p>
          </div>
        </div>
      )}

      {/* Top Editorial Header Bar */}
      <header className="pointer-events-none fixed left-0 right-0 top-0 z-20 border-b border-slate-800/70 bg-[#07080b]/80 px-4 py-2.5 backdrop-blur-xl">
        <div className="mx-auto flex items-center justify-between gap-4">
          {/* Left: Brand */}
          <div className="pointer-events-auto flex items-center gap-3">
            <button
              type="button"
              onClick={handleBackToUniverse}
              className="flex items-center gap-2.5 text-left"
            >
              <Compass className="h-5 w-5 text-amber-400" />
              <div className="flex items-baseline gap-2">
                <span className="font-display text-lg font-semibold tracking-wide text-slate-50">
                  VahiniVerse
                </span>
                <span className="hidden text-xs text-slate-500 sm:inline">
                  वाहिनीविश्व
                </span>
              </div>
            </button>
          </div>

          {/* Center: Segmented View Switcher */}
          <div className="pointer-events-auto hidden items-center rounded-lg border border-zinc-800/90 bg-[#0e1016]/90 p-0.5 md:flex">
            <button
              type="button"
              onClick={handleBackToUniverse}
              className={`rounded-md px-3 py-1 text-xs font-medium transition ${
                mode === "universe"
                  ? "bg-zinc-800 text-slate-50 shadow-sm"
                  : "text-slate-400 hover:text-slate-200"
              }`}
            >
              Universe
            </button>
            <button
              type="button"
              onClick={() => {
                if (activeVahiniId) {
                  setMode("constellation");
                } else {
                  setVahiniMenuOpen((prev) => !prev);
                }
              }}
              className={`flex items-center gap-1.5 rounded-md px-3 py-1 text-xs font-medium transition ${
                mode === "constellation"
                  ? "bg-zinc-800 text-amber-300 shadow-sm"
                  : "text-slate-400 hover:text-slate-200"
              }`}
            >
              <span>
                {mode === "constellation" && constellation
                  ? constellation.vahini.name
                  : "Constellation"}
              </span>
            </button>
          </div>

          {/* Right: Search + Ask */}
          <div className="pointer-events-auto flex flex-1 items-center justify-end gap-2.5">
            <SearchBar onSelectConcept={handleSelectConcept} />

            <button
              onClick={() => setAskOpen((prev) => !prev)}
              className={`flex shrink-0 items-center gap-2 rounded-lg border px-3.5 py-2 text-xs font-medium transition ${
                askOpen
                  ? "border-amber-400 bg-amber-400 text-slate-950"
                  : "border-slate-700/80 bg-slate-900/85 text-slate-100 hover:border-amber-400/50 hover:text-amber-200"
              }`}
            >
              <MessageSquare className="h-3.5 w-3.5" />
              <span>Ask</span>
            </button>
          </div>
        </div>
      </header>

      {/* Secondary Top-Left Floating Controls (Display & 15 Vahinis Quick-Jump) */}
      <div className="pointer-events-auto fixed left-4 top-[68px] z-20 flex items-center gap-2">
        {/* Display Popover */}
        <div className="relative">
          <button
            type="button"
            onClick={() => {
              setDisplayOpen((prev) => !prev);
              setVahiniMenuOpen(false);
            }}
            className={`celestial-panel flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium transition ${
              displayOpen
                ? "border-amber-400/50 text-amber-200"
                : "text-slate-300 hover:text-slate-100"
            }`}
          >
            <SlidersHorizontal className="h-3.5 w-3.5" />
            <span>Display</span>
          </button>

          {displayOpen && (
            <div className="celestial-panel-gold absolute left-0 top-full mt-2 w-56 rounded-xl p-3 text-xs">
              <div className="space-y-2.5">
                <label className="flex cursor-pointer items-center justify-between">
                  <span className="text-slate-200">Auto-Orbit</span>
                  <input
                    type="checkbox"
                    checked={autoOrbit}
                    onChange={(e) => setAutoOrbit(e.target.checked)}
                    className="accent-amber-400"
                  />
                </label>
                <label className="flex cursor-pointer items-center justify-between">
                  <span className="text-slate-200">Connection Lines</span>
                  <input
                    type="checkbox"
                    checked={showLines}
                    onChange={(e) => setShowLines(e.target.checked)}
                    className="accent-amber-400"
                  />
                </label>
                <div className="border-t border-slate-800/80 pt-2">
                  <div className="mb-1.5 text-[11px] text-slate-400">Star Labels</div>
                  <div className="grid grid-cols-3 gap-1 rounded-lg bg-slate-900/90 p-0.5">
                    {(["major", "all", "off"] as LabelMode[]).map((m) => (
                      <button
                        key={m}
                        type="button"
                        onClick={() => setLabelMode(m)}
                        className={`rounded-md py-1 text-[11px] capitalize transition ${
                          labelMode === m
                            ? "bg-amber-400/20 text-amber-200"
                            : "text-slate-400 hover:text-slate-200"
                        }`}
                      >
                        {m}
                      </button>
                    ))}
                  </div>
                </div>
              </div>
            </div>
          )}
        </div>

        {/* 15 Vahinis Quick-Jump Dropdown */}
        {universe && (
          <div className="relative">
            <button
              type="button"
              onClick={() => {
                setVahiniMenuOpen((prev) => !prev);
                setDisplayOpen(false);
              }}
              className="celestial-panel flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium text-slate-300 transition hover:text-slate-100"
            >
              <span>
                {activeVahiniId
                  ? constellation?.vahini.name ?? "Select Vahini"
                  : "15 Vahinis"}
              </span>
              <ChevronDown className="h-3.5 w-3.5 text-slate-400" />
            </button>

            {vahiniMenuOpen && (
              <div className="celestial-panel-gold absolute left-0 top-full mt-2 max-h-80 w-60 overflow-y-auto rounded-xl p-1.5">
                {activeVahiniId && (
                  <button
                    type="button"
                    onClick={() => {
                      handleBackToUniverse();
                      setVahiniMenuOpen(false);
                    }}
                    className="mb-1 flex w-full items-center gap-2 rounded-lg border-b border-slate-800 px-2.5 py-2 text-left text-xs font-medium text-amber-300 hover:bg-slate-800/60"
                  >
                    <ArrowLeft className="h-3.5 w-3.5" />
                    <span>All 15 Vahinis (Universe)</span>
                  </button>
                )}
                {universe.vahinis.map((v) => {
                  const active = activeVahiniId === v.id;
                  return (
                    <button
                      key={v.id}
                      type="button"
                      onClick={() => handleSelectVahini(v.id)}
                      className={`flex w-full items-center justify-between rounded-lg px-2.5 py-1.5 text-left text-xs transition ${
                        active
                          ? "bg-amber-400/20 text-amber-200"
                          : "text-slate-300 hover:bg-slate-800/70 hover:text-slate-100"
                      }`}
                    >
                      <span className="truncate">{v.name}</span>
                      <span className="font-mono-telemetry text-[10px] text-slate-500">
                        {v.chunk_count}
                      </span>
                    </button>
                  );
                })}
              </div>
            )}
          </div>
        )}

        {/* Reorient to Original 15-Vahini Constellation */}
        <button
          type="button"
          onClick={handleReorient}
          title="Reorient back to original 15-Vahini constellation"
          className="celestial-panel flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium text-slate-300 transition hover:border-amber-400/50 hover:text-amber-200"
        >
          <RotateCcw className="h-3.5 w-3.5" />
          <span>Reorient</span>
        </button>

        {focusedNode && (
          <button
            type="button"
            onClick={() => setClearFocusTrigger((n) => n + 1)}
            className="celestial-panel-gold flex items-center gap-2 rounded-lg px-2.5 py-1.5 text-[11px] text-amber-200 transition hover:border-amber-400"
          >
            <span className="max-w-[140px] truncate font-medium">
              {focusedNode.label}
            </span>
            <span className="font-mono-telemetry text-[10px] text-amber-300/75">
              {focusedNode.connectionCount} links
            </span>
            <X className="h-3 w-3" />
          </button>
        )}

        {highlightedVahinis.length > 0 && (
          <button
            type="button"
            onClick={() => setHighlightedVahinis([])}
            className="celestial-panel-gold flex items-center gap-1 rounded-lg px-2.5 py-1.5 text-[11px] text-amber-200 transition hover:border-amber-400"
          >
            <span>Clear highlights ({highlightedVahinis.length})</span>
            <X className="h-3 w-3" />
          </button>
        )}
      </div>

      {/* Hover Star Telemetry Pill */}
      {hoveredNode && (
        <div className="celestial-panel-gold pointer-events-none fixed bottom-16 left-1/2 z-20 -translate-x-1/2 rounded-xl px-4 py-2 text-center">
          <div className="flex items-center justify-center gap-2">
            <span
              className="h-2 w-2 rounded-full"
              style={{ backgroundColor: hoveredNode.color ?? "#fbbf24" }}
            />
            <span className="font-mono-telemetry text-[10px] uppercase tracking-widest text-amber-300/85">
              {KIND_LABELS[hoveredNode.kind]}
            </span>
          </div>
          <div className="font-display mt-0.5 text-base font-semibold leading-tight text-slate-50">
            {hoveredNode.label}
          </div>
          {hoveredNode.extra && (
            <div className="font-display mt-0.5 text-xs italic text-amber-200/85">
              {hoveredNode.extra}
            </div>
          )}
          {hoveredNode.sublabel && (
            <div className="font-mono-telemetry mt-0.5 text-[10px] text-slate-400">
              {hoveredNode.sublabel}
            </div>
          )}
        </div>
      )}

      {/* Interactive Star Legend (Bottom-Left) */}
      <NodeLegend
        mode={mode}
        counts={nodeCounts}
        visibleKinds={visibleKinds}
        onToggleKind={handleToggleKind}
        hidden={askOpen}
      />

      {/* Dismissible Bottom-Center Hint Pill */}
      {!hintDismissed && (
        <div className="celestial-panel fixed bottom-4 left-1/2 z-10 hidden -translate-x-1/2 items-center gap-3 rounded-lg px-3.5 py-1.5 text-[11px] text-slate-400 md:flex">
          <span>
            Drag to rotate, scroll to zoom, right-drag to pan. Click any point to open it.
          </span>
          <button
            type="button"
            onClick={() => setHintDismissed(true)}
            className="rounded p-0.5 text-slate-500 transition hover:bg-slate-800 hover:text-slate-200"
            aria-label="Dismiss navigation hint"
          >
            <X className="h-3.5 w-3.5" />
          </button>
        </div>
      )}

      {/* Bottom-Right Vertical Camera Control Stack */}
      <div
        className={`celestial-panel fixed bottom-4 z-10 flex flex-col overflow-hidden rounded-xl transition-all duration-200 ${
          conceptData || conceptLoading ? "right-4 md:right-[38rem]" : "right-4"
        }`}
      >
        <button
          type="button"
          onClick={() => setZoomTrigger((prev) => ({ dir: 1, seq: (prev?.seq ?? 0) + 1 }))}
          title="Zoom in"
          className="p-2 text-slate-300 transition hover:bg-slate-800/80 hover:text-slate-50"
          aria-label="Zoom in"
        >
          <Plus className="h-4 w-4" />
        </button>
        <button
          type="button"
          onClick={() => setZoomTrigger((prev) => ({ dir: -1, seq: (prev?.seq ?? 0) + 1 }))}
          title="Zoom out"
          className="border-t border-slate-800/80 p-2 text-slate-300 transition hover:bg-slate-800/80 hover:text-slate-50"
          aria-label="Zoom out"
        >
          <Minus className="h-4 w-4" />
        </button>
        <button
          type="button"
          onClick={() => setResetTrigger((n) => n + 1)}
          title="Reset camera view"
          className="border-t border-slate-800/80 p-2 text-slate-300 transition hover:bg-slate-800/80 hover:text-amber-300"
          aria-label="Reset camera view"
        >
          <Maximize2 className="h-4 w-4" />
        </button>
        <button
          type="button"
          onClick={() => setAutoOrbit((prev) => !prev)}
          title={autoOrbit ? "Pause auto-orbit" : "Resume auto-orbit"}
          className={`border-t border-slate-800/80 p-2 transition hover:bg-slate-800/80 ${
            autoOrbit ? "text-amber-300" : "text-slate-400"
          }`}
          aria-label="Toggle auto-orbit"
        >
          <Orbit className="h-4 w-4" />
        </button>
      </div>

      {error && (
        <div className="fixed bottom-16 left-1/2 z-40 flex -translate-x-1/2 items-center gap-2 rounded-lg border border-rose-500/50 bg-rose-950/90 px-4 py-2 text-xs text-rose-200 shadow-lg backdrop-blur-md">
          <span>{error}</span>
          <button
            onClick={() => setError(null)}
            className="rounded p-0.5 text-rose-300 hover:bg-rose-900"
            aria-label="Dismiss error"
          >
            <X className="h-3.5 w-3.5" />
          </button>
        </div>
      )}

      {/* Left Q&A Celestial Oracle Panel */}
      <AskPanel
        open={askOpen}
        activeVahiniId={activeVahiniId}
        activeVahiniName={constellation?.vahini.name ?? null}
        onClose={() => setAskOpen(false)}
        onHighlightVahinis={setHighlightedVahinis}
        onJumpToVahini={handleSelectVahini}
      />

      {/* Right Concept Dossier & Passage Drawer */}
      <ConceptDrawer
        data={conceptData}
        loading={conceptLoading}
        relationData={relationData}
        relationLoading={relationLoading}
        previousConceptName={
          conceptHistory.length > 0
            ? conceptHistory[conceptHistory.length - 1].name
            : null
        }
        onBack={handleConceptBack}
        onClose={handleCloseConcept}
        onSelectConcept={handleNavigateFromDrawer}
        onSelectRelation={handleSelectRelation}
        onClearRelation={handleClearRelation}
        onHighlightConcepts={setHighlightedConceptIds}
        onJumpToVahini={handleSelectVahini}
      />
    </main>
  );
}
