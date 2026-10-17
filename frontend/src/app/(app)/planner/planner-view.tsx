"use client";

import Link from "next/link";
import { useState } from "react";
import { toast } from "sonner";

import { ErrorBlock, PageHeader, PageSkeleton } from "@/components/common";
import { PlanChanges } from "@/components/plan-changes";
import { TaskCard } from "@/components/task-card";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Button, buttonVariants } from "@/components/ui/button";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { api, errorMessage, type Schemas } from "@/lib/api/client";
import { dateLabel, minutesLabel, todayIso } from "@/lib/format";
import { syncPlan, useQuery, type Query } from "@/lib/queries";

type Plan = Schemas["PlanOut"];
type Task = Schemas["TaskOut"];

// Overdue tasks are marked missed (and the plan adapted) by the daily sync. It runs alongside
// the read; the plan is read again only if the sync changed it.
const planQuery: Query<Plan> = {
  key: "study-plans/current",
  load: async () => {
    const [sync, first] = await Promise.all([syncPlan(), api.GET("/study-plans/current")]);
    return sync.changed ? api.GET("/study-plans/current") : first;
  },
};

export function PlannerView() {
  const plan = useQuery(planQuery);
  const [generating, setGenerating] = useState(false);
  const [showPast, setShowPast] = useState(false);

  async function generate() {
    setGenerating(true);
    const { data, error } = await api.POST("/study-plans/generate");
    setGenerating(false);
    if (error || !data) {
      toast.error(errorMessage(error));
      return;
    }
    plan.setData(data);
    toast.success(`Plan version ${data.version} ready`);
  }

  function replaceTask(updated: Task) {
    const current = plan.data as Plan;
    // A moved task changes day, so rebuild the day buckets.
    const tasks = current.days.flatMap((d) => d.tasks).map((t) => (t.id === updated.id ? updated : t));
    const byDay = new Map<string, Task[]>();
    for (const t of tasks) byDay.set(t.date, [...(byDay.get(t.date) ?? []), t]);
    const capacity = new Map(current.days.map((d) => [d.date, d]));
    plan.setData({
      ...current,
      days: [...byDay.keys()].sort().map((date) => ({
        date,
        capacity_minutes: capacity.get(date)?.capacity_minutes ?? 0,
        note: capacity.get(date)?.note ?? null,
        planned_minutes: byDay.get(date)!.reduce((sum, t) => sum + t.duration_minutes, 0),
        tasks: byDay.get(date)!.sort((a, b) => a.sequence - b.sequence),
      })),
    });
  }

  const generateButton = (
    <Button onClick={generate} disabled={generating}>
      {generating ? "Planning…" : plan.data ? "Regenerate plan" : "Generate my plan"}
    </Button>
  );

  if (plan.loading && !plan.data) return <PageSkeleton title="Study plan" />;
  if (plan.errorCode === "no_plan" || plan.errorCode === "profile_required") {
    return (
      <>
        <PageHeader title="Study plan" />
        <Card>
          <CardHeader>
            <CardTitle>No plan yet</CardTitle>
            <CardDescription>
              The plan is built from your syllabus, exam dates, study time and diagnostic results.
              Taking a <Link href="/assessments" className="underline underline-offset-4">diagnostic</Link> first
              makes it much more accurate.
            </CardDescription>
          </CardHeader>
          <div className="px-4 pb-4">{generateButton}</div>
        </Card>
      </>
    );
  }
  if (plan.error) return <ErrorBlock message={plan.error} onRetry={plan.reload} />;

  const data = plan.data as Plan;
  const today = todayIso();
  const days = data.days.filter((d) => showPast || d.date >= today);
  const { feasibility } = data;

  return (
    <div className="flex flex-col gap-6">
      <PageHeader
        title="Study plan"
        description={`Version ${data.version} · ${dateLabel(data.start_date)} to ${dateLabel(data.end_date)}`}
        actions={generateButton}
      />

      {!feasibility.feasible && (
        <Alert role="alert" className="border-warn/40 bg-warn-bg text-warn">
          <AlertTitle>Not everything fits before your exams</AlertTitle>
          <AlertDescription className="flex flex-col gap-2">
            <p>{feasibility.message}</p>
            {feasibility.shortfalls.map((s) => (
              <p key={s.subject_id}>
                <span className="font-medium">{s.subject_name}</span> (exam {dateLabel(s.exam_date)}): may not fit —{" "}
                {s.topics.map((t) => String((t as { name: string }).name)).join(", ")}.
              </p>
            ))}
            <p>
              <Link href="/settings" className={buttonVariants({ variant: "outline", size: "sm" })}>
                Adjust study time
              </Link>
            </p>
          </AlertDescription>
        </Alert>
      )}
      {feasibility.warnings.map((w) => (
        <Alert key={w}>
          <AlertDescription>{w}</AlertDescription>
        </Alert>
      ))}
      {data.trigger !== "manual" ? (
        <PlanChanges trigger={data.trigger} summary={data.changes} details={data.change_details ?? []} />
      ) : (
        data.changes && <p className="text-sm text-muted-foreground">What changed: {data.changes}</p>
      )}

      <label className="flex items-center gap-2 text-sm">
        <input type="checkbox" checked={showPast} onChange={(e) => setShowPast(e.target.checked)} />
        Show past days
      </label>

      {days.length === 0 && <p className="text-muted-foreground">Nothing scheduled from today. Regenerate to plan ahead.</p>}
      {days.map((day) => (
        <section key={day.date} aria-labelledby={`day-${day.date}`} className="flex flex-col gap-2">
          <div className="flex flex-wrap items-baseline justify-between gap-2">
            <h2 id={`day-${day.date}`} className="text-lg font-semibold">
              {day.date === today ? "Today" : dateLabel(day.date, { weekday: "long" })}
            </h2>
            <span className="text-sm text-muted-foreground">
              {minutesLabel(day.planned_minutes)} of {minutesLabel(day.capacity_minutes)} available
            </span>
          </div>
          <div className="flex flex-col gap-2">
            {day.tasks.map((t) => (
              <TaskCard key={t.id} task={t} onChanged={replaceTask} />
            ))}
          </div>
        </section>
      ))}
    </div>
  );
}
