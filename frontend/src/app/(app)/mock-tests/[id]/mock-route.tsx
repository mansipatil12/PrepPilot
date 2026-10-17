"use client";

import { useParams } from "next/navigation";
import { useCallback, useEffect, useRef, useState } from "react";
import { toast } from "sonner";

import { ErrorBlock, LoadingBlock } from "@/components/common";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { api, errorMessage, type Schemas } from "@/lib/api/client";
import { DIFFICULTY_LABELS, percent } from "@/lib/format";
import { useResource } from "@/lib/use-resource";
import { cn } from "@/lib/utils";

type Mock = Schemas["MockOut"];
type Report = Schemas["MockReportOut"];

const SOURCE_LABEL: Record<string, string> = {
  verified_pyq: "Verified past paper",
  past_paper: "Past paper (as entered)",
  generated: "AI-generated",
  seeded: "Practice",
};

function clock(seconds: number) {
  const m = Math.floor(seconds / 60);
  return `${m}:${String(seconds % 60).padStart(2, "0")}`;
}

/** Timed runner: counts down, tracks seconds per question, autosaves, auto-submits at 0. */
export function MockRunner({ mock, onReport }: { mock: Mock; onReport: (r: Report) => void }) {
  const [index, setIndex] = useState(0);
  const [answers, setAnswers] = useState<Record<string, string | null>>(() =>
    Object.fromEntries(mock.questions.map((q) => [q.question_id, q.selected_option_id ?? null])),
  );
  const [left, setLeft] = useState(mock.seconds_left ?? 0);
  const spent = useRef<Record<string, number>>({});
  const shownAt = useRef(0);
  const submitting = useRef(false);
  const question = mock.questions[index];

  const elapsedOnCurrent = useCallback(() => {
    const id = mock.questions[index].question_id;
    return (spent.current[id] ?? 0) + Math.round((Date.now() - shownAt.current) / 1000);
  }, [index, mock.questions]);

  const submit = useCallback(
    async (auto: boolean) => {
      if (submitting.current) return;
      submitting.current = true;
      const current = mock.questions[index].question_id;
      spent.current[current] = elapsedOnCurrent();
      const { data, error } = await api.POST("/mock-tests/{assessment_id}/submit", {
        params: { path: { assessment_id: mock.id } },
        body: {
          answers: Object.entries(answers)
            .filter(([, o]) => o)
            .map(([question_id, option_id]) => ({
              question_id,
              option_id,
              time_spent_seconds: spent.current[question_id] ?? null,
            })),
        },
      });
      if (error || !data) {
        submitting.current = false;
        toast.error(errorMessage(error));
        return;
      }
      if (auto) toast.message("Time's up — your test was submitted.");
      onReport(data);
    },
    [answers, elapsedOnCurrent, index, mock.id, mock.questions, onReport],
  );

  useEffect(() => {
    shownAt.current = Date.now();
  }, [index]);

  useEffect(() => {
    const deadline = Date.now() + (mock.seconds_left ?? 0) * 1000;
    const timer = window.setInterval(() => setLeft(Math.max(0, Math.round((deadline - Date.now()) / 1000))), 1000);
    return () => window.clearInterval(timer);
  }, [mock.seconds_left]);

  useEffect(() => {
    if (left === 0) void submit(true);
  }, [left, submit]);

  function go(next: number) {
    const id = question.question_id;
    spent.current[id] = elapsedOnCurrent();
    setIndex(next);
  }

  async function choose(optionId: string) {
    setAnswers((a) => ({ ...a, [question.question_id]: optionId }));
    const { error } = await api.PUT("/assessments/{assessment_id}/answers", {
      params: { path: { assessment_id: mock.id } },
      body: { question_id: question.question_id, option_id: optionId, time_spent_seconds: elapsedOnCurrent() },
    });
    if (error) toast.error(errorMessage(error));
  }

  const answered = Object.values(answers).filter(Boolean).length;
  const warn = left <= 60;
  return (
    <div className="flex flex-col gap-5">
      <div className="sticky top-0 z-10 flex flex-wrap items-center justify-between gap-3 border-b bg-background py-2">
        <h1 className="text-xl font-semibold">{mock.title}</h1>
        <div
          role="timer"
          aria-live={warn ? "assertive" : "off"}
          aria-label={`${clock(left)} remaining`}
          className={cn("rounded-md border px-3 py-1 font-mono text-lg tabular-nums", warn && "border-red-400 text-red-700 dark:text-red-300")}
        >
          {clock(left)}
        </div>
      </div>
      <nav aria-label="Questions" className="flex flex-wrap gap-1">
        {mock.questions.map((q, i) => (
          <button
            key={q.question_id}
            type="button"
            onClick={() => go(i)}
            aria-current={i === index ? "true" : undefined}
            aria-label={`Question ${i + 1}${answers[q.question_id] ? ", answered" : ""}`}
            className={cn(
              "size-8 rounded-md border text-sm",
              i === index && "ring-2 ring-ring",
              answers[q.question_id] ? "bg-primary text-primary-foreground" : "hover:bg-muted",
            )}
          >
            {i + 1}
          </button>
        ))}
      </nav>
      <section aria-labelledby="mock-stem" className="flex flex-col gap-3 rounded-xl border p-4">
        <div className="flex flex-wrap gap-2 text-sm text-muted-foreground">
          <span>{question.topic_name}</span>
          <Badge variant="outline">{DIFFICULTY_LABELS[question.difficulty]}</Badge>
          <Badge variant="outline">{SOURCE_LABEL[question.source]}</Badge>
        </div>
        <h2 id="mock-stem" className="text-lg font-medium">
          {index + 1}. {question.stem}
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
                <input type="radio" name={question.question_id} checked={checked} onChange={() => choose(o.id)} className="mt-1" />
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
        <Button variant="outline" onClick={() => go(index - 1)} disabled={index === 0}>
          Previous
        </Button>
        <span className="self-center text-sm text-muted-foreground">
          {answered} of {mock.questions.length} answered
        </span>
        {index < mock.questions.length - 1 ? (
          <Button onClick={() => go(index + 1)}>Next</Button>
        ) : (
          <Button
            onClick={() => {
              const unanswered = mock.questions.length - answered;
              if (!unanswered || window.confirm(`${unanswered} unanswered. Submit now?`)) void submit(false);
            }}
          >
            Finish test
          </Button>
        )}
      </div>
    </div>
  );
}

