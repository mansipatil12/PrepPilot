"use client";

import dynamic from "next/dynamic";
import Link from "next/link";

import { ChartPlaceholder } from "@/components/chart-placeholder";
import { EmptyState, ErrorBlock, PageHeader, PageSkeleton } from "@/components/common";
import { BUCKET_LABELS, PriorityFactors } from "@/components/priority-why";
import { ReadinessPanel } from "@/components/readiness-panel";
import { buttonVariants } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { api, type Schemas } from "@/lib/api/client";
import { ACTIVITY_LABELS, minutesLabel, percent } from "@/lib/format";
import { useResource } from "@/lib/use-resource";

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

type Observation = Schemas["Observation"];

const SWOT: { key: "strengths" | "weaknesses" | "opportunities" | "threats"; title: string; empty: string }[] = [
  { key: "strengths", title: "Strengths", empty: "Nothing confirmed yet — strengths need consistent results." },
  { key: "weaknesses", title: "Weaknesses", empty: "No clear weak spots in your results so far." },
  { key: "opportunities", title: "Opportunities", empty: "No specific opportunities right now." },
  { key: "threats", title: "Threats", empty: "No preparation risks detected." },
];

function ObservationList({ items, empty }: { items: Observation[]; empty: string }) {
  if (!items.length) return <p className="text-sm text-muted-foreground">{empty}</p>;
  return (
    <ul className="flex flex-col gap-3">
      {items.map((o, i) => (
        <li key={`${o.title}-${i}`}>
          <p className="font-medium">{o.title}</p>
          <p className="text-sm">{o.detail}</p>
          <ul className="mt-0.5 text-xs text-muted-foreground">
            {o.evidence.map((e) => (
              <li key={e}>Evidence: {e}</li>
            ))}
          </ul>
        </li>
      ))}
    </ul>
  );
}

function Stat({ label, value, hint }: { label: string; value: string; hint?: string }) {
  return (
    <div className="rounded-lg border p-3">
      <p className="text-sm text-muted-foreground">{label}</p>
      <p className="text-2xl font-semibold tabular-nums">{value}</p>
      {hint && <p className="text-xs text-muted-foreground">{hint}</p>}
    </div>
  );
}

