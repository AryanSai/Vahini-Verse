"use client";

import { Search, Sparkles, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { searchConcepts } from "@/lib/api";
import type { ConceptSearchHit } from "@/lib/types";

interface SearchBarProps {
  onSelectConcept: (conceptId: string) => void;
}

export default function SearchBar({ onSelectConcept }: SearchBarProps) {
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<ConceptSearchHit[]>([]);
  const [loading, setLoading] = useState(false);
  const [open, setOpen] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);
  const containerRef = useRef<HTMLDivElement>(null);

  // Keyboard shortcut: Cmd+K or / to focus search, Escape to close
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        inputRef.current?.focus();
      } else if (
        e.key === "/" &&
        document.activeElement?.tagName !== "INPUT" &&
        document.activeElement?.tagName !== "TEXTAREA"
      ) {
        e.preventDefault();
        inputRef.current?.focus();
      } else if (e.key === "Escape") {
        setOpen(false);
        inputRef.current?.blur();
      }
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, []);

  // Close dropdown on outside click
  useEffect(() => {
    const handleClickOutside = (e: MouseEvent) => {
      if (containerRef.current && !containerRef.current.contains(e.target as Node)) {
        setOpen(false);
      }
    };
    document.addEventListener("mousedown", handleClickOutside);
    return () => document.removeEventListener("mousedown", handleClickOutside);
  }, []);

  useEffect(() => {
    const trimmed = query.trim();
    if (trimmed.length < 2) {
      setResults([]);
      setOpen(false);
      return;
    }

    const timer = setTimeout(async () => {
      setLoading(true);
      try {
        const res = await searchConcepts(trimmed, 12);
        setResults(res.results);
        setOpen(true);
      } catch (e) {
        console.error(e);
      } finally {
        setLoading(false);
      }
    }, 220);

    return () => clearTimeout(timer);
  }, [query]);

  return (
    <div ref={containerRef} className="relative w-full max-w-xs sm:max-w-sm">
      <div className="flex items-center gap-2 rounded-full border border-[#f4efe6]/20 bg-[#0b0f1c]/85 px-3.5 py-1.5 backdrop-blur-md transition focus-within:border-[#f6c453]/65">
        <Search className="h-4 w-4 shrink-0 text-[#f6c453]" />
        <input
          ref={inputRef}
          type="text"
          value={query}
          onFocus={() => {
            if (results.length > 0) setOpen(true);
          }}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Search stars & Sanskrit concepts (prema, jnana)..."
          className="w-full bg-transparent text-sm text-[#f4efe6] placeholder-[#f4efe6]/45 focus:outline-none"
        />
        {query ? (
          <button
            onClick={() => {
              setQuery("");
              setResults([]);
              setOpen(false);
            }}
            className="rounded-full p-0.5 text-slate-400 transition hover:bg-slate-800 hover:text-slate-100"
            aria-label="Clear search"
          >
            <X className="h-3.5 w-3.5" />
          </button>
        ) : (
          <kbd className="font-mono-telemetry hidden shrink-0 rounded border border-zinc-700/80 bg-zinc-900/90 px-1.5 py-0.5 text-[10px] text-zinc-400 sm:inline-block">
            ⌘K
          </kbd>
        )}
      </div>

      {open && (
        <div className="celestial-panel-gold absolute left-0 right-0 top-full z-40 mt-2 max-h-96 overflow-y-auto rounded-2xl p-1.5">
          {loading ? (
            <div className="px-3 py-6 text-center text-xs text-slate-400">
              Scanning the star atlas...
            </div>
          ) : results.length === 0 ? (
            <div className="px-3 py-6 text-center text-xs text-slate-400">
              No star concepts found for &ldquo;{query}&rdquo;
            </div>
          ) : (
            results.map((hit) => (
              <button
                key={hit.id}
                onClick={() => {
                  onSelectConcept(hit.id);
                  setOpen(false);
                }}
                className="group flex w-full items-start justify-between gap-3 rounded-xl px-3 py-2.5 text-left transition hover:bg-amber-500/10"
              >
                <div className="min-w-0">
                  <div className="flex items-center gap-2 text-sm font-medium text-slate-100 group-hover:text-amber-200">
                    <Sparkles className="h-3.5 w-3.5 shrink-0 text-amber-400" />
                    <span className="truncate">{hit.name}</span>
                  </div>
                  {hit.sanskrit_terms.length > 0 && (
                    <div className="font-display mt-0.5 truncate text-sm italic text-amber-300/85">
                      {hit.sanskrit_terms.join(" · ")}
                    </div>
                  )}
                  {hit.definition && (
                    <p className="mt-0.5 line-clamp-1 text-[11px] text-slate-400">
                      {hit.definition}
                    </p>
                  )}
                </div>
                <span className="font-mono-telemetry shrink-0 rounded-full border border-slate-700/80 bg-slate-900/90 px-2 py-0.5 text-[10px] text-slate-300">
                  {hit.chunk_count}
                </span>
              </button>
            ))
          )}
        </div>
      )}
    </div>
  );
}
