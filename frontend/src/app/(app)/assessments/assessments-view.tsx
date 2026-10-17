"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { toast } from "sonner";

import { EmptyState, ErrorBlock, PageHeader, PageSkeleton } from "@/components/common";
import { Badge } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { api, errorMessage } from "@/lib/api/client";
import { percent } from "@/lib/format";
import { pageQueries, useQuery } from "@/lib/queries";

export function AssessmentsView() {
  const router = useRouter();
  const [starting, setStarting] = useState<string | null>(null);
  const data = useQuery(pageQueries.assessments);

  async function start(subjectId: string) {
    setStarting(subjectId);
    const { data: assessment, error } = await api.POST("/assessments/diagnostic", {
      body: { subject_id: subjectId },
    });
    setStarting(null);
    if (error || !assessment) {
      toast.error(errorMessage(error));
      return;
    }
    router.push(`/assessments/${assessment.id}`);
  }

  if (data.loading && !data.data) return <PageSkeleton title="Diagnostics" />;
  if (data.error) return <ErrorBlock message={data.error} onRetry={data.reload} />;
  const { subjects, assessments } = data.data!;

  return (
    <div className="flex flex-col gap-8">
      <PageHeader
        title="Diagnostics"
        description="Short multiple-choice checks across easy, medium and hard questions. Results set your starting mastery and shape your plan."
      />
      {subjects.length === 0 && (
        <EmptyState
          title="Add your syllabus first"
          action={
            <Link href="/syllabus" className={buttonVariants({ size: "sm" })}>
              Add your syllabus
            </Link>
          }
        >
          Diagnostics are built from the topics in your syllabus.
        </EmptyState>
      )}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {subjects.map((s) => {
          const topics = s.chapters.flatMap((c) => c.topics);
          const assessed = topics.filter((t) => t.mastery != null).length;
          const inProgress = assessments.find((a) => a.subject_id === s.id && a.status === "in_progress");
          const withQuestions = topics.filter((t) => t.question_count > 0).length;
          return (
            <Card key={s.id}>
              <CardHeader>
                <CardTitle>
                  <h2>{s.name}</h2>
                </CardTitle>
                <CardDescription>
                  {assessed} of {topics.length} topics assessed
                  {withQuestions < topics.length && ` · ${topics.length - withQuestions} without questions yet`}
                </CardDescription>
              </CardHeader>
              <CardContent>
                <Button onClick={() => start(s.id)} disabled={starting !== null || withQuestions === 0}>
                  {starting === s.id
                    ? "Preparing…"
                    : inProgress
                      ? `Resume (${inProgress.answered_count}/${inProgress.total_count})`
                      : assessed
                        ? "Retake diagnostic"
                        : "Start diagnostic"}
                </Button>
              </CardContent>
            </Card>
          );
        })}
      </div>

      {assessments.length > 0 && (
        <section aria-labelledby="history-heading">
          <h2 id="history-heading" className="mb-3 text-lg font-semibold">
            History
          </h2>
          <ul className="divide-y rounded-lg border">
            {assessments.map((a) => (
              <li key={a.id} className="flex flex-wrap items-center justify-between gap-2 p-3">
                <div>
                  <Link href={`/assessments/${a.id}`} className="font-medium underline-offset-4 hover:underline">
                    {a.title}
                  </Link>
                  <p className="text-sm text-muted-foreground">
                    {new Date(a.submitted_at ?? a.started_at).toLocaleString(undefined, {
                      dateStyle: "medium",
                      timeStyle: "short",
                    })}
                  </p>
                </div>
                {a.status === "submitted" ? (
                  <span className="text-sm">
                    {a.correct_count}/{a.total_count} correct ({percent((a.correct_count ?? 0) / a.total_count)})
                  </span>
                ) : (
                  <Badge variant="outline">In progress</Badge>
                )}
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}
