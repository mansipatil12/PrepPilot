"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect } from "react";

import { ErrorBlock, MasteryBadge } from "@/components/common";
import { NextAnswerCard } from "@/components/next-answer-card";
import { PlanChanges } from "@/components/plan-changes";
import { ReadinessPanel } from "@/components/readiness-panel";
import { TaskCard } from "@/components/task-card";
import { Badge } from "@/components/ui/badge";
import { buttonVariants } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import { api, type Schemas } from "@/lib/api/client";
import { dateLabel, daysLeftLabel, minutesLabel, percent } from "@/lib/format";
import { useAuth } from "@/lib/auth";
import { prefetchRoute, syncPlan, useQuery, type Query } from "@/lib/queries";

import { DashboardSkeleton } from "./dashboard-skeleton";

type Dashboard = Schemas["DashboardOut"];

/**
 * The plan sync and the dashboard read run side by side. Only if the sync changed the plan
 * (rare: once a day at most) is the dashboard read again, so the usual cost is one round trip.
 */
const dashboardQuery: Query<Dashboard & { backlog: boolean }> = {
  key: "dashboard",
  load: async () => {
    // Warm the panels further down the page at the same time.
    prefetchRoute("/dashboard");
    const [sync, first] = await Promise.all([syncPlan(), api.GET("/dashboard")]);
    const res = sync.changed ? await api.GET("/dashboard") : first;
    if (!res.data) return { error: (res as { error?: unknown }).error };
    return { data: { ...res.data, backlog: sync.backlog } };
  },
};

// The demo pages people usually open next, fetched once the dashboard is idle.
function prefetchLikelyNext() {
  const run = () => {
    prefetchRoute("/model-lab");
    prefetchRoute("/ask");
  };
  if ("requestIdleCallback" in window) window.requestIdleCallback(run, { timeout: 3000 });
  else setTimeout(run, 1500);
}

function NextStep({ setup }: { setup: Dashboard["setup"] }) {
  const step = !setup.subjects
    ? { text: "Add your syllabus", href: "/syllabus" }
    : !setup.exams
      ? { text: "Add your exam dates", href: "/exams" }
      : !setup.diagnostic
        ? { text: "Take a diagnostic so the plan knows where you stand", href: "/assessments" }
        : !setup.plan
          ? { text: "Generate your study plan", href: "/planner" }
          : null;
  if (!step) return null;
  return (
    <Card className="border-primary/40">
      <CardHeader>
        <CardTitle>
          <h2>Next step</h2>
        </CardTitle>
        <CardDescription>{step.text}.</CardDescription>
      </CardHeader>
      <CardContent>
        <Link href={step.href} className={buttonVariants()}>
          Continue
        </Link>
      </CardContent>
    </Card>
  );
}

