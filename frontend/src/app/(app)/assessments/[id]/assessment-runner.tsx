"use client";

import { useState } from "react";
import { toast } from "sonner";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Progress } from "@/components/ui/progress";
import { api, errorMessage, type Schemas } from "@/lib/api/client";
import { DIFFICULTY_LABELS } from "@/lib/format";
import { cn } from "@/lib/utils";

type Assessment = Schemas["AssessmentOut"];

const CONFIDENCE: [number, string][] = [
  [1, "Guessing"],
  [2, "Fairly sure"],
  [3, "Certain"],
];

/** One question at a time. Each answer is saved immediately so the student can resume later. */
type Answer = { question_id: string; option_id: string | null; confidence: number | null };

export function AssessmentRunner({
  assessment,
  onSubmitted,
  submit: customSubmit,
  compact = false,
}: {
  assessment: Assessment;
  onSubmitted: (a: Assessment) => void;
  /** Override how answers are submitted (e.g. a learning-session stage quiz). */
  submit?: (answers: Answer[]) => Promise<{ data?: Assessment; error?: unknown }>;
  compact?: boolean;
}) {
  const [index, setIndex] = useState(() => {
    const firstUnanswered = assessment.questions.findIndex((q) => !q.selected_option_id);
    return firstUnanswered === -1 ? 0 : firstUnanswered;
  });
  const [answers, setAnswers] = useState<Record<string, string | null>>(() =>
    Object.fromEntries(assessment.questions.map((q) => [q.question_id, q.selected_option_id ?? null])),
  );
  const [confidence, setConfidence] = useState<Record<string, number | null>>(() =>
    Object.fromEntries(assessment.questions.map((q) => [q.question_id, q.confidence ?? null])),
  );
  const [submitting, setSubmitting] = useState(false);

  const question = assessment.questions[index];
  const answered = Object.values(answers).filter(Boolean).length;
  const total = assessment.questions.length;

  async function save(optionId: string | null, sure: number | null) {
    const { error } = await api.PUT("/assessments/{assessment_id}/answers", {
      params: { path: { assessment_id: assessment.id } },
      body: { question_id: question.question_id, option_id: optionId, confidence: sure },
    });
    if (error) toast.error(`Answer not saved: ${errorMessage(error)}`);
  }

  async function choose(optionId: string) {
    setAnswers((a) => ({ ...a, [question.question_id]: optionId }));
    await save(optionId, confidence[question.question_id]);
  }

  async function chooseConfidence(sure: number) {
    setConfidence((c) => ({ ...c, [question.question_id]: sure }));
    const optionId = answers[question.question_id];
    if (optionId) await save(optionId, sure);
  }

  async function submit() {
    const unanswered = total - answered;
    if (unanswered > 0 && !window.confirm(`${unanswered} question(s) unanswered. Submit anyway?`)) return;
    setSubmitting(true);
    const chosen: Answer[] = Object.entries(answers)
      .filter(([, option]) => option)
      .map(([question_id, option_id]) => ({
        question_id,
        option_id,
        confidence: confidence[question_id] ?? null,
      }));
    const { data, error } = customSubmit
      ? await customSubmit(chosen)
      : await api.POST("/assessments/{assessment_id}/submit", {
          params: { path: { assessment_id: assessment.id } },
          body: { answers: chosen },
        });
    setSubmitting(false);
    if (error || !data) {
      toast.error(errorMessage(error));
      return;
    }
    onSubmitted(data);
  }

  return (
    <div className={cn("flex flex-col gap-6", !compact && "mx-auto max-w-2xl")}>
      <div>
        <h1 className={cn("font-semibold tracking-tight", compact ? "text-lg" : "text-2xl")}>{assessment.title}</h1>
        {assessment.resumed && <p className="text-sm text-muted-foreground">Resuming where you left off.</p>}
        {(assessment.skipped_topics?.length ?? 0) > 0 && (
          <p className="text-sm text-muted-foreground">
            No questions yet for: {assessment.skipped_topics!.map((t) => t.name).join(", ")}.
          </p>
        )}
      </div>

      <Progress value={(answered / total) * 100} aria-label={`${answered} of ${total} answered`}>
        <span className="text-sm text-muted-foreground">
          Question {index + 1} of {total} · {answered} answered
        </span>
      </Progress>

      <section aria-labelledby="question-stem" className="flex flex-col gap-4 rounded-xl border p-4">
        <div className="flex flex-wrap gap-2 text-sm text-muted-foreground">
          <span>{question.topic_name}</span>
          <Badge variant="outline">{DIFFICULTY_LABELS[question.difficulty]}</Badge>
          {question.source === "generated" && <Badge variant="outline">AI-generated</Badge>}
        </div>
        <h2 id="question-stem" className="text-lg font-medium">
          {question.stem}
        </h2>
        <fieldset className="flex flex-col gap-2">
          <legend className="sr-only">Choose one answer</legend>
          {question.options.map((o, i) => {
            const checked = answers[question.question_id] === o.id;
            return (
              <label
                key={o.id}
                className={cn(
                  "flex cursor-pointer items-start gap-3 rounded-lg border p-3 has-focus-visible:ring-3 has-focus-visible:ring-ring/50",
                  checked ? "border-primary bg-primary/5" : "hover:bg-muted",
                )}
              >
                <input
                  type="radio"
                  name={question.question_id}
                  checked={checked}
                  onChange={() => choose(o.id)}
                  className="mt-1"
                />
                <span>
                  <span className="mr-2 font-medium">{String.fromCharCode(65 + i)}.</span>
                  {o.text}
                </span>
              </label>
            );
          })}
        </fieldset>
        <fieldset className="flex flex-wrap items-center gap-2 border-t pt-3">
          <legend className="sr-only">How sure are you? (optional)</legend>
          <span className="text-sm text-muted-foreground" aria-hidden>
            How sure are you? (optional)
          </span>
          {CONFIDENCE.map(([value, label]) => {
            const checked = confidence[question.question_id] === value;
            return (
              <label
                key={value}
                className={cn(
                  "cursor-pointer rounded-full border px-3 py-1 text-sm has-focus-visible:ring-3 has-focus-visible:ring-ring/50",
                  checked ? "border-primary bg-primary text-primary-foreground" : "hover:bg-muted",
                )}
              >
                <input
                  type="radio"
                  className="sr-only"
                  name={`sure-${question.question_id}`}
                  checked={checked}
                  onChange={() => chooseConfidence(value)}
                />
                {label}
              </label>
            );
          })}
        </fieldset>
      </section>

      <div className="flex flex-wrap justify-between gap-2">
        <Button variant="outline" onClick={() => setIndex(index - 1)} disabled={index === 0}>
          Previous
        </Button>
        {index < total - 1 ? (
          <Button onClick={() => setIndex(index + 1)}>Next</Button>
        ) : (
          <Button onClick={submit} disabled={submitting || answered === 0}>
            {submitting ? "Submitting…" : "Submit answers"}
          </Button>
        )}
      </div>
      {index < total - 1 && answered > 0 && (
        <div className="text-right">
          <Button variant="link" onClick={submit} disabled={submitting}>
            Submit now
          </Button>
        </div>
      )}
    </div>
  );
}
