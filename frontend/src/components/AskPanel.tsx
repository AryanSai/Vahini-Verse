"use client";

import {
  ArrowUpRight,
  ChevronDown,
  ChevronUp,
  Globe,
  MessageSquare,
  RotateCcw,
  Send,
  ShieldAlert,
  Sparkles,
  X,
} from "lucide-react";
import { FormEvent, Fragment, ReactNode, useEffect, useRef, useState } from "react";
import { askVahinisStream } from "@/lib/api";
import { cleanInlineText, formatPassageParagraphs } from "@/lib/formatText";
import type { AskCitation, ChatTurn } from "@/lib/types";

interface ChatMessageItem {
  id: string;
  role: "user" | "assistant";
  content: string;
  citations?: AskCitation[];
  retrieval_mode?: string;
  guardrail_triggered?: boolean;
  guardrail_reason?: string | null;
}

function renderInlineMarkdown(text: string): ReactNode[] {
  const parts = text.split(/(\*\*[^*]+\*\*|\*[^*]+\*)/g);
  return parts.map((part, i) => {
    if (part.startsWith("**") && part.endsWith("**") && part.length > 4) {
      return (
        <strong key={i} className="font-semibold text-amber-100">
          {part.slice(2, -2)}
        </strong>
      );
    }
    if (part.startsWith("*") && part.endsWith("*") && part.length > 2) {
      return (
        <em key={i} className="italic text-amber-200/90">
          {part.slice(1, -1)}
        </em>
      );
    }
    return <Fragment key={i}>{part}</Fragment>;
  });
}

