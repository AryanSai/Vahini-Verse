"use client";

import { ChevronDown, ChevronUp, Eye, EyeOff } from "lucide-react";
import { useState } from "react";
import type { NodeKind } from "@/components/ConstellationCanvas";

interface NodeLegendProps {
  mode: "universe" | "constellation";
  counts: Record<NodeKind, number>;
  visibleKinds: Record<NodeKind, boolean>;
  onToggleKind: (kind: NodeKind) => void;
  hidden?: boolean;
}

interface LegendItem {
  kind: NodeKind;
  label: string;
  color: string;
  shape: "hub" | "concept-cluster" | "section" | "concept";
  modes: Array<"universe" | "constellation">;
}

const LEGEND_ITEMS: LegendItem[] = [
  {
    kind: "vahini",
    label: "Vahinis",
    color: "#f59e0b",
    shape: "hub",
    modes: ["universe", "constellation"],
  },
  {
    kind: "hub_concept",
    label: "Golden Core Hubs",
    color: "#38bdf8",
    shape: "concept-cluster",
    modes: ["universe"],
  },
  {
    kind: "section",
    label: "Sections",
    color: "#38bdf8",
    shape: "section",
    modes: ["constellation"],
  },
  {
    kind: "concept",
    label: "Concepts",
    color: "#fb7185",
    shape: "concept",
    modes: ["constellation"],
  },
];

function NodeGlyph({
  shape,
  color,
}: {
  shape: LegendItem["shape"];
  color: string;
}) {
  if (shape === "hub") {
    return (
      <svg viewBox="0 0 20 20" className="h-3.5 w-3.5 shrink-0" aria-hidden="true">
        <circle cx="10" cy="10" r="7.5" fill="none" stroke={color} strokeOpacity="0.6" strokeWidth="1.3" />
        <circle cx="10" cy="10" r="4" fill={color} />
      </svg>
    );
  }
  if (shape === "concept-cluster") {
    return (
      <div className="flex items-center gap-0.5" aria-hidden="true">
        <span className="h-2 w-2 rounded-full bg-sky-400" />
        <span className="h-2 w-2 rounded-full bg-rose-400" />
      </div>
    );
  }
  if (shape === "section") {
    return (
      <svg viewBox="0 0 20 20" className="h-3.5 w-3.5 shrink-0" aria-hidden="true">
        <circle cx="10" cy="10" r="6.5" fill="none" stroke={color} strokeOpacity="0.5" strokeWidth="1.2" />
        <circle cx="10" cy="10" r="3" fill={color} />
      </svg>
    );
  }
  return <span className="h-2.5 w-2.5 shrink-0 rounded-full" style={{ backgroundColor: color }} />;
}

export default function NodeLegend({
  mode,
  counts,
  visibleKinds,
  onToggleKind,
  hidden = false,
}: NodeLegendProps) {
  const [collapsed, setCollapsed] = useState(false);

  if (hidden) return null;

  return (
    <div className="celestial-panel fixed bottom-4 left-4 z-10 hidden w-64 rounded-xl transition-all sm:block">
      <button
        type="button"
        onClick={() => setCollapsed((prev) => !prev)}
        className="flex w-full items-center justify-between px-3.5 py-2.5 text-left"
      >
        <span className="text-xs font-semibold tracking-wide text-slate-200">
          Legend
        </span>
        {collapsed ? (
          <ChevronUp className="h-3.5 w-3.5 text-slate-400" />
        ) : (
          <ChevronDown className="h-3.5 w-3.5 text-slate-400" />
        )}
      </button>

      {!collapsed && (
        <div className="border-t border-slate-800/80 px-3 py-2">
          <div className="space-y-1">
            {LEGEND_ITEMS.filter((item) => item.modes.includes(mode)).map((item) => {
              const visible = visibleKinds[item.kind];
              const count = counts[item.kind] ?? 0;
              return (
                <button
                  key={item.kind}
                  type="button"
                  onClick={() => onToggleKind(item.kind)}
                  className={`flex w-full items-center justify-between rounded-lg px-2 py-1.5 text-left transition hover:bg-slate-800/60 ${
                    visible ? "opacity-100" : "opacity-40"
                  }`}
                >
                  <div className="flex items-center gap-2.5">
                    <NodeGlyph shape={item.shape} color={item.color} />
                    <span className="text-xs text-slate-200">{item.label}</span>
                  </div>
                  <div className="flex items-center gap-2">
                    <span className="font-mono-telemetry text-[11px] text-slate-400">
                      {count}
                    </span>
                    {visible ? (
                      <Eye className="h-3.5 w-3.5 text-slate-400" />
                    ) : (
                      <EyeOff className="h-3.5 w-3.5 text-slate-500" />
                    )}
                  </div>
                </button>
              );
            })}
          </div>
          <p className="mt-2 border-t border-slate-800/70 pt-2 text-[11px] text-slate-500">
            Larger points are more connected.
          </p>
        </div>
      )}
    </div>
  );
}
