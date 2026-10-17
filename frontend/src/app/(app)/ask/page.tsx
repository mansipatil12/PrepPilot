"use client";

import Link from "next/link";
import { useState } from "react";
import type { FormEvent } from "react";
import { toast } from "sonner";

import { EmptyState, ErrorBlock, PageHeader, PageSkeleton } from "@/components/common";
import { AnswerLabels, CitedAnswer, RetrievalPanel, WithoutNotesAnswer } from "@/components/notes-answer";
import { Button, buttonVariants } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Textarea } from "@/components/ui/textarea";
import { api, errorMessage, type Schemas } from "@/lib/api/client";
import { queries, useQuery } from "@/lib/queries";

type AskOut = Schemas["AskOut"];

function Explainer() {
  return (
    <Card>
      <CardHeader>
        <CardTitle>
          <h2>How this works</h2>
        </CardTitle>
      </CardHeader>
      <CardContent className="grid gap-3 text-sm sm:grid-cols-3">
        <div>
          <h3 className="font-medium">Retrieval-augmented generation (RAG)</h3>
          <p className="text-muted-foreground">
            Your notes are split into small chunks. The chunks that best match your question are found with BM25 keyword
            scoring, and only those are given to the AI, which must answer from them and cite them like [S1].
          </p>
        </div>
        <div>
          <h3 className="font-medium">Why grounding reduces hallucination</h3>
          <p className="text-muted-foreground">
            A language model predicts likely-sounding words, so without sources it can be fluent but wrong. Grounded in your
            notes, it has the facts in front of it, can say &ldquo;your notes don&apos;t cover this&rdquo;, and every claim
            links to a passage you can check.
          </p>
        </div>
        <div>
          <h3 className="font-medium">Generative vs discriminative AI</h3>
          <p className="text-muted-foreground">
            This page uses <strong>generative</strong> AI: it writes a new answer. The Model Lab classifier is{" "}
            <strong>discriminative</strong>: it only predicts a label (will you get the next question right or wrong).
          </p>
        </div>
      </CardContent>
    </Card>
  );
}

export default function AskPage() {
  const materials = useQuery(queries.materials);
  const [question, setQuestion] = useState("");
  const [selected, setSelected] = useState<string[]>([]);
  const [compare, setCompare] = useState(false);
  const [asking, setAsking] = useState(false);
  const [result, setResult] = useState<AskOut | null>(null);

  async function ask(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setAsking(true);
    const { data, error } = await api.POST("/notes/ask", {
      body: {
        question,
        material_ids: selected.length ? selected : null,
        compare_without_notes: compare,
      },
    });
    setAsking(false);
    if (error) {
      toast.error(errorMessage(error));
      return;
    }
    setResult(data);
  }

  if (materials.loading && !materials.data) return <PageSkeleton title="Ask my notes" />;
  if (materials.error) return <ErrorBlock message={materials.error} onRetry={materials.reload} />;
  const readable = (materials.data ?? []).filter((m) => m.extraction_status === "ok");
  const toggle = (id: string) => setSelected((s) => (s.includes(id) ? s.filter((x) => x !== id) : [...s, id]));

  return (
    <div className="flex flex-col gap-6">
      <PageHeader
        title="Ask my notes"
        description="Ask a question and get an answer taken only from the notes you uploaded, with the page each fact came from."
      />

      <Card>
        <CardContent className="pt-4">
          {readable.length === 0 && (
            <EmptyState
              title="Upload your notes first"
              className="mb-4"
              action={
                <Link href="/materials" className={buttonVariants({ size: "sm" })}>
                  Upload notes
                </Link>
              }
            >
              Answers come only from notes you&apos;ve uploaded, and you haven&apos;t uploaded any readable notes yet. Add a
              PDF, Markdown or text file on the Materials page, then come back and ask.
            </EmptyState>
          )}
          <form onSubmit={ask} className="flex flex-col gap-3">
            <label className="flex flex-col gap-1 text-sm">
              Your question
              <Textarea
                value={question}
                onChange={(e) => setQuestion(e.target.value)}
                minLength={3}
                maxLength={500}
                required
                placeholder="e.g. What does the TRACE checklist stand for?"
              />
            </label>
            {readable.length > 1 && (
              <fieldset className="text-sm">
                <legend className="mb-1">Search only these files (optional, default: all)</legend>
                <div className="flex flex-wrap gap-x-4 gap-y-1">
                  {readable.map((m) => (
                    <label key={m.id} className="flex items-center gap-1.5">
                      <input type="checkbox" checked={selected.includes(m.id)} onChange={() => toggle(m.id)} />
                      <span className="break-all">{m.filename}</span>
                    </label>
                  ))}
                </div>
              </fieldset>
            )}
            <label className="flex items-center gap-2 text-sm">
              <input type="checkbox" checked={compare} onChange={(e) => setCompare(e.target.checked)} />
              Compare: also answer without my notes (shows how AI can hallucinate)
            </label>
            <div>
              <Button type="submit" disabled={asking || question.trim().length < 3}>
                {asking ? "Searching your notes…" : "Ask"}
              </Button>
            </div>
          </form>
        </CardContent>
      </Card>

      {result && (
        <section aria-label="Answer" className={result.without_notes ? "grid gap-4 lg:grid-cols-2" : "flex flex-col gap-4"}>
          <Card>
            <CardHeader>
              <CardTitle>
                <h2>From your notes</h2>
              </CardTitle>
              <CardDescription>{result.question}</CardDescription>
            </CardHeader>
            <CardContent className="flex flex-col gap-4">
              <AnswerLabels result={result} />
              <CitedAnswer answer={result.answer} citations={result.citations} />
              <RetrievalPanel result={result} />
            </CardContent>
          </Card>
          {result.without_notes && (
            <Card>
              <CardHeader>
                <CardTitle>
                  <h2>Without your notes</h2>
                </CardTitle>
                <CardDescription>The same question, asked with no notes at all.</CardDescription>
              </CardHeader>
              <CardContent>
                <WithoutNotesAnswer w={result.without_notes} />
              </CardContent>
            </Card>
          )}
        </section>
      )}

      <Explainer />
    </div>
  );
}
