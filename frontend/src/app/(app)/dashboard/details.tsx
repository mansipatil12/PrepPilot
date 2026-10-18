"use client";

import Link from "next/link";

import { EmptyState, ErrorBlock, LoadingBlock } from "@/components/common";
import { BUCKET_LABELS, PriorityFactors } from "@/components/priority-why";
import { ReadinessPanel } from "@/components/readiness-panel";
import { Badge } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { api, errorMessage, type Schemas } from "@/lib/api/client";
import { useResource } from "@/lib/use-resource";
import { useState } from "react";
import type { FormEvent } from "react";
import { toast } from "sonner";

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


/** The detailed, text-heavy analysis, kept out of the way until the student opens it. */
export function DetailedAnalysis() {
  const data = useResource(async () => {
    const [swot, priorities] = await Promise.all([api.GET("/analytics/swot"), api.GET("/priorities")]);
    const error = swot.error ?? priorities.error;
    if (error) return { error };
    return { data: { swot: swot.data!, priorities: priorities.data! } };
  });

  if (data.loading && !data.data) return <LoadingBlock />;
  if (data.error) return <ErrorBlock message={data.error} onRetry={data.reload} />;
  const { swot, priorities } = data.data!;
  const buckets = Object.keys(BUCKET_LABELS).map((b) => ({ bucket: b, items: priorities.filter((p) => p.bucket === b) }));

  return (
    <div className="flex flex-col gap-8">
      <p className="text-sm text-muted-foreground">{swot.note}</p>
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

export function Sharing() {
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

