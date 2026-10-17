"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { toast } from "sonner";

import { ErrorBlock, PageHeader, PageSkeleton } from "@/components/common";
import { Badge } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { api, errorMessage, type Schemas } from "@/lib/api/client";
import { dateLabel, minutesLabel } from "@/lib/format";
import { useResource } from "@/lib/use-resource";
import { cn } from "@/lib/utils";

type Decision = Schemas["RecoveryDecisionOut"];
type Rescue = Schemas["RescueOut"];

function Proposal({ decision, onDone }: { decision: Decision; onDone: () => void }) {
  const router = useRouter();
  const [pending, setPending] = useState(false);
  const p = decision.preview;

  async function decide(accept: boolean) {
    setPending(true);
    const path = { params: { path: { decision_id: decision.id } } };
    const { error } = accept
      ? await api.POST("/study-plans/recovery/{decision_id}/accept", path)
      : await api.POST("/study-plans/recovery/{decision_id}/reject", path);
    setPending(false);
    if (error) {
      toast.error(errorMessage(error));
      return;
    }
    toast.success(accept ? "Recovery plan applied" : "Kept your current plan");
    if (accept) router.push("/planner");
    else onDone();
  }

  return (
    <Card className="border-primary/50">
      <CardHeader>
        <CardTitle>
          <h2>{decision.kind === "backlog" ? "Backlog recovery plan" : "Proposed recovery plan"}</h2>
        </CardTitle>
        <CardDescription>{p.description} Nothing changes until you accept.</CardDescription>
      </CardHeader>
      <CardContent className="flex flex-col gap-4 text-sm">
        <div className="overflow-x-auto">
          <table className="w-full min-w-[480px]">
            <thead className="text-left text-muted-foreground">
              <tr>
                <th className="py-1 pr-3 font-normal">Subject</th>
                <th className="py-1 pr-3 font-normal">Planned time now → proposed</th>
                <th className="py-1 font-normal">Topics fully covered</th>
              </tr>
            </thead>
            <tbody className="divide-y">
              {p.subjects.map((s) => (
                <tr key={s.subject_id}>
                  <td className="py-1.5 pr-3">{s.subject_name}</td>
                  <td className="py-1.5 pr-3 tabular-nums">
                    {minutesLabel(s.minutes_before)} → {minutesLabel(s.minutes_after)}
                  </td>
                  <td className="py-1.5 tabular-nums">
                    {s.topics_fully_covered} of {s.topics_open}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <div>
          <h3 className="font-medium">Trade-offs</h3>
          <ul className="list-disc pl-5">
            {p.trade_offs.map((t) => (
              <li key={t}>{t}</li>
            ))}
          </ul>
        </div>
        {p.deferred.length > 0 && (
          <div>
            <h3 className="font-medium">May not fit before the exam</h3>
            <ul className="list-disc pl-5">
              {p.deferred.map((d) => (
                <li key={d.id}>
                  {d.name} <span className="text-muted-foreground">({d.subject_name}, exam {dateLabel(d.exam_date)})</span>
                </li>
              ))}
            </ul>
          </div>
        )}
        <p className="text-xs text-muted-foreground">
          This is the best use of the time you have, not a promise of a result.
        </p>
        <div className="flex gap-2">
          <Button onClick={() => decide(true)} disabled={pending}>
            Accept this plan
          </Button>
          <Button variant="outline" onClick={() => decide(false)} disabled={pending}>
            Keep my current plan
          </Button>
        </div>
      </CardContent>
    </Card>
  );
}

function QuickSession() {
  const [session, setSession] = useState<Rescue | null>(null);
  const [done, setDone] = useState<Set<number>>(new Set());
  const [pending, setPending] = useState(false);

  async function start(minutes: number) {
    setPending(true);
    const { data, error } = await api.POST("/rescue-sessions", { body: { minutes } });
    setPending(false);
    if (error || !data) {
      toast.error(errorMessage(error));
      return;
    }
    setSession(data);
    setDone(new Set());
  }

  async function finish(helpful: boolean | null) {
    if (!session) return;
    const { error } = await api.POST("/rescue-sessions/{session_id}/complete", {
      params: { path: { session_id: session.id } },
      body: { helpful, items_done: [...done] },
    });
    if (error) toast.error(errorMessage(error));
    else toast.success("Session logged. Every bit counts.");
    setSession(null);
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>
          <h2>Short on time or energy today?</h2>
        </CardTitle>
        <CardDescription>Get a small, high-value session that fits. It supplements your plan; it doesn&apos;t replace it.</CardDescription>
      </CardHeader>
      <CardContent className="flex flex-col gap-4">
        {!session ? (
          <div className="flex flex-wrap gap-2">
            {[15, 30, 45].map((m) => (
              <Button key={m} variant="outline" onClick={() => start(m)} disabled={pending}>
                {m} minutes
              </Button>
            ))}
          </div>
        ) : (
          <>
            <p className="text-sm text-muted-foreground">
              About {minutesLabel(session.planned_minutes)} of your {session.minutes} minutes:
            </p>
            <ol className="flex flex-col gap-3">
              {session.items.map((item, i) => (
                <li key={i} className={cn("rounded-lg border p-3", done.has(i) && "bg-muted/40")}>
                  <label className="flex items-start gap-3">
                    <input
                      type="checkbox"
                      className="mt-1"
                      checked={done.has(i)}
                      onChange={() =>
                        setDone((d) => {
                          const n = new Set(d);
                          if (n.has(i)) n.delete(i);
                          else n.add(i);
                          return n;
                        })
                      }
                    />
                    <span className="flex flex-col gap-1">
                      <span className="font-medium">
                        {item.title} <Badge variant="outline">{minutesLabel(item.minutes)}</Badge>
                      </span>
                      <span className="text-sm text-muted-foreground">{item.instructions}</span>
                    </span>
                  </label>
                  <div className="mt-2 pl-7">
                    {item.kind === "questions" && item.assessment_id && (
                      <Link href={`/assessments/${item.assessment_id}`} className={buttonVariants({ size: "sm" })}>
                        Answer the questions
                      </Link>
                    )}
                    {item.kind === "mistake" && (
                      <Link href="/mistakes" className={buttonVariants({ size: "sm", variant: "outline" })}>
                        Open mistake notebook
                      </Link>
                    )}
                  </div>
                </li>
              ))}
            </ol>
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-sm">Done — was it useful?</span>
              <Button size="sm" onClick={() => finish(true)}>
                Yes
              </Button>
              <Button size="sm" variant="outline" onClick={() => finish(false)}>
                Not really
              </Button>
              <Button size="sm" variant="ghost" onClick={() => finish(null)}>
                Skip
              </Button>
            </div>
          </>
        )}
      </CardContent>
    </Card>
  );
}

export default function RescuePage() {
  const status = useResource(() => api.GET("/study-plans/recovery"));
  const [creating, setCreating] = useState<string | null>(null);

  async function propose(mode: "balanced" | "max_attainable") {
    setCreating(mode);
    const { error } = await api.POST("/study-plans/recovery", { body: { mode } });
    setCreating(null);
    if (error) toast.error(errorMessage(error));
    void status.reload();
  }

  if (status.loading && !status.data) return <PageSkeleton title="Exam rescue" />;
  if (status.error) return <ErrorBlock message={status.error} onRetry={status.reload} />;
  const s = status.data!;
  const pending = s.pending[0];

  return (
    <div className="flex flex-col gap-6">
      <PageHeader
        title="Exam rescue"
        description="When the original plan no longer fits, get a revised plan that makes the most of the time left, using the same daily limits."
      />
      <QuickSession />
      <Card>
        <CardHeader>
          <CardTitle>
            <h2>{s.recommended ? "Recovery mode is recommended" : "Your plan looks manageable"}</h2>
          </CardTitle>
          <CardDescription>
            {s.signals.length ? "Why:" : "No warning signs right now. You can still preview a recovery plan."}
          </CardDescription>
        </CardHeader>
        <CardContent className="flex flex-col gap-4 text-sm">
          {s.signals.length > 0 && (
            <ul className="list-disc pl-5">
              {s.signals.map((sig) => (
                <li key={`${sig.key}-${sig.subject_id ?? ""}`}>{sig.message}</li>
              ))}
            </ul>
          )}
          <div className="grid gap-3 md:grid-cols-2">
            {s.modes.map((m) => (
              <div key={m.mode} className="flex flex-col gap-2 rounded-lg border p-3">
                <p>{m.description}</p>
                <div>
                  <Button size="sm" variant="outline" onClick={() => propose(m.mode)} disabled={creating !== null}>
                    {creating === m.mode ? "Working it out…" : "Preview this plan"}
                  </Button>
                </div>
              </div>
            ))}
          </div>
        </CardContent>
      </Card>
      {pending && <Proposal key={pending.id} decision={pending} onDone={() => void status.reload()} />}
    </div>
  );
}
