"use client";

import { useParams } from "next/navigation";

import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { api } from "@/lib/api/client";
import { dateLabel, minutesLabel, percent } from "@/lib/format";
import { useResource } from "@/lib/use-resource";

/** Read-only page a study partner opens from a shared link (no login). */
export function SharedView() {
  const { token } = useParams<{ token: string }>();
  const data = useResource(() => api.GET("/shared/{token}", { params: { path: { token } } }), { public: true });
  if (data.loading && !data.data) return <p className="text-muted-foreground">Loading…</p>;
  if (data.error || !data.data) {
    return <p>This link isn&apos;t active. Ask your study partner for a new one.</p>;
  }
  const v = data.data;
  return (
    <Card>
      <CardHeader>
        <CardTitle>
          <h1 className="text-xl">{v.student}&apos;s study week</h1>
        </CardTitle>
        <CardDescription>Week of {dateLabel(String(v.week_start))}. {v.note}</CardDescription>
      </CardHeader>
      <CardContent className="flex flex-col gap-4 text-sm">
        <dl className="grid grid-cols-2 gap-3">
          <div>
            <dt className="text-muted-foreground">Studied</dt>
            <dd className="text-xl font-semibold">{minutesLabel(v.completed_minutes)}</dd>
          </div>
          <div>
            <dt className="text-muted-foreground">Planned tasks done</dt>
            <dd className="text-xl font-semibold">{v.completion_rate == null ? "—" : percent(v.completion_rate)}</dd>
          </div>
          <div>
            <dt className="text-muted-foreground">Days studied</dt>
            <dd className="text-xl font-semibold">{v.days_studied} / 7</dd>
          </div>
          <div>
            <dt className="text-muted-foreground">Weekly goal</dt>
            <dd className="text-xl font-semibold">{v.goal_progress == null ? "—" : percent(v.goal_progress)}</dd>
          </div>
        </dl>
        {v.scores_shared && v.assessments && v.assessments.length > 0 && (
          <div>
            <h2 className="font-medium">Quizzes this week</h2>
            <ul>
              {v.assessments.map((a, i) => (
                <li key={i}>
                  {String(a.title)}: {percent(Number(a.score))}
                </li>
              ))}
            </ul>
          </div>
        )}
        <p className="text-xs text-muted-foreground">Cheer them on — this is about consistency, not competition.</p>
      </CardContent>
    </Card>
  );
}
