"use client";

import { Fragment, useState } from "react";

import { Badge } from "@/components/ui/badge";
import type { Schemas } from "@/lib/api/client";
import { cn } from "@/lib/utils";

type AskOut = Schemas["AskOut"];
type Citation = Schemas["CitationOut"];
type Chunk = Schemas["RetrievedChunkOut"];
type WithoutNotes = Schemas["WithoutNotesOut"];

/** "p. 3", "§ Hallucination" or "no page numbers" for a cited passage. */
export function whereLabel(c: { page?: number | null; section?: string | null }) {
  if (c.page != null) return `p. ${c.page}`;
  if (c.section) return `§ ${c.section}`;
  return "no page numbers";
}

function CitationChip({ c, active, onClick }: { c: Citation; active: boolean; onClick: () => void }) {
  return (
    <button
      type="button"
      onClick={onClick}
      aria-pressed={active}
      aria-label={`Source ${c.id}: ${c.filename}, ${whereLabel(c)}`}
      className={cn(
        "mx-0.5 inline-flex items-center rounded-md border px-1.5 py-0 align-baseline text-xs font-medium transition-colors",
        active ? "border-primary bg-primary text-primary-foreground" : "bg-muted hover:bg-muted/70",
      )}
    >
      {c.id}
    </button>
  );
}

/** The answer text with each [S1] marker turned into a clickable chip showing the passage. */
export function CitedAnswer({ answer, citations }: { answer: string; citations: Citation[] }) {
  const byId = new Map(citations.map((c) => [c.id, c]));
  const [selected, setSelected] = useState<string | null>(null);
  const toggle = (id: string) => setSelected((s) => (s === id ? null : id));
  const current = selected ? byId.get(selected) : undefined;

  return (
    <div className="flex flex-col gap-3">
      {answer.split(/\n\s*\n/).map((para, i) => (
        <p key={i} className="text-sm leading-relaxed whitespace-pre-line">
          {para.split(/(\[S\d+\])/).map((part, j) => {
            const id = part.match(/^\[(S\d+)\]$/)?.[1];
            const c = id ? byId.get(id) : undefined;
            if (!c) return <Fragment key={j}>{id ? "" : part}</Fragment>;
            return <CitationChip key={j} c={c} active={selected === c.id} onClick={() => toggle(c.id)} />;
          })}
        </p>
      ))}
      {citations.length > 0 && (
        <div className="flex flex-wrap items-center gap-2 border-t pt-3 text-xs text-muted-foreground">
          <span>Sources:</span>
          {citations.map((c) => (
            <button
              key={c.id}
              type="button"
              onClick={() => toggle(c.id)}
              aria-pressed={selected === c.id}
              className={cn(
                "rounded-full border px-2 py-0.5 text-left transition-colors",
                selected === c.id ? "border-primary text-foreground" : "hover:bg-muted",
              )}
            >
              <span className="font-medium text-foreground">{c.id}</span> {c.filename} · {whereLabel(c)}
            </button>
          ))}
        </div>
      )}
      {current && (
        <blockquote className="rounded-lg border-l-4 border-primary bg-muted/50 p-3 text-sm" aria-live="polite">
          <p className="mb-1 text-xs font-medium text-muted-foreground">
            {current.id} · {current.filename} · {whereLabel(current)} · BM25 {current.score.toFixed(2)}
          </p>
          {current.snippet}
        </blockquote>
      )}
    </div>
  );
}

