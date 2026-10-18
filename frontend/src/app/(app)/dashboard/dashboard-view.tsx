"use client";

import { CalendarCheckIcon, CircleCheckBigIcon, FlameIcon, GaugeIcon } from "lucide-react";
import dynamic from "next/dynamic";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import type { FormEvent, ReactNode } from "react";
import { toast } from "sonner";

import { ChartPlaceholder } from "@/components/chart-placeholder";
import { ErrorBlock, MasteryBadge } from "@/components/common";
import { BarList, KpiCard, Ring } from "@/components/dashboard-widgets";
import { NextAnswerCard } from "@/components/next-answer-card";
import { TaskCard } from "@/components/task-card";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Progress } from "@/components/ui/progress";
import { Skeleton } from "@/components/ui/skeleton";
import { api, errorMessage, type Schemas } from "@/lib/api/client";
import { useAuth } from "@/lib/auth";
import { ACTIVITY_LABELS, dateLabel, daysLeftLabel, minutesLabel, percent } from "@/lib/format";
import { prefetchRoute, queries, syncPlan, useQuery, type Query } from "@/lib/queries";

import { DashboardSkeleton } from "./dashboard-skeleton";
import { DetailedAnalysis, Sharing } from "./details";

// The charts (recharts) load after the rest of the page, so its first JavaScript stays small.
const StudyTimeChart = dynamic(() => import("@/components/charts").then((m) => m.StudyTimeChart), {
  loading: () => <ChartPlaceholder />,
});
const ScoreTrendChart = dynamic(() => import("@/components/charts").then((m) => m.ScoreTrendChart), {
  loading: () => <ChartPlaceholder />,
});
const MasteryTrendChart = dynamic(() => import("@/components/charts").then((m) => m.MasteryTrendChart), {
  loading: () => <ChartPlaceholder />,
});

const TODAY_SHOWN = 4; // the rest sit behind "Show more" so the page isn't one long task list

type Dashboard = Schemas["DashboardOut"];
type Weekly = Schemas["WeeklyReviewOut"];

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

function Section({ title, description, children }: { title: string; description?: string; children: ReactNode }) {
  return (
    <section aria-label={title} className="flex flex-col gap-3">
      <div>
        <h2 className="font-heading text-xl font-semibold">{title}</h2>
        {description && <p className="text-sm text-muted-foreground">{description}</p>}
      </div>
      {children}
    </section>
  );
}

function ChartCard({ ready, empty, children }: { ready: boolean; empty?: string; children: ReactNode }) {
  return (
    <Card>
      <CardContent>
        {!ready ? <ChartPlaceholder /> : empty ? <p className="py-10 text-center text-sm text-muted-foreground">{empty}</p> : children}
      </CardContent>
    </Card>
  );
}

function NextStep({ setup }: { setup: Dashboard["setup"] }) {
  const step = !setup.subjects
    ? { text: "Add your syllabus", href: "/syllabus" }
    : !setup.exams
      ? { text: "Add your exam dates", href: "/planner#exams" }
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

function WeeklyGoal({ week, onSaved }: { week: Weekly; onSaved: () => void }) {
  const [saving, setSaving] = useState(false);
  const goal = week.goal;

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const hours = Number(new FormData(event.currentTarget).get("hours"));
    setSaving(true);
    const { error } = await api.PUT("/weekly-goals/{week_start}", {
      params: { path: { week_start: week.week_start } },
      body: { target_minutes: Math.round(hours * 60), note: goal?.note ?? null, focus_topic_ids: goal?.focus_topic_ids ?? [] },
    });
    setSaving(false);
    if (error) toast.error(errorMessage(error));
    else {
      toast.success("Goal saved");
      onSaved();
    }
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>
          <h3>Weekly goal</h3>
        </CardTitle>
        <CardDescription>
          {dateLabel(week.week_start)} – {dateLabel(week.week_end)}
        </CardDescription>
      </CardHeader>
      <CardContent className="flex flex-col gap-4">
        {goal ? (
          <Progress value={Math.min(100, (goal.progress ?? 0) * 100)} aria-label={`Goal progress ${percent(goal.progress)}`}>
            <div className="flex w-full justify-between text-sm">
              <span>
                {minutesLabel(week.completed_minutes)} of {minutesLabel(goal.target_minutes)}
              </span>
              <span className="tabular-nums text-muted-foreground">{percent(goal.progress)}</span>
            </div>
          </Progress>
        ) : (
          <p className="text-sm text-muted-foreground">No goal set for this week.</p>
        )}
        <form onSubmit={save} className="flex flex-wrap items-end gap-2 text-sm">
          <label className="flex flex-col gap-1">
            Hours this week
            <Input name="hours" type="number" min={0} max={168} step={0.5} defaultValue={goal ? goal.target_minutes / 60 : 10} className="w-28" />
          </label>
          <Button type="submit" size="sm" disabled={saving}>
            {goal ? "Update" : "Set goal"}
          </Button>
        </form>
      </CardContent>
    </Card>
  );
}

