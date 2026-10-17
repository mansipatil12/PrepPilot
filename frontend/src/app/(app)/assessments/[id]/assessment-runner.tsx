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

/** One question at a time. Each answer is saved immediately so the student can resume later. */
export function AssessmentRunner({
  assessment,
  onSubmitted,
}: {
  assessment: Assessment;
  onSubmitted: (a: Assessment) => void;
}) {
  const [index, setIndex] = useState(() => {
    const firstUnanswered = assessment.questions.findIndex((q) => !q.selected_option_id);
    return firstUnanswered === -1 ? 0 : firstUnanswered;
  });
  const [answers, setAnswers] = useState<Record<string, string | null>>(() =>
    Object.fromEntries(assessment.questions.map((q) => [q.question_id, q.selected_option_id ?? null])),
  );
  const [submitting, setSubmitting] = useState(false);

  const question = assessment.questions[index];
  const answered = Object.values(answers).filter(Boolean).length;
  const total = assessment.questions.length;

  async function choose(optionId: string) {
    setAnswers((a) => ({ ...a, [question.question_id]: optionId }));
    const { error } = await api.PUT("/assessments/{assessment_id}/answers", {
      params: { path: { assessment_id: assessment.id } },
      body: { question_id: question.question_id, option_id: optionId },
    });
    if (error) toast.error(`Answer not saved: ${errorMessage(error)}`);
  }

  async function submit() {
    const unanswered = total - answered;
    if (unanswered > 0 && !window.confirm(`${unanswered} question(s) unanswered. Submit anyway?`)) return;
    setSubmitting(true);
    const { data, error } = await api.POST("/assessments/{assessment_id}/submit", {
      params: { path: { assessment_id: assessment.id } },
      body: {
        answers: Object.entries(answers)
          .filter(([, option]) => option)
          .map(([question_id, option_id]) => ({ question_id, option_id })),
      },
    });
    setSubmitting(false);
    if (error || !data) {
      toast.error(errorMessage(error));
      return;
    }
    onSubmitted(data);
  }

  return (
    <div className="mx-auto flex max-w-2xl flex-col gap-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">{assessment.title}</h1>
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