export function DashboardView() {
  const { user } = useAuth();
  const router = useRouter();
  const dashboard = useQuery(dashboardQuery);
  const data = dashboard.data;
  const backlog = data?.backlog ?? false;
  const loaded = data !== undefined;

  useEffect(() => {
    if (data && !data.setup.onboarding_completed) router.replace("/onboarding");
  }, [data, router]);

  useEffect(() => {
    if (loaded) prefetchLikelyNext();
  }, [loaded]);

  if (dashboard.error && !data) return <ErrorBlock message={dashboard.error} onRetry={dashboard.reload} />;
  if (!data || !data.setup.onboarding_completed) return <DashboardSkeleton />;

  const todayMinutes = data.today_tasks.reduce((s, t) => s + t.duration_minutes, 0);
  const todayDone = data.today_tasks.filter((t) => t.status === "completed").length;

  return (
    <div className="flex flex-col gap-6">
      <h1 className="text-2xl font-semibold tracking-tight">Hi, {user?.display_name}</h1>

      <NextStep setup={data.setup} />

      {backlog && (
        <Card className="border-warn/40" role="status">
          <CardHeader>
            <CardTitle>
              <h2>You&apos;ve missed quite a bit of planned work</h2>
            </CardTitle>
            <CardDescription>
              Rather than piling it all onto tomorrow, there&apos;s a backlog-recovery plan ready for you to review.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <Link href="/rescue" className={buttonVariants()}>
              Review the plan
            </Link>
          </CardContent>
        </Card>
      )}

      {data.setup.plan && <ReadinessPanel />}

      {data.plan.adapted_at && (
        <PlanChanges
          trigger={data.plan.trigger}
          summary={data.plan.changes}
          details={(data.plan.change_details ?? []) as Parameters<typeof PlanChanges>[0]["details"]}
        />
      )}

      {((data.calibration_flags?.length ?? 0) > 0 || (data.open_mistakes ?? 0) > 0) && (
        <Card>
          <CardHeader>
            <CardTitle>
              <h2>Worth a look</h2>
            </CardTitle>
          </CardHeader>
          <CardContent className="flex flex-col gap-2 text-sm">
            {data.calibration_flags?.map((f) => (
              <p key={f.topic_id}>
                <span className="font-medium">{f.topic_name}:</span> {f.message}
              </p>
            ))}
            {(data.open_mistakes ?? 0) > 0 && (
              <p>
                You have {data.open_mistakes} unresolved mistake{data.open_mistakes === 1 ? "" : "s"}.{" "}
                <Link href="/mistakes" className="underline underline-offset-4">
                  Open the notebook
                </Link>
              </p>
            )}
          </CardContent>
        </Card>
      )}

      {data.plan.has_plan && data.plan.feasible === false && (
        <Card className="border-warn/40">
          <CardHeader>
            <CardTitle>
              <h2>Preparation risk</h2>
            </CardTitle>
            <CardDescription>{data.plan.message}</CardDescription>
          </CardHeader>
          <CardContent>
            <Link href="/planner" className={buttonVariants({ variant: "outline" })}>
              See the plan
            </Link>
          </CardContent>
        </Card>
      )}

      <div className="grid gap-6 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle>
              <h2>Today</h2>
            </CardTitle>
            <CardDescription>
              {data.today_tasks.length
                ? `${todayDone} of ${data.today_tasks.length} done · ${minutesLabel(todayMinutes)} planned`
                : data.plan.has_plan
                  ? "Nothing scheduled today."
                  : "No plan yet."}
            </CardDescription>
          </CardHeader>
          <CardContent className="flex flex-col gap-2">
            {data.today_tasks.map((t) => (
              <TaskCard key={t.id} task={t} onChanged={() => void dashboard.reload()} />
            ))}
            {data.plan.has_plan && (
              <Link href="/planner" className="text-sm underline underline-offset-4">
                Full plan
              </Link>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>
              <h2>Upcoming exams</h2>
            </CardTitle>
          </CardHeader>
          <CardContent>
            {data.exams.length ? (
              <ul className="flex flex-col gap-3">
                {data.exams.map((e) => (
                  <li key={e.id} className="flex items-center justify-between gap-2">
                    <div>
                      <p className="font-medium">{e.subject_name}</p>
                      <p className="text-sm text-muted-foreground">{dateLabel(e.exam_date)}</p>
                    </div>
                    <Badge variant={e.days_left <= 7 ? "default" : "secondary"}>{daysLeftLabel(e.days_left)}</Badge>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="text-sm text-muted-foreground">
                No upcoming exams. <Link href="/exams" className="underline underline-offset-4">Add dates</Link>
              </p>
            )}
          </CardContent>
        </Card>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>
              <h2>Subject progress</h2>
            </CardTitle>
            <CardDescription>Syllabus completion and assessed mastery are tracked separately.</CardDescription>
          </CardHeader>
          <CardContent className="flex flex-col gap-4">
            {data.subjects.map((s) => (
              <div key={s.id} className="flex flex-col gap-1">
                <Progress
                  value={s.topics_total ? (s.topics_completed / s.topics_total) * 100 : 0}
                  aria-label={`${s.name}: ${s.topics_completed} of ${s.topics_total} topics completed`}
                >
                  <div className="flex w-full justify-between text-sm">
                    <span className="font-medium">{s.name}</span>
                    <span className="text-muted-foreground">
                      {s.topics_completed}/{s.topics_total} topics done
                    </span>
                  </div>
                </Progress>
                <p className="text-xs text-muted-foreground">
                  {s.topics_assessed
                    ? `Average assessed mastery ${percent(s.average_mastery)} across ${s.topics_assessed} topic${s.topics_assessed > 1 ? "s" : ""}`
                    : "Not assessed yet"}
                </p>
              </div>
            ))}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>
              <h2>Needs attention</h2>
            </CardTitle>
            <CardDescription>Weak or unassessed topics, highest priority first.</CardDescription>
          </CardHeader>
          <CardContent>
            {data.attention.length ? (
              <ul className="flex flex-col gap-3">
                {data.attention.map((a) => (
                  <li key={a.topic_id}>
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-medium">{a.topic_name}</span>
                      <span className="text-sm text-muted-foreground">{a.subject_name}</span>
                      <MasteryBadge band={a.mastery_band} value={a.mastery} />
                    </div>
                    <p className="text-sm text-muted-foreground">{a.reason}</p>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="text-sm text-muted-foreground">Nothing flagged right now.</p>
            )}
          </CardContent>
        </Card>
      </div>

      {data.setup.subjects && <NextAnswerCard />}

      {data.recent_assessments.length > 0 && (
        <Card>
          <CardHeader>
            <CardTitle>
              <h2>Recent results</h2>
            </CardTitle>
          </CardHeader>
          <CardContent>
            <ul className="divide-y">
              {data.recent_assessments.map((a) => (
                <li key={a.id} className="flex items-center justify-between py-2">
                  <Link href={`/assessments/${a.id}`} className="underline-offset-4 hover:underline">
                    {a.title}
                  </Link>
                  <span className="text-sm">
                    {a.correct_count}/{a.total_count} ({percent((a.correct_count ?? 0) / a.total_count)})
                  </span>
                </li>
              ))}
            </ul>
          </CardContent>
        </Card>
      )}
    </div>
  );
}
