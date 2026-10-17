"use client";

import { useState } from "react";
import { toast } from "sonner";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { api, errorMessage, type Schemas } from "@/lib/api/client";
import { DIFFICULTY_LABELS } from "@/lib/format";
import { cn } from "@/lib/utils";

type Mistake = Schemas["MistakeOut"];

export const CATEGORY_LABELS: Record<string, string> = {
  conceptual: "Misunderstood the concept",
  formula_or_method: "Wrong formula or method",
  calculation: "Calculation error",
  misread_question: "Misread the question",
  forgotten: "Forgot it",
  careless: "Careless slip",
};

const STATUS_LABELS: Record<string, string> = {
  open: "Not reviewed",
  reviewed: "Reviewed — confirm it with a later correct answer",
  resolved: "Resolved",
};

const selectClass =
  "h-8 rounded-lg border border-input bg-transparent px-2 text-sm outline-none focus-visible:border-ring focus-visible:ring-3 focus-visible:ring-ring/50";

export function MistakeCard({ mistake, onChanged }: { mistake: Mistake; onChanged: (m: Mistake) => void }) {
  const [retrying, setRetrying] = useState(false);
  const [retryResult, setRetryResult] = useState<Schemas["RetryOut"] | null>(null);
  const [category, setCategory] = useState(mistake.error_category ?? "");
  const [note, setNote] = useState(mistake.note ?? "");
  const [pending, setPending] = useState(false);
  const path = { params: { path: { mistake_id: mistake.id } } };
  // Hide the answer while the student is retrying.
  const revealAnswer = !retrying || retryResult !== null;

  async function review() {
    setPending(true);
    const { data, error } = await api.POST("/mistakes/{mistake_id}/review", {
      ...path,
      body: { error_category: (category || null) as Mistake["error_category"], note },
    });
    setPending(false);
    if (error || !data) {
      toast.error(errorMessage(error));
      return;
    }
    toast.success("Saved");
    onChanged(data);
  }

  async function retry(optionId: string) {
    const { data, error } = await api.POST("/mistakes/{mistake_id}/retry", { ...path, body: { option_id: optionId } });
    if (error || !data) {
      toast.error(errorMessage(error));
      return;
    }
    setRetryResult(data);
    onChanged({ ...mistake, status: data.status });
  }

  return (
    <article className="flex flex-col gap-3 rounded-lg border p-4" aria-label={`Mistake: ${mistake.stem}`}>
      <div className="flex flex-wrap items-center gap-2 text-sm text-muted-foreground">
        <span>
          {mistake.topic_name} · {mistake.chapter_name}
        </span>
        <Badge variant="outline">{DIFFICULTY_LABELS[mistake.difficulty]}</Badge>
        <Badge variant={mistake.status === "resolved" ? "secondary" : "outline"}>{STATUS_LABELS[mistake.status]}</Badge>
        {mistake.wrong_count > 1 && <Badge variant="destructive">Wrong {mistake.wrong_count} times</Badge>}
      </div>
      <h3 className="font-medium">{mistake.stem}</h3>

      <ul className="flex flex-col gap-1 text-sm">
        {mistake.options.map((o) => {
          const isCorrect = o.id === mistake.correct_option_id;
          const wasYours = o.id === mistake.your_answer_id;
          if (retrying && !retryResult) {
            return (
              <li key={o.id}>
                <button type="button" onClick={() => retry(o.id)} className="w-full rounded-md border px-2 py-1 text-left hover:bg-muted">
                  {o.text}
                </button>
              </li>
            );
          }
          return (
            <li
              key={o.id}
              className={cn(
                "rounded px-2 py-1",
                revealAnswer && isCorrect && "bg-emerald-100 text-emerald-950 dark:bg-emerald-950 dark:text-emerald-100",
                wasYours && !isCorrect && "bg-red-100 text-red-950 dark:bg-red-950 dark:text-red-100",
              )}
            >
              {o.text}
              {revealAnswer && isCorrect && <span className="ml-2 font-medium">✓ correct</span>}
              {wasYours && !isCorrect && <span className="ml-2 font-medium">✗ your answer</span>}
            </li>
          );
        })}
      </ul>

      {retryResult && (
        <p role="status" className={cn("text-sm font-medium", retryResult.correct ? "text-emerald-700 dark:text-emerald-300" : "text-red-700 dark:text-red-300")}>
          {retryResult.correct
            ? retryResult.status === "resolved"
              ? "Correct — resolved!"
              : "Correct. It's marked resolved once it's reviewed and you get it right again after a day."
            : "Not quite — read the explanation and try again later."}
        </p>
      )}
      {revealAnswer && mistake.explanation && <p className="text-sm">{mistake.explanation}</p>}
      {mistake.later_topic_accuracy && (
        <p className="text-xs text-muted-foreground">
          Since then on this topic: {mistake.later_topic_accuracy.correct}/{mistake.later_topic_accuracy.answered} other questions right.
        </p>
      )}

      {mistake.status !== "resolved" && (
        <div className="flex flex-col gap-2 border-t pt-3">
          <div className="flex flex-wrap items-end gap-2">
            <label className="flex flex-col gap-1 text-sm">
              What went wrong? (optional)
              <select value={category} onChange={(e) => setCategory(e.target.value)} className={selectClass}>
                <option value="">Not sure</option>
                {Object.entries(CATEGORY_LABELS).map(([k, v]) => (
                  <option key={k} value={k}>
                    {v}
                  </option>
                ))}
              </select>
            </label>
            <Button size="sm" onClick={review} disabled={pending}>
              {mistake.status === "open" ? "Mark reviewed" : "Save"}
            </Button>
            {!retrying ? (
              <Button size="sm" variant="outline" onClick={() => { setRetrying(true); setRetryResult(null); }}>
                Try again
              </Button>
            ) : (
              <Button size="sm" variant="ghost" onClick={() => { setRetrying(false); setRetryResult(null); }}>
                Done
              </Button>
            )}
          </div>
          <label className="flex flex-col gap-1 text-sm">
            Note to self (optional)
            <Textarea value={note} onChange={(e) => setNote(e.target.value)} rows={2} maxLength={2000} />
          </label>
        </div>
      )}
    </article>
  );
}
