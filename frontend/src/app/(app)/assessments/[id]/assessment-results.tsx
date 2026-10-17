"use client";

import Link from "next/link";

import { MasteryBadge, SelfRating } from "@/components/common";
import { PlanChanges } from "@/components/plan-changes";
import { buttonVariants } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import type { Schemas } from "@/lib/api/client";
import { percent } from "@/lib/format";
import { cn } from "@/lib/utils";

type Assessment = Schemas["AssessmentOut"];

export function AssessmentResults({ assessment }: { assessment: Assessment }) {
  const result = assessment.result!;
  const reviewById = new Map(result.review.map((r) => [r.question_id, r]));

  return (
    <div className="flex flex-col gap-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">{assessment.title}: results</h1>
        <p className="mt-1 text-muted-foreground">
          {result.correct} of {result.total} correct ({percent(result.score)})
          {result.answered < result.total && ` · ${result.total - result.answered} unanswered`}
        </p>
      </div>

      {assessment.plan_update && (
        <PlanChanges
          trigger="assessment_submitted"
          summary={assessment.plan_update.changes}
          details={assessment.plan_update.change_details as Parameters<typeof PlanChanges>[0]["details"]}
        />
      )}

      <div className="grid gap-4 md:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>
              <h2>Looking strong</h2>
            </CardTitle>
          </CardHeader>
          <CardContent>
            {result.strengths.length ? (
              <ul className="list-disc pl-5">{result.strengths.map((s) => <li key={s}>{s}</li>)}</ul>
            ) : (
              <p className="text-sm text-muted-foreground">No clear strengths yet from this set of questions.</p>
            )}
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle>
              <h2>Needs work</h2>
            </CardTitle>
          </CardHeader>
          <CardContent>
            {result.weaknesses.length ? (
              <ul className="list-disc pl-5">{result.weaknesses.map((s) => <li key={s}>{s}</li>)}</ul>
            ) : (
              <p className="text-sm text-muted-foreground">No clear weak spots from this set of questions.</p>
            )}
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
          <table className="w-full min-w-[560px] text-sm">
            <thead className="text-left text-muted-foreground">
              <tr>
                <th className="py-1 pr-3 font-normal">Topic</th>
                <th className="py-1 pr-3 font-normal">Correct</th>
                <th className="py-1 pr-3 font-normal">You rated</th>
                <th className="py-1 font-normal">Assessed mastery</th>
              </tr>
            </thead>
            <tbody className="divide-y">
              {result.topics.map((t) => (
                <tr key={t.topic_id}>
                  <td className="py-2 pr-3">{t.topic_name}</td>
                  <td className="py-2 pr-3">
                    {t.correct}/{t.total}
                  </td>
                  <td className="py-2 pr-3">
                    <SelfRating value={t.self_rating} />
                  </td>
                  <td className="py-2">
                    <MasteryBadge band={t.mastery_band} value={t.mastery_after} provisional={t.mastery_provisional} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className="mt-3 text-xs text-muted-foreground">
            Mastery is estimated from your answers, giving more weight to harder questions. With only a few
            answers per topic it&apos;s marked provisional and will sharpen as you take more quizzes.
          </p>
        </CardContent>
      </Card>

      <div className="flex flex-wrap gap-3">
        <Link href="/planner" className={buttonVariants()}>
          Update my study plan
        </Link>
        <Link href="/assessments" className={buttonVariants({ variant: "outline" })}>
          Back to diagnostics
        </Link>
      </div>

      <section aria-labelledby="review-heading" className="flex flex-col gap-3">
        <h2 id="review-heading" className="text-lg font-semibold">
          Review answers
        </h2>
        {assessment.questions.map((q, i) => {
          const review = reviewById.get(q.question_id)!;
          return (
            <article key={q.question_id} className="rounded-lg border p-3">
              <p className="text-sm text-muted-foreground">
                {i + 1}. {q.topic_name}
              </p>
              <h3 className="font-medium">{q.stem}</h3>
              <ul className="mt-2 flex flex-col gap-1 text-sm">
                {q.options.map((o) => {
                  const isCorrect = o.id === review.correct_option_id;
                  const isChosen = o.id === review.selected_option_id;
                  return (
                    <li
                      key={o.id}
                      className={cn(
                        "rounded px-2 py-1",
                        isCorrect && "bg-emerald-100 text-emerald-950 dark:bg-emerald-950 dark:text-emerald-100",
                        isChosen && !isCorrect && "bg-red-100 text-red-950 dark:bg-red-950 dark:text-red-100",
                      )}
                    >
                      {o.text}
                      {isCorrect && <span className="ml-2 font-medium">✓ correct</span>}
                      {isChosen && !isCorrect && <span className="ml-2 font-medium">✗ your answer</span>}
                    </li>
                  );
                })}
              </ul>
              {!review.selected_option_id && <p className="mt-1 text-sm text-muted-foreground">Not answered.</p>}
              {review.explanation && <p className="mt-2 text-sm">{review.explanation}</p>}
            </article>
          );
        })}
      </section>
    </div>
  );
}