function highlight(text: string, terms: string[]) {
  if (!terms.length) return text;
  const escaped = terms.map((t) => t.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"));
  const re = new RegExp(`\\b(${escaped.join("|")})(s|es)?\\b`, "gi");
  const parts: (string | { m: string })[] = [];
  let last = 0;
  for (const match of text.matchAll(re)) {
    parts.push(text.slice(last, match.index), { m: match[0] });
    last = match.index + match[0].length;
  }
  parts.push(text.slice(last));
  return parts.map((p, i) =>
    typeof p === "string" ? (
      <Fragment key={i}>{p}</Fragment>
    ) : (
      <mark key={i} className="rounded bg-yellow-200/70 px-0.5 dark:bg-yellow-500/30">
        {p.m}
      </mark>
    ),
  );
}

/** Explainability: the chunks BM25 retrieved, their scores and the words that matched. */
export function RetrievalPanel({ result }: { result: AskOut }) {
  const max = Math.max(...result.retrieval.map((r) => r.score), 1e-9);
  return (
    <details className="rounded-lg border p-3">
      <summary className="cursor-pointer text-sm font-medium">Show how it found this</summary>
      <div className="mt-3 flex flex-col gap-3 text-sm">
        <p className="text-muted-foreground">
          Searched {result.chunks_searched} chunks from {result.materials_searched} file
          {result.materials_searched === 1 ? "" : "s"}. Your question became the keywords{" "}
          {result.query_terms.length ? (
            result.query_terms.map((t) => (
              <code key={t} className="mx-0.5 rounded bg-muted px-1">
                {t}
              </code>
            ))
          ) : (
            <em>(none left after removing stopwords)</em>
          )}
          . Each chunk was scored with BM25: rare keywords count more (IDF), repeats help with diminishing returns (TF),
          and long chunks are slightly penalised.
        </p>
        {result.retrieval.length === 0 && <p>No chunk shared a keyword with the question.</p>}
        <ol className="flex flex-col gap-2">
          {result.retrieval.map((r: Chunk) => (
            <li key={r.id} className="rounded-md border p-2">
              <div className="mb-1 flex flex-wrap items-center gap-2 text-xs">
                <Badge variant="secondary">{r.id}</Badge>
                <span className="font-medium">{r.filename}</span>
                <span className="text-muted-foreground">
                  {whereLabel(r)} · chunk {r.chunk_index + 1}
                </span>
                <span className="ml-auto tabular-nums">BM25 {r.score.toFixed(2)}</span>
              </div>
              <div className="mb-2 h-1.5 rounded bg-muted" aria-hidden="true">
                <div className="h-1.5 rounded bg-primary" style={{ width: `${(r.score / max) * 100}%` }} />
              </div>
              <p className="text-xs text-muted-foreground">Matched: {r.matched_terms.join(", ")}</p>
              <p className="mt-1 line-clamp-4 text-xs whitespace-pre-line">{highlight(r.text, r.matched_terms)}</p>
            </li>
          ))}
        </ol>
      </div>
    </details>
  );
}

export function AnswerLabels({ result }: { result: AskOut }) {
  return (
    <div className="flex flex-col gap-2">
      <div className="flex flex-wrap items-center gap-2">
        {result.ai_generated ? (
          <Badge>AI-generated{result.model ? ` · ${result.model}` : ""}</Badge>
        ) : (
          <Badge variant="outline">Extract from your notes (no AI)</Badge>
        )}
        {result.is_mock && <Badge variant="secondary">Demo mode: no AI configured</Badge>}
        <Badge variant={result.covered ? "secondary" : "destructive"}>
          {result.covered ? "Found in your notes" : "Not covered by your notes"}
        </Badge>
      </div>
      <ul className="text-xs text-muted-foreground">
        {result.labels.map((l) => (
          <li key={l}>• {l}</li>
        ))}
      </ul>
    </div>
  );
}

export function WithoutNotesAnswer({ w }: { w: WithoutNotes }) {
  return (
    <div className="flex flex-col gap-2">
      <div className="flex flex-wrap gap-2">
        <Badge variant="destructive">{w.label}</Badge>
        {w.available && <Badge>AI-generated{w.model ? ` · ${w.model}` : ""}</Badge>}
        {w.is_mock && <Badge variant="secondary">Demo mode: no AI configured</Badge>}
      </div>
      <p className={cn("text-sm whitespace-pre-line", !w.available && "text-muted-foreground")}>{w.answer}</p>
      {w.available && (
        <p className="text-xs text-muted-foreground">No sources: nothing here can be checked against your notes.</p>
      )}
    </div>
  );
}