export function AnalyticsView() {
  const data = useResource(async () => {
    const [swot, behavior, priorities] = await Promise.all([
      api.GET("/analytics/swot"),
      api.GET("/analytics/behavior"),
      api.GET("/priorities"),
    ]);
    const error = swot.error ?? behavior.error ?? priorities.error;
    if (error) return { error };
    return { data: { swot: swot.data!, behavior: behavior.data!, priorities: priorities.data! } };
  });

  if (data.loading && !data.data) return <PageSkeleton title="Analytics" rows={4} />;
  if (data.error) return <ErrorBlock message={data.error} onRetry={data.reload} />;
  const { swot, behavior, priorities } = data.data!;
  const activity = Object.entries(behavior.minutes_by_activity).sort((a, b) => b[1] - a[1]);
  const buckets = Object.keys(BUCKET_LABELS).map((b) => ({ bucket: b, items: priorities.filter((p) => p.bucket === b) }));

  return (
    <div className="flex flex-col gap-8">
      <PageHeader title="Analytics" description={swot.note} />

      <ReadinessPanel showRiskCard={false} />

      <section aria-labelledby="swot-heading" className="flex flex-col gap-4">
        <h2 id="swot-heading" className="text-lg font-semibold">
          Your preparation profile
        </h2>
        <div className="grid gap-4 md:grid-cols-2">
          {SWOT.map((s) => (
            <Card key={s.key}>
              <CardHeader>
                <CardTitle>
                  <h3>{s.title}</h3>
                </CardTitle>
              </CardHeader>
              <CardContent>
                <ObservationList items={swot[s.key]} empty={s.empty} />
              </CardContent>
            </Card>
          ))}
        </div>
        {swot.suggestions.length > 0 && (
          <Card>
            <CardHeader>
              <CardTitle>
                <h3>Suggestions</h3>
              </CardTitle>
            </CardHeader>
            <CardContent>
              <ObservationList items={swot.suggestions} empty="" />
            </CardContent>
          </Card>
        )}
      </section>

      <section aria-labelledby="behaviour-heading" className="flex flex-col gap-4">
        <h2 id="behaviour-heading" className="text-lg font-semibold">
          Study habits · last {behavior.window_days} days
        </h2>
        <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
          <Stat
            label="Tasks completed"
            value={behavior.completion_rate == null ? "—" : percent(behavior.completion_rate)}
            hint={`${behavior.tasks_completed} of ${behavior.tasks_planned} planned`}
          />
          <Stat label="Study time" value={minutesLabel(behavior.minutes_completed)} hint={`of ${minutesLabel(behavior.minutes_planned)} planned`} />
          <Stat label="Skipped / missed" value={`${behavior.tasks_skipped} / ${behavior.tasks_missed}`} />
          <Stat label="Moved to another day" value={String(behavior.tasks_rescheduled)} />
        </div>
        <Card>
          <CardContent className="pt-4">
            <StudyTimeChart data={behavior.daily} />
          </CardContent>
        </Card>
        {activity.length > 0 && (
          <Card>
            <CardHeader>
              <CardTitle>
                <h3>Where your time went</h3>
              </CardTitle>
            </CardHeader>
            <CardContent>
              <ul className="grid gap-x-6 gap-y-1 text-sm sm:grid-cols-2">
                {activity.map(([kind, minutes]) => (
                  <li key={kind} className="flex justify-between">
                    <span>{ACTIVITY_LABELS[kind] ?? kind}</span>
                    <span className="tabular-nums">{minutesLabel(minutes)}</span>
                  </li>
                ))}
              </ul>
            </CardContent>
          </Card>
        )}
      </section>

      <section aria-labelledby="progress-heading" className="grid gap-4 lg:grid-cols-2">
        <h2 id="progress-heading" className="sr-only">
          Progress over time
        </h2>
        <Card>
          <CardContent className="pt-4">
            {behavior.assessment_scores.length ? (
              <ScoreTrendChart data={behavior.assessment_scores} />
            ) : (
              <p className="text-sm text-muted-foreground">No assessments yet.</p>
            )}
          </CardContent>
        </Card>
        <Card>
          <CardContent className="pt-4">
            {behavior.mastery_trend.length ? (
              <MasteryTrendChart data={behavior.mastery_trend} />
            ) : (
              <p className="text-sm text-muted-foreground">Mastery trends appear after your first diagnostic.</p>
            )}
          </CardContent>
        </Card>
      </section>

      <section aria-labelledby="priorities-heading" className="flex flex-col gap-4">
        <div>
          <h2 id="priorities-heading" className="text-lg font-semibold">
            Topic priorities
          </h2>
          <p className="text-sm text-muted-foreground">
            From your current plan. Change how factors are weighted in <Link href="/settings" className="underline underline-offset-4">Settings</Link>.
          </p>
        </div>
        {priorities.length === 0 && (
          <EmptyState
            title="No plan yet"
            action={
              <Link href="/planner" className={buttonVariants({ size: "sm" })}>
                Open the study plan
              </Link>
            }
          >
            Topic priorities come from your study plan. Generate one to see how each topic is ranked.
          </EmptyState>
        )}
        <div className="grid gap-4 md:grid-cols-2">
          {buckets
            .filter((b) => b.items.length)
            .map((b) => (
              <Card key={b.bucket}>
                <CardHeader>
                  <CardTitle>
                    <h3>{BUCKET_LABELS[b.bucket]}</h3>
                  </CardTitle>
                  <CardDescription>{b.items.length} topics</CardDescription>
                </CardHeader>
                <CardContent className="flex flex-col gap-2">
                  {b.items.map((p) => (
                    <details key={p.topic_id} className="rounded-md border p-2">
                      <summary className="cursor-pointer">
                        <span className="font-medium">{p.topic_name}</span>{" "}
                        <span className="text-sm text-muted-foreground">· {p.subject_name}</span>
                      </summary>
                      <p className="my-2 text-sm">{p.explanation}</p>
                      <PriorityFactors priority={p} />
                    </details>
                  ))}
                </CardContent>
              </Card>
            ))}
        </div>
      </section>
    </div>
  );
}