export function DashboardView() {
  const { user } = useAuth();
  const router = useRouter();
  const dashboard = useQuery(dashboardQuery);
  const readiness = useQuery(queries.readiness, { live: true });
  const weekly = useQuery(queries.weekly);
  const behavior = useQuery(queries.behavior);
  const streak = useQuery(queries.streak);
  const data = dashboard.data;
  const loaded = data !== undefined;

  useEffect(() => {
    if (data && !data.setup.onboarding_completed) router.replace("/onboarding");
  }, [data, router]);

  useEffect(() => {
    if (loaded) prefetchLikelyNext();
  }, [loaded]);

  if (dashboard.error && !data) return <ErrorBlock message={dashboard.error} onRetry={dashboard.reload} />;
  if (!data || !data.setup.onboarding_completed) return <DashboardSkeleton />;

  const week = weekly.data;
  const beh = behavior.data;
  const ready = readiness.data;
  const todayMinutes = data.today_tasks.reduce((s, t) => s + t.duration_minutes, 0);
  const todayDone = data.today_tasks.filter((t) => t.status === "completed").length;
  const readinessScores = (ready?.subjects ?? []).map((s) => s.readiness);
  const avgReadiness = readinessScores.length ? readinessScores.reduce((a, b) => a + b, 0) / readinessScores.length : null;
  const readinessBySubject = new Map((ready?.subjects ?? []).map((s) => [s.subject_id, s]));
  const activity = Object.entries(beh?.minutes_by_activity ?? {}).sort((a, b) => b[1] - a[1]);
  const trend = (week?.trend ?? []).filter((t) => t.completion_rate != null);
  const openMistakes = data.open_mistakes ?? 0;

  return (
    <div className="flex flex-col gap-8">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Hi, {user?.display_name}</h1>
        <p className="text-sm text-muted-foreground">{dateLabel(data.today, { weekday: "long", year: "numeric" })}</p>
      </div>

      <NextStep setup={data.setup} />

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <KpiCard
          label="Study streak"
          Icon={FlameIcon}
          iconClassName={streak.data?.studied_today ? "fill-orange-500 text-orange-500" : undefined}
          value={streak.data ? `${streak.data.current_streak} ${streak.data.current_streak === 1 ? "day" : "days"}` : "—"}
          hint={streak.data ? `Longest ${streak.data.longest_streak}. ${streak.data.studied_today ? "Studied today." : "Study today to keep it."}` : undefined}
        />
        <KpiCard
          label="Study time this week"
          Icon={CalendarCheckIcon}
          value={week ? minutesLabel(week.completed_minutes) : "—"}
          hint={week ? `of ${minutesLabel(week.planned_minutes)} planned · ${week.days_studied}/7 days` : undefined}
        />
        <KpiCard
          label="Tasks done this week"
          Icon={CircleCheckBigIcon}
          value={week ? `${week.completed_tasks}/${week.planned_tasks}` : "—"}
          hint="Of the tasks planned so far"
          visual={<Ring value={week?.completion_rate} label="Tasks completed this week" size={64} stroke={8} />}
        />
        <KpiCard
          label="Exam readiness"
          Icon={GaugeIcon}
          hint="Average across your subjects"
          visual={<Ring value={avgReadiness} label="Average exam readiness" size={64} stroke={8} />}
        >
          {ready && ready.risk.level !== "low" && (
            <Badge variant="outline" className="mt-2">
              {ready.risk.level === "high" ? "High risk" : "Some risk"}
            </Badge>
          )}
        </KpiCard>
      </div>

      {data.plan.has_plan && data.plan.feasible === false && (
        <Alert className="border-warn/40 bg-warn-bg text-warn">
          <AlertTitle>Not everything fits before your exams</AlertTitle>
          <AlertDescription className="flex flex-wrap items-center justify-between gap-2">
            {data.plan.message}
            <Link href="/planner" className={buttonVariants({ variant: "outline", size: "sm" })}>
              See the plan
            </Link>
          </AlertDescription>
        </Alert>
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
            {data.today_tasks.slice(0, TODAY_SHOWN).map((t) => (
              <TaskCard key={t.id} task={t} onChanged={() => void dashboard.reload()} />
            ))}
            {data.today_tasks.length > TODAY_SHOWN && (
              <details className="flex flex-col gap-2">
                <summary className="cursor-pointer text-sm text-muted-foreground hover:text-foreground">
                  Show {data.today_tasks.length - TODAY_SHOWN} more
                </summary>
                <div className="mt-2 flex flex-col gap-2">
                  {data.today_tasks.slice(TODAY_SHOWN).map((t) => (
                    <TaskCard key={t.id} task={t} onChanged={() => void dashboard.reload()} />
                  ))}
                </div>
              </details>
            )}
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
                  <li key={e.id} className="flex items-center justify-between gap-3 rounded-md border p-3">
                    <div className="min-w-0">
                      <p className="truncate font-medium">{e.subject_name}</p>
                      <p className="text-sm text-muted-foreground">{dateLabel(e.exam_date)}</p>
                    </div>
                    <div className="text-right">
                      <p className="text-2xl font-semibold tabular-nums leading-none">{Math.max(0, e.days_left)}</p>
                      <p className="text-xs text-muted-foreground">{e.days_left <= 0 ? "today" : e.days_left === 1 ? "day left" : "days left"}</p>
                    </div>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="text-sm text-muted-foreground">
                No upcoming exams. <Link href="/planner#exams" className="underline underline-offset-4">Add dates</Link>
              </p>
            )}
          </CardContent>
        </Card>
      </div>

      <Section title="Your progress" description={beh ? `Last ${beh.window_days} days.` : undefined}>
        <div className="grid gap-6 lg:grid-cols-2">
          <ChartCard ready={behavior.data !== undefined || !!behavior.error} empty={beh && beh.daily.length === 0 ? "Study time appears once you have a plan." : undefined}>
            {beh && <StudyTimeChart data={beh.daily} />}
          </ChartCard>
          <ChartCard ready={behavior.data !== undefined || !!behavior.error} empty={beh && beh.assessment_scores.length === 0 ? "No quizzes or diagnostics yet." : undefined}>
            {beh && <ScoreTrendChart data={beh.assessment_scores} />}
          </ChartCard>
          <ChartCard ready={behavior.data !== undefined || !!behavior.error} empty={beh && beh.mastery_trend.length === 0 ? "Mastery trends appear after your first diagnostic." : undefined}>
            {beh && <MasteryTrendChart data={beh.mastery_trend} />}
          </ChartCard>
          <Card>
            <CardHeader>
              <CardTitle>
                <h3>Where your time went</h3>
              </CardTitle>
              <CardDescription>Minutes completed by activity.</CardDescription>
            </CardHeader>
            <CardContent>
              {!beh ? (
                <Skeleton className="h-40 w-full" />
              ) : activity.length ? (
                <BarList
                  ariaLabel="Minutes by activity"
                  items={activity.slice(0, 6).map(([kind, minutes]) => ({
                    label: ACTIVITY_LABELS[kind] ?? kind,
                    value: minutes,
                    display: minutesLabel(minutes),
                  }))}
                />
              ) : (
                <p className="py-10 text-center text-sm text-muted-foreground">Complete a task to see this.</p>
              )}
            </CardContent>
          </Card>
        </div>
      </Section>

      <Section title="Subjects" description="Syllabus coverage and assessed mastery are tracked separately.">
        <div className="grid gap-6 lg:grid-cols-3">
          <div className="grid gap-4 sm:grid-cols-2 lg:col-span-2">
            {data.subjects.map((s) => {
              const r = readinessBySubject.get(s.id);
              return (
                <Card key={s.id}>
                  <CardContent className="flex items-center gap-4">
                    <Ring value={r?.readiness} label={`${s.name} readiness`} size={76} stroke={9} />
                    <div className="flex min-w-0 flex-1 flex-col gap-1.5">
                      <div className="flex items-center justify-between gap-2">
                        <h3 className="truncate font-medium">{s.name}</h3>
                        {r?.days_to_exam != null && <Badge variant="outline">{daysLeftLabel(r.days_to_exam)}</Badge>}
                      </div>
                      <Progress
                        value={s.topics_total ? (s.topics_completed / s.topics_total) * 100 : 0}
                        aria-label={`${s.name}: ${s.topics_completed} of ${s.topics_total} topics completed`}
                      >
                        <div className="flex w-full justify-between text-xs text-muted-foreground">
                          <span>Topics done</span>
                          <span className="tabular-nums">
                            {s.topics_completed}/{s.topics_total}
                          </span>
                        </div>
                      </Progress>
                      <p className="text-xs text-muted-foreground">
                        {s.topics_assessed ? `Mastery ${percent(s.average_mastery)} across ${s.topics_assessed} assessed` : "Not assessed yet"}
                      </p>
                    </div>
                  </CardContent>
                </Card>
              );
            })}
          </div>

          <Card>
            <CardHeader>
              <CardTitle>
                <h3>Needs attention</h3>
              </CardTitle>
              <CardDescription>Weak or unassessed, highest priority first.</CardDescription>
            </CardHeader>
            <CardContent className="flex flex-col gap-3">
              {data.attention.length ? (
                <ul className="flex flex-col gap-2.5">
                  {data.attention.slice(0, 5).map((a) => (
                    <li key={a.topic_id} className="flex items-start justify-between gap-2">
                      <div className="min-w-0">
                        <p className="truncate text-sm font-medium">{a.topic_name}</p>
                        <p className="truncate text-xs text-muted-foreground">{a.subject_name}</p>
                      </div>
                      <MasteryBadge band={a.mastery_band} value={a.mastery} />
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="text-sm text-muted-foreground">Nothing flagged right now.</p>
              )}
              {openMistakes > 0 && (
                <Link href="/mistakes" className={buttonVariants({ variant: "outline", size: "sm" })}>
                  {openMistakes} unresolved mistake{openMistakes === 1 ? "" : "s"}: open notebook
                </Link>
              )}
            </CardContent>
          </Card>
        </div>
      </Section>

      <Section title="This week">
        <div className="grid gap-6 lg:grid-cols-3">
          {week ? <WeeklyGoal week={week} onSaved={() => void weekly.reload()} /> : <Skeleton className="h-52 w-full" />}

          <Card>
            <CardHeader>
              <CardTitle>
                <h3>Consistency</h3>
              </CardTitle>
              <CardDescription>Share of planned tasks completed, by week.</CardDescription>
            </CardHeader>
            <CardContent>
              {!week ? (
                <Skeleton className="h-32 w-full" />
              ) : trend.length ? (
                <BarList
                  ariaLabel="Tasks completed by week"
                  items={trend.map((t) => ({
                    label: dateLabel(String(t.week_start), { weekday: undefined }),
                    value: Number(t.completion_rate) * 100,
                    display: percent(Number(t.completion_rate)),
                  }))}
                />
              ) : (
                <p className="py-6 text-center text-sm text-muted-foreground">Appears after your first full week.</p>
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>
                <h3>Progress and gaps</h3>
              </CardTitle>
              <CardDescription>From this week&apos;s assessments.</CardDescription>
            </CardHeader>
            <CardContent className="flex flex-col gap-3 text-sm">
              {!week ? (
                <Skeleton className="h-32 w-full" />
              ) : (
                <>
                  <div>
                    <p className="mb-1 font-medium text-[var(--viz-series-3)]">Improved</p>
                    {week.improved.length ? (
                      <ul className="flex flex-col gap-0.5">
                        {week.improved.slice(0, 3).map((t) => (
                          <li key={String(t.topic_id)}>
                            {String(t.topic_name)}{" "}
                            <span className="text-muted-foreground">
                              {t.before == null ? "first assessed" : percent(Number(t.before))} → {percent(Number(t.after))}
                            </span>
                          </li>
                        ))}
                      </ul>
                    ) : (
                      <p className="text-muted-foreground">Nothing assessed yet.</p>
                    )}
                  </div>
                  <div>
                    <p className="mb-1 font-medium">Still needs work</p>
                    {week.still_weak.length || week.declined.length ? (
                      <ul className="flex flex-col gap-0.5">
                        {week.declined.slice(0, 2).map((t) => (
                          <li key={`d-${String(t.topic_id)}`}>
                            {String(t.topic_name)} <span className="text-muted-foreground">slipped</span>
                          </li>
                        ))}
                        {week.still_weak.slice(0, 3).map((t) => (
                          <li key={String(t.topic_id)}>{String(t.topic_name)}</li>
                        ))}
                      </ul>
                    ) : (
                      <p className="text-muted-foreground">Nothing flagged.</p>
                    )}
                  </div>
                </>
              )}
            </CardContent>
          </Card>
        </div>
      </Section>

      {data.setup.subjects && <NextAnswerCard />}

      <div className="flex flex-col gap-3">
        <details className="group rounded-lg border bg-card">
          <summary className="cursor-pointer px-4 py-3 font-medium">Detailed analysis: strengths, weaknesses, topic priorities and readiness evidence</summary>
          <div id="analysis" className="border-t p-4">
            <DetailedAnalysis />
          </div>
        </details>
        <details className="group rounded-lg border bg-card">
          <summary className="cursor-pointer px-4 py-3 font-medium">Share your progress with a study partner (optional)</summary>
          <div id="week" className="border-t p-4">
            <Sharing />
          </div>
        </details>
      </div>
    </div>
  );
}