export function MockReport({ report }: { report: Report }) {
  return (
    <div className="flex flex-col gap-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">{report.title}: report</h1>
        <p className="mt-1 text-muted-foreground">
          {report.correct} of {report.total} correct ({percent(report.score)})
          {report.time_used_seconds != null && ` · ${clock(report.time_used_seconds)} used of ${clock(report.time_limit_seconds ?? 0)}`}
        </p>
        <p className="text-xs text-muted-foreground">{report.note}</p>
      </div>
      <div className="grid gap-4 md:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>
              <h2>Timing</h2>
            </CardTitle>
          </CardHeader>
          <CardContent className="text-sm">
            {report.timing_issues.length ? (
              <ul className="list-disc pl-5">
                {report.timing_issues.map((t) => (
                  <li key={t}>{t}</li>
                ))}
              </ul>
            ) : (
              <p>Good pacing throughout.</p>
            )}
            {report.median_seconds_per_question != null && (
              <p className="mt-2 text-muted-foreground">Typical time per question: {Math.round(report.median_seconds_per_question)} s</p>
            )}
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle>
              <h2>What to do next</h2>
            </CardTitle>
          </CardHeader>
          <CardContent>
            <ul className="list-disc pl-5 text-sm">
              {report.follow_ups.map((f) => (
                <li key={f}>{f}</li>
              ))}
            </ul>
          </CardContent>
        </Card>
      </div>
      <Card>
        <CardHeader>
          <CardTitle>
            <h2>By topic</h2>
          </CardTitle>
        </CardHeader>
        <CardContent className="overflow-x-auto">
          <table className="w-full min-w-[480px] text-sm">
            <thead className="text-left text-muted-foreground">
              <tr>
                <th className="py-1 pr-3 font-normal">Topic</th>
                <th className="py-1 pr-3 font-normal">Correct</th>
                <th className="py-1 font-normal">Time spent</th>
              </tr>
            </thead>
            <tbody className="divide-y">
              {report.per_topic.map((t) => (
                <tr key={t.topic_id}>
                  <td className="py-1.5 pr-3">
                    {t.topic_name}
                    {report.weak_topics.includes(t.topic_name) && <Badge variant="destructive" className="ml-2">Weak</Badge>}
                    {report.strengths.includes(t.topic_name) && <Badge variant="secondary" className="ml-2">Strong</Badge>}
                  </td>
                  <td className="py-1.5 pr-3 tabular-nums">
                    {t.correct}/{t.total}
                  </td>
                  <td className="py-1.5 tabular-nums">{clock(t.seconds)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </CardContent>
      </Card>
    </div>
  );
}

export function MockRoute() {
  const { id } = useParams<{ id: string }>();
  const mock = useResource(() => api.GET("/mock-tests/{assessment_id}", { params: { path: { assessment_id: id } } }));
  const [report, setReport] = useState<Report | null>(null);

  useEffect(() => {
    if (mock.data?.status === "submitted" && !report) {
      void api
        .GET("/mock-tests/{assessment_id}/report", { params: { path: { assessment_id: id } } })
        .then(({ data }) => data && setReport(data));
    }
  }, [mock.data, report, id]);

  if (mock.loading && !mock.data) return <LoadingBlock />;
  if (mock.error) return <ErrorBlock message={mock.error} onRetry={mock.reload} />;
  if (report) return <MockReport report={report} />;
  if (mock.data!.status === "submitted") return <LoadingBlock />;
  return <MockRunner mock={mock.data!} onReport={setReport} />;
}
