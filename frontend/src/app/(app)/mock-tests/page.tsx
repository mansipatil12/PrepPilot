"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { toast } from "sonner";

import { ErrorBlock, PageHeader, PageSkeleton } from "@/components/common";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { api, errorMessage } from "@/lib/api/client";
import { percent } from "@/lib/format";
import { useResource } from "@/lib/use-resource";

const selectClass =
  "h-8 rounded-lg border border-input bg-transparent px-2.5 text-sm outline-none focus-visible:border-ring focus-visible:ring-3 focus-visible:ring-ring/50";

export default function MockTestsPage() {
  const router = useRouter();
  const data = useResource(async () => {
    const [mocks, subjects] = await Promise.all([api.GET("/mock-tests"), api.GET("/subjects")]);
    if (mocks.error || subjects.error) return { error: mocks.error ?? subjects.error };
    return { data: { mocks: mocks.data!, subjects: subjects.data! } };
  });
  const [subjectId, setSubjectId] = useState("");
  const [minutes, setMinutes] = useState(30);
  const [preferPast, setPreferPast] = useState(true);
  const [starting, setStarting] = useState(false);

  async function start() {
    if (!window.confirm(`The ${minutes}-minute timer starts as soon as you begin. Ready?`)) return;
    setStarting(true);
    const { data: mock, error } = await api.POST("/mock-tests", {
      body: { subject_id: subjectId || null, minutes, prefer_past_papers: preferPast },
    });
    setStarting(false);
    if (error || !mock) {
      toast.error(errorMessage(error));
      return;
    }
    router.push(`/mock-tests/${mock.id}`);
  }

  if (data.loading && !data.data) return <PageSkeleton title="Mock tests" />;
  if (data.error) return <ErrorBlock message={data.error} onRetry={data.reload} />;
  const { mocks, subjects } = data.data!;

  return (
    <div className="flex flex-col gap-6">
      <PageHeader
        title="Mock tests"
        description={
          <>
            Timed, exam-style practice across the syllabus, weighted by exam weightage. Add questions from real papers in{" "}
            <Link href="/past-papers" className="underline underline-offset-4">Past papers</Link>.
          </>
        }
      />
      <Card>
        <CardHeader>
          <CardTitle>
            <h2>New mock test</h2>
          </CardTitle>
          <CardDescription>About 2 minutes per question. Answers after time-up don&apos;t count.</CardDescription>
        </CardHeader>
        <CardContent className="flex flex-wrap items-end gap-3">
          <label className="flex flex-col gap-1 text-sm">
            Subject
            <select value={subjectId} onChange={(e) => setSubjectId(e.target.value)} className={selectClass}>
              <option value="">All subjects</option>
              {subjects.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.name}
                </option>
              ))}
            </select>
          </label>
          <label className="flex flex-col gap-1 text-sm">
            Length
            <select value={minutes} onChange={(e) => setMinutes(Number(e.target.value))} className={selectClass}>
              {[10, 20, 30, 45, 60, 90, 120, 180].map((m) => (
                <option key={m} value={m}>
                  {m} minutes
                </option>
              ))}
            </select>
          </label>
          <label className="flex items-center gap-2 text-sm">
            <input type="checkbox" checked={preferPast} onChange={(e) => setPreferPast(e.target.checked)} />
            Prefer past-paper questions
          </label>
          <Button onClick={start} disabled={starting}>
            {starting ? "Preparing…" : "Start"}
          </Button>
        </CardContent>
      </Card>

      {mocks.length > 0 && (
        <section aria-labelledby="past-mocks" className="flex flex-col gap-2">
          <h2 id="past-mocks" className="text-lg font-semibold">
            Your mock tests
          </h2>
          <ul className="divide-y rounded-lg border">
            {mocks.map((m) => (
              <li key={m.id} className="flex flex-wrap items-center justify-between gap-2 p-3">
                <div>
                  <Link href={`/mock-tests/${m.id}`} className="font-medium underline-offset-4 hover:underline">
                    {m.title}
                  </Link>
                  <p className="text-sm text-muted-foreground">
                    {new Date(m.started_at).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" })} ·{" "}
                    {Math.round((m.time_limit_seconds ?? 0) / 60)} min
                  </p>
                </div>
                {m.status === "submitted" ? (
                  <span className="text-sm tabular-nums">
                    {m.correct_count}/{m.total_count} ({percent((m.correct_count ?? 0) / m.total_count)})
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
