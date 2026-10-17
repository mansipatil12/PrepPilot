"use client";

import { useState } from "react";
import type { FormEvent } from "react";
import { toast } from "sonner";

import { ErrorBlock, LoadingBlock, PageHeader } from "@/components/common";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { api, errorMessage, type Schemas } from "@/lib/api/client";
import { dateLabel, minutesLabel, percent } from "@/lib/format";
import { useResource } from "@/lib/use-resource";

type Review = Schemas["WeeklyReviewOut"];

function shiftWeek(iso: string, weeks: number) {
  const [y, m, d] = iso.split("-").map(Number);
  const date = new Date(y, m - 1, d + 7 * weeks);
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`;
}

function Bars({ data }: { data: { label: string; value: number; display: string }[] }) {
  const max = Math.max(1, ...data.map((d) => d.value));
  return (
    <ul className="flex h-32 items-end gap-2" aria-label="Minutes studied per day">
      {data.map((d) => (
        <li key={d.label} className="flex flex-1 flex-col items-center gap-1" title={`${d.label}: ${d.display}`}>
          <span className="text-xs tabular-nums text-muted-foreground">{d.value ? d.display : ""}</span>
          <span
            className="w-full max-w-8 rounded-t-[4px] bg-[var(--viz-series-1)]"
            style={{ height: `${Math.max(2, (d.value / max) * 80)}px`, opacity: d.value ? 1 : 0.25 }}
          />
          <span className="text-xs text-muted-foreground">{d.label}</span>
        </li>
      ))}
    </ul>
  );
}

function Sharing() {
  const shares = useResource(() => api.GET("/sharing"));
  const [link, setLink] = useState<string | null>(null);

  async function create(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const { data, error } = await api.POST("/sharing", {
      body: { partner_label: String(form.get("label")), include_scores: form.get("scores") === "on" },
    });
    if (error || !data) {
      toast.error(errorMessage(error));
      return;
    }
    setLink(`${window.location.origin}/shared/${data.token}`);
    (event.target as HTMLFormElement).reset();
    void shares.reload();
  }

  async function revoke(id: string) {
    await api.DELETE("/sharing/{share_id}", { params: { path: { share_id: id } } });
    toast.success("Link turned off");
    void shares.reload();
  }

  const active = (shares.data ?? []).filter((s) => !s.revoked_at);
  return (
    <Card>
      <CardHeader>
        <CardTitle>
          <h2>Share progress with a study partner (optional)</h2>
        </CardTitle>
        <CardDescription>
          Private unless you create a link. Partners see your study time and consistency; scores only if you allow it. There are no
          leaderboards or comparisons.
        </CardDescription>
      </CardHeader>
      <CardContent className="flex flex-col gap-3 text-sm">
        <form onSubmit={create} className="flex flex-wrap items-end gap-3">
          <label className="flex flex-col gap-1">
            Who is it for?
            <Input name="label" required maxLength={100} placeholder="e.g. Riya" className="w-48" />
          </label>
          <label className="flex items-center gap-2">
            <input type="checkbox" name="scores" /> Include quiz scores
          </label>
          <Button type="submit" size="sm">
            Create link
          </Button>
        </form>
        {link && (
          <div role="status" className="rounded-md border bg-muted/40 p-2">
            <p className="font-medium">Copy this link now — it won&apos;t be shown again:</p>
            <code className="break-all">{link}</code>
          </div>
        )}
        {active.length > 0 && (
          <ul className="divide-y rounded-md border">
            {active.map((s) => (
              <li key={s.id} className="flex flex-wrap items-center justify-between gap-2 p-2">
                <span>
                  {s.partner_label} {s.include_scores && <Badge variant="outline">with scores</Badge>}
                  <span className="ml-2 text-xs text-muted-foreground">
                    {s.last_viewed_at ? `last viewed ${new Date(s.last_viewed_at).toLocaleDateString()}` : "not viewed yet"}
                  </span>
                </span>
                <Button size="xs" variant="ghost" onClick={() => revoke(s.id)}>
                  Turn off
                </Button>
              </li>
            ))}
          </ul>
        )}
      </CardContent>
    </Card>
  );
}

export default function WeeklyPage() {
  const [week, setWeek] = useState<string | null>(null);
  const data = useResource(() => api.GET("/weekly-review", { params: { query: week ? { week_start: week } : {} } }));
  const r = data.data as Review | undefined;
  const [savingGoal, setSavingGoal] = useState(false);

  function goTo(start: string) {
    setWeek(start);
    setTimeout(() => void data.reload(), 0);
  }

  async function saveGoal(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!r) return;
    const form = new FormData(event.currentTarget);
    setSavingGoal(true);
    const { data: updated, error } = await api.PUT("/weekly-goals/{week_start}", {
      params: { path: { week_start: r.week_start } },
      body: { target_minutes: Math.round(Number(form.get("hours")) * 60), note: String(form.get("note") ?? "") || null, focus_topic_ids: r.goal?.focus_topic_ids ?? [] },
    });
    setSavingGoal(false);
    if (error || !updated) toast.error(errorMessage(error));
    else {
      data.setData(updated);
      toast.success("Goal saved");
    }
  }

  if (data.loading && !r) return <LoadingBlock />;
  if (data.error) return <ErrorBlock message={data.error} onRetry={data.reload} />;
  if (!r) return null;

  return (
    <div className="flex flex-col gap-6">
      <PageHeader
        title="Weekly review"
        description={`${dateLabel(r.week_start)} – ${dateLabel(r.week_end)}${r.finished ? "" : " (this week so far)"}`}
        actions={
          <>
            <Button variant="outline" size="sm" onClick={() => goTo(shiftWeek(r.week_start, -1))}>
              Previous week
            </Button>
            <Button variant="outline" size="sm" onClick={() => goTo(shiftWeek(r.week_start, 1))} disabled={!r.finished}>
              Next week
            </Button>
          </>
        }
      />

      <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
        {[
          ["Study time", minutesLabel(r.completed_minutes), `of ${minutesLabel(r.planned_minutes)} planned`],
          ["Tasks done", r.completion_rate == null ? "—" : percent(r.completion_rate), `${r.completed_tasks} of ${r.planned_tasks}`],
          ["Days studied", `${r.days_studied} / 7`, ""],
          ["Goal", r.goal?.progress != null ? percent(r.goal.progress) : "—", r.goal ? `target ${minutesLabel(r.goal.target_minutes)}` : "no goal set"],
        ].map(([label, value, hint]) => (
          <div key={label} className="rounded-lg border p-3">
            <p className="text-sm text-muted-foreground">{label}</p>
            <p className="text-2xl font-semibold tabular-nums">{value}</p>
            {hint && <p className="text-xs text-muted-foreground">{hint}</p>}
          </div>
        ))}
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>
              <h2>Study time by day</h2>
            </CardTitle>
          </CardHeader>
          <CardContent>
            <Bars
              data={r.minutes_by_day.map((d) => ({
                label: dateLabel(String(d.date), { day: undefined, month: undefined }),
                value: Number(d.minutes),
                display: minutesLabel(Number(d.minutes)),
              }))}
            />
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle>
              <h2>Consistency over recent weeks</h2>
            </CardTitle>
            <CardDescription>Share of planned tasks completed each week.</CardDescription>
          </CardHeader>
          <CardContent>
            <ul className="flex flex-col gap-1.5 text-sm">
              {r.trend.map((t) => (
                <li key={String(t.week_start)} className="grid grid-cols-[6rem_1fr_3rem] items-center gap-2">
                  <span className="text-muted-foreground">{dateLabel(String(t.week_start), { weekday: undefined })}</span>
                  <span className="h-2 rounded-full bg-muted" aria-hidden>
                    <span className="block h-2 rounded-full bg-[var(--viz-series-1)]" style={{ width: `${Math.round(Number(t.completion_rate ?? 0) * 100)}%` }} />
                  </span>
                  <span className="text-right tabular-nums">{t.completion_rate == null ? "—" : percent(Number(t.completion_rate))}</span>
                </li>
              ))}
            </ul>
          </CardContent>
        </Card>
      </div>

      <div className="grid gap-4 lg:grid-cols-3">
        <Card>
          <CardHeader>
            <CardTitle>
              <h2>What improved</h2>
            </CardTitle>
          </CardHeader>
          <CardContent className="text-sm">
            {r.improved.length ? (
              <ul className="list-disc pl-5">
                {r.improved.map((t) => (
                  <li key={String(t.topic_id)}>
                    {String(t.topic_name)}: {t.before == null ? "first assessed" : percent(Number(t.before))} → {percent(Number(t.after))}
                  </li>
                ))}
              </ul>
            ) : (
              <p className="text-muted-foreground">No assessed improvements this week.</p>
            )}
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle>
              <h2>Still needs work</h2>
            </CardTitle>
          </CardHeader>
          <CardContent className="text-sm">
            {r.still_weak.length || r.declined.length ? (
              <ul className="list-disc pl-5">
                {r.declined.map((t) => (
                  <li key={`d-${String(t.topic_id)}`}>{String(t.topic_name)} (slipped)</li>
                ))}
                {r.still_weak.map((t) => (
                  <li key={String(t.topic_id)}>{String(t.topic_name)}</li>
                ))}
              </ul>
            ) : (
              <p className="text-muted-foreground">Nothing flagged.</p>
            )}
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle>
              <h2>Next week</h2>
            </CardTitle>
          </CardHeader>
          <CardContent>
            <ul className="list-disc pl-5 text-sm">
              {r.next_week.map((n) => (
                <li key={n}>{n}</li>
              ))}
            </ul>
          </CardContent>
        </Card>
      </div>

      {r.missed.length > 0 && (
        <Card>
          <CardHeader>
            <CardTitle>
              <h2>Missed sessions</h2>
            </CardTitle>
            <CardDescription>No judgement — just useful for planning a realistic week.</CardDescription>
          </CardHeader>
          <CardContent>
            <ul className="text-sm">
              {r.missed.map((m, i) => (
                <li key={i}>
                  {dateLabel(String(m.date))}: {String(m.activity)} ({minutesLabel(Number(m.minutes))}) — {String(m.kind)}
                  {m.reason ? `: “${String(m.reason)}”` : ""}
                </li>
              ))}
            </ul>
          </CardContent>
        </Card>
      )}

      {!r.finished && (
        <Card>
          <CardHeader>
            <CardTitle>
              <h2>This week&apos;s goal</h2>
            </CardTitle>
          </CardHeader>
          <CardContent>
            <form onSubmit={saveGoal} className="flex flex-wrap items-end gap-3 text-sm">
              <label className="flex flex-col gap-1">
                Hours of study
                <Input name="hours" type="number" min={0} max={168} step={0.5} defaultValue={r.goal ? r.goal.target_minutes / 60 : 10} className="w-28" />
              </label>
              <label className="flex flex-col gap-1">
                Note (optional)
                <Input name="note" maxLength={1000} defaultValue={r.goal?.note ?? ""} className="w-72" />
              </label>
              <Button type="submit" size="sm" disabled={savingGoal}>
                Save goal
              </Button>
            </form>
          </CardContent>
        </Card>
      )}

      <Sharing />
    </div>
  );
}