function renderMarkdownAnswer(answer: string): ReactNode {
  const lines = answer.split(/\r?\n/);
  const blocks: ReactNode[] = [];
  let listItems: string[] = [];

  const flushList = (keyPrefix: string) => {
    if (listItems.length === 0) return;
    blocks.push(
      <ul key={keyPrefix} className="list-disc space-y-1.5 pl-4 text-slate-100">
        {listItems.map((item, idx) => (
          <li key={idx}>{renderInlineMarkdown(item)}</li>
        ))}
      </ul>
    );
    listItems = [];
  };

  lines.forEach((rawLine, idx) => {
    const line = rawLine.trim();
    if (!line) {
      flushList(`list-${idx}`);
      return;
    }
    const bulletMatch = line.match(/^(?:[-*•]|\d+\.)\s+(.+)$/);
    if (bulletMatch) {
      listItems.push(bulletMatch[1]);
      return;
    }
    flushList(`list-${idx}`);
    if (line.startsWith("### ") || line.startsWith("## ")) {
      blocks.push(
        <h4 key={idx} className="font-display pt-1 text-base font-semibold text-amber-200">
          {renderInlineMarkdown(line.replace(/^#{2,3}\s+/, ""))}
        </h4>
      );
    } else if (!line.startsWith("|")) {
      blocks.push(<p key={idx}>{renderInlineMarkdown(line)}</p>);
    }
  });
  flushList("list-end");
  return blocks;
}

interface AskPanelProps {
  open: boolean;
  activeVahiniId: string | null;
  activeVahiniName: string | null;
  onClose: () => void;
  onHighlightVahinis: (vahiniIds: string[]) => void;
  onJumpToVahini: (vahiniId: string) => void;
}

export default function AskPanel({
  open,
  activeVahiniId,
  activeVahiniName,
  onClose,
  onHighlightVahinis,
  onJumpToVahini,
}: AskPanelProps) {
  const [question, setQuestion] = useState("");
  const [scopeToCurrent, setScopeToCurrent] = useState(false);
  const [loading, setLoading] = useState(false);
  const [messages, setMessages] = useState<ChatMessageItem[]>([]);
  const [apiHistory, setApiHistory] = useState<ChatTurn[]>([]);
  const [compactedSummary, setCompactedSummary] = useState<string | null>(null);
  const [expandedCitations, setExpandedCitations] = useState<Record<string, boolean>>({});
  const [error, setError] = useState<string | null>(null);
  const [activeCitation, setActiveCitation] = useState<AskCitation | null>(null);

  const scrollEndRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (open) {
      scrollEndRef.current?.scrollIntoView({ behavior: "smooth" });
    }
  }, [messages, loading, open]);

  if (!open) return null;

  const isScoped = Boolean(activeVahiniId && scopeToCurrent);

  const handleClearChat = () => {
    setMessages([]);
    setApiHistory([]);
    setCompactedSummary(null);
    setExpandedCitations({});
    setError(null);
    onHighlightVahinis([]);
  };

  const submitQuestion = async (rawQuestion: string) => {
    const q = rawQuestion.trim();
    if (!q || loading) return;

    const userMsgId = `u-${Date.now()}`;
    setMessages((prev) => [...prev, { id: userMsgId, role: "user", content: q }]);
    setQuestion("");
    setLoading(true);
    setError(null);

    try {
      const filter = isScoped && activeVahiniId ? [activeVahiniId] : null;
      const assistantMsgId = `a-${Date.now()}`;
      let createdBubble = false;
      let streamedText = "";

      await askVahinisStream(q, filter, 8, apiHistory, compactedSummary, {
        onMetadata: (meta) => {
          createdBubble = true;
          setMessages((prev) => [
            ...prev,
            {
              id: assistantMsgId,
              role: "assistant",
              content: "",
              citations: meta.citations,
              retrieval_mode: meta.retrieval_mode,
            },
          ]);
          setExpandedCitations((prev) => ({ ...prev, [assistantMsgId]: true }));
          onHighlightVahinis(meta.highlighted_vahinis);
        },
        onDelta: (delta) => {
          streamedText += delta;
          if (!createdBubble) {
            createdBubble = true;
            setMessages((prev) => [
              ...prev,
              { id: assistantMsgId, role: "assistant", content: streamedText },
            ]);
          } else {
            setMessages((prev) =>
              prev.map((m) =>
                m.id === assistantMsgId ? { ...m, content: streamedText } : m
              )
            );
          }
        },
        onDone: (res) => {
          if (!createdBubble) {
            createdBubble = true;
            setMessages((prev) => [
              ...prev,
              {
                id: assistantMsgId,
                role: "assistant",
                content: res.answer,
                citations: res.citations,
                retrieval_mode: res.retrieval_mode,
                guardrail_triggered: res.guardrail_triggered,
                guardrail_reason: res.guardrail_reason,
              },
            ]);
          } else {
            setMessages((prev) =>
              prev.map((m) =>
                m.id === assistantMsgId
                  ? {
                      ...m,
                      content: res.answer,
                      citations: res.citations,
                      retrieval_mode: res.retrieval_mode,
                      guardrail_triggered: res.guardrail_triggered,
                      guardrail_reason: res.guardrail_reason,
                    }
                  : m
              )
            );
          }
          setExpandedCitations((prev) => ({ ...prev, [assistantMsgId]: true }));

          const nextHistory: ChatTurn[] = [
            ...apiHistory,
            { role: "user", content: q },
            { role: "assistant", content: res.answer },
          ];

          if (res.compacted && res.compacted_summary) {
            setCompactedSummary(res.compacted_summary);
            setApiHistory(nextHistory.slice(-6));
          } else {
            setApiHistory(nextHistory);
          }

          onHighlightVahinis(res.highlighted_vahinis);
        },
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to query VahiniVerse");
    } finally {
      setLoading(false);
    }
  };

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    void submitQuestion(question);
  };

  return (
    <aside className="celestial-panel-gold fixed bottom-4 right-4 top-[84px] z-30 flex w-[calc(100%-2rem)] max-w-md flex-col overflow-hidden rounded-2xl bg-[#0b0f1c]/92">
      {/* Header */}
      <div className="border-b border-zinc-800/80 px-5 py-3.5">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <MessageSquare className="h-4 w-4 text-amber-400" />
            <h2 className="font-display text-xl font-semibold tracking-wide text-slate-50">
              Ask the Vahinis
            </h2>
            {compactedSummary && (
              <span
                className="font-mono-telemetry rounded-full border border-sky-400/35 bg-sky-500/10 px-2 py-0.5 text-[9px] uppercase tracking-wider text-sky-300"
                title="Older turns compacted to preserve context without drift"
              >
                Memory Compacted
              </span>
            )}
          </div>
          <div className="flex items-center gap-1">
            {messages.length > 0 && (
              <button
                type="button"
                onClick={handleClearChat}
                className="rounded-lg p-1.5 text-slate-400 transition hover:bg-slate-800/80 hover:text-amber-200"
                title="Start new conversation"
                aria-label="Clear conversation"
              >
                <RotateCcw className="h-4 w-4" />
              </button>
            )}
            <button
              onClick={onClose}
              className="rounded-lg p-1 text-slate-400 transition hover:bg-slate-800/80 hover:text-slate-100"
              aria-label="Close Ask panel"
            >
              <X className="h-5 w-5" />
            </button>
          </div>
        </div>

        {/* Explicit Scope Toggle when inside a Vahini */}
        {activeVahiniId && (
          <div className="mt-3 flex items-center gap-1 rounded-full border border-slate-800 bg-slate-900/80 p-0.5 text-[11px]">
            <button
              type="button"
              onClick={() => setScopeToCurrent(false)}
              className={`flex flex-1 items-center justify-center gap-1.5 rounded-full px-2.5 py-1 font-medium transition ${
                !scopeToCurrent
                  ? "border border-amber-400/40 bg-amber-400/20 text-amber-200"
                  : "text-slate-400 hover:text-slate-200"
              }`}
            >
              <Globe className="h-3 w-3" />
              <span>All 15 Vahinis</span>
            </button>
            <button
              type="button"
              onClick={() => setScopeToCurrent(true)}
              className={`flex flex-1 items-center justify-center gap-1.5 truncate rounded-full px-2.5 py-1 font-medium transition ${
                scopeToCurrent
                  ? "border border-sky-400/40 bg-sky-400/20 text-sky-200"
                  : "text-slate-400 hover:text-slate-200"
              }`}
            >
              <Sparkles className="h-3 w-3 shrink-0" />
              <span className="truncate">
                {activeVahiniName?.replace(" Vahini", "") ?? "Current Vahini"}
              </span>
            </button>
          </div>
        )}
      </div>

      {/* Body */}
      <div className="flex-1 space-y-4 overflow-y-auto px-5 py-4">
        {messages.length === 0 && !loading && (
          <div className="space-y-3 text-xs text-slate-400">
            <p className="leading-relaxed">
              Ask any spiritual question across the 15 Vahinis, then ask follow-ups
              freely. Answers stay grounded in retrieved passages and illuminate the
              cited constellations in 3D.
            </p>
            <div className="space-y-2 pt-1">
              {[
                "What does Prema Vahini say about selfless love (prema)?",
                "Compare Bhakti and Jnana across the Vahinis.",
                "How do discrimination (viveka) and detachment (vairagya) relate?",
                "What metaphor does Baba use to describe the restless mind?",
              ].map((sample) => (
                <button
                  key={sample}
                  type="button"
                  onClick={() => void submitQuestion(sample)}
                  className="block w-full rounded-xl border border-slate-800/90 bg-slate-900/60 px-3.5 py-2.5 text-left text-slate-300 transition hover:border-amber-400/45 hover:bg-amber-500/5 hover:text-amber-100"
                >
                  {sample}
                </button>
              ))}
            </div>
          </div>
        )}

        {messages.map((msg, idx) => {
          if (msg.role === "user") {
            return (
              <div key={msg.id} className="flex justify-end">
                <div className="max-w-[85%] rounded-2xl rounded-tr-sm border border-amber-400/30 bg-amber-400/15 px-3.5 py-2 text-sm text-amber-50">
                  {msg.content}
                </div>
              </div>
            );
          }

          const isLatest = idx === messages.length - 1;
          const isCitOpen = expandedCitations[msg.id] ?? isLatest;
          const citations = msg.citations ?? [];

          return (
            <div key={msg.id} className="space-y-2.5">
              <div className="rounded-xl border border-amber-500/25 bg-slate-900/75 p-4">
                <div className="mb-2 flex items-center justify-between">
                  <div
                    className={`flex items-center gap-1.5 text-[11px] font-medium uppercase tracking-wider ${
                      msg.guardrail_triggered ? "text-rose-300" : "text-amber-400"
                    }`}
                  >
                    {msg.guardrail_triggered ? (
                      <>
                        <ShieldAlert className="h-3.5 w-3.5" />
                        <span>
                          Guardrail Active
                          {msg.guardrail_reason ? ` · ${msg.guardrail_reason}` : ""}
                        </span>
                      </>
                    ) : (
                      <>
                        <Sparkles className="h-3.5 w-3.5" />
                        <span>Grounded Answer</span>
                      </>
                    )}
                  </div>
                  {msg.retrieval_mode && (
                    <span className="font-mono-telemetry rounded-full border border-slate-700/80 bg-slate-950/70 px-2 py-0.5 text-[10px] text-slate-400">
                      {msg.retrieval_mode}
                    </span>
                  )}
                </div>
                <div className="space-y-2.5 text-sm leading-relaxed text-slate-100">
                  {renderMarkdownAnswer(msg.content)}
                </div>
              </div>

              {citations.length > 0 && (
                <div>
                  <button
                    type="button"
                    onClick={() =>
                      setExpandedCitations((prev) => ({
                        ...prev,
                        [msg.id]: !isCitOpen,
                      }))
                    }
                    className="font-mono-telemetry mb-1.5 flex w-full items-center justify-between text-[10px] font-semibold uppercase tracking-widest text-slate-400 hover:text-slate-200"
                  >
                    <span>Cited Constellations ({citations.length})</span>
                    {isCitOpen ? (
                      <ChevronUp className="h-3.5 w-3.5" />
                    ) : (
                      <ChevronDown className="h-3.5 w-3.5" />
                    )}
                  </button>
                  {isCitOpen && (
                    <div className="space-y-2">
                      {citations.map((cit) => (
                        <button
                          key={cit.chunk_id}
                          onClick={() => setActiveCitation(cit)}
                          className="group block w-full rounded-xl border border-slate-800/90 bg-slate-900/55 p-3 text-left transition hover:border-sky-400/50 hover:bg-slate-900/85"
                        >
                          <div className="flex items-center justify-between text-xs font-medium text-sky-300">
                            <span className="flex items-center gap-1 group-hover:text-sky-200">
                              {cit.vahini_name}
                              <span className="text-[10px] text-amber-300/80">
                                · Read →
                              </span>
                            </span>
                            <span className="font-mono-telemetry text-[10px] text-slate-400">
                              p. {cit.page_start}
                              {cit.page_end !== cit.page_start ? `–${cit.page_end}` : ""}
                            </span>
                          </div>
                          <div className="mt-0.5 text-[11px] text-slate-400">
                            {cleanInlineText(cit.section_title)}
                          </div>
                          <p className="mt-1.5 line-clamp-3 text-xs leading-relaxed text-slate-300">
                            {cleanInlineText(cit.snippet)}
                          </p>
                        </button>
                      ))}
                    </div>
                  )}
                </div>
              )}
            </div>
          );
        })}

        {loading && (
          <div className="flex items-center gap-2.5 rounded-xl border border-amber-500/20 bg-slate-900/50 px-4 py-3 text-xs text-slate-300">
            <Sparkles className="animate-pulse-star h-4 w-4 shrink-0 text-amber-400" />
            <span>Scanning constellations &amp; synthesizing grounded answer...</span>
          </div>
        )}

        {error && (
          <div className="rounded-xl border border-rose-500/40 bg-rose-500/10 p-3 text-xs text-rose-200">
            {error}
          </div>
        )}

        <div ref={scrollEndRef} />
      </div>

      {/* Input */}
      <form onSubmit={handleSubmit} className="border-t border-zinc-800/80 p-3">
        <div className="flex items-center gap-2 rounded-lg border border-zinc-700/80 bg-[#12141b] px-3 py-2 focus-within:border-amber-400/70">
          <input
            type="text"
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            placeholder={
              messages.length > 0
                ? "Ask a follow-up question..."
                : isScoped
                  ? `Ask within ${activeVahiniName ?? "this Vahini"}...`
                  : "Ask across all 15 Vahinis..."
            }
            className="w-full bg-transparent text-sm text-slate-100 placeholder-slate-400 focus:outline-none"
          />
          <button
            type="submit"
            disabled={loading || !question.trim()}
            className="rounded-full bg-amber-400 p-1.5 text-slate-950 transition hover:bg-amber-300 disabled:opacity-40"
            aria-label="Send question"
          >
            <Send className="h-3.5 w-3.5" />
          </button>
        </div>
      </form>

      {/* Full Citation Passage Modal */}
      {activeCitation && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4 backdrop-blur-sm"
          onClick={() => setActiveCitation(null)}
        >
          <div
            className="celestial-panel-gold relative flex max-h-[80vh] w-full max-w-lg flex-col overflow-hidden rounded-xl bg-[#0b0c10] shadow-2xl"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-start justify-between gap-3 border-b border-zinc-800/80 px-5 py-3.5">
              <div className="min-w-0">
                <div className="font-mono-telemetry text-[10px] font-semibold uppercase tracking-widest text-amber-300">
                  Cited Passage
                </div>
                <div className="font-display mt-0.5 truncate text-base font-semibold text-sky-300">
                  {activeCitation.vahini_name}
                </div>
                <div className="mt-0.5 text-xs text-slate-400">
                  {cleanInlineText(activeCitation.section_title)} · p.{" "}
                  {activeCitation.page_start}
                  {activeCitation.page_end !== activeCitation.page_start
                    ? `–${activeCitation.page_end}`
                    : ""}
                </div>
              </div>
              <button
                type="button"
                onClick={() => setActiveCitation(null)}
                className="rounded-lg p-1.5 text-slate-400 transition hover:bg-slate-800 hover:text-slate-100"
                aria-label="Close cited passage"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            <div className="flex-1 space-y-3 overflow-y-auto px-5 py-4 text-[13px] leading-[1.7] text-slate-200">
              {formatPassageParagraphs(
                activeCitation.text || activeCitation.snippet
              ).map((para, idx) => (
                <p key={idx}>{para}</p>
              ))}
            </div>
            <div className="border-t border-zinc-800/80 px-5 py-2.5">
              <button
                type="button"
                onClick={() => {
                  const vid = activeCitation.vahini_id;
                  setActiveCitation(null);
                  onJumpToVahini(vid);
                }}
                className="inline-flex items-center gap-1 text-xs font-medium text-amber-300 transition hover:text-amber-200"
              >
                <span>Open {activeCitation.vahini_name} Constellation</span>
                <ArrowUpRight className="h-3.5 w-3.5" />
              </button>
            </div>
          </div>
        </div>
      )}
    </aside>
  );
}
