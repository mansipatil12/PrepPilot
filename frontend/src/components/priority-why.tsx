"use client";

import { useEffect, useState } from "react";

import { api, type Schemas } from "@/lib/api/client";

type Priority = Schemas["TopicPriorityOut"];

export const BUCKET_LABELS: Record<string, string> = {
  needs_attention: "Needs attention",
  mastered_needs_revision: "Mastered — keep revising",
  deferrable: "Can wait",
  may_not_fit: "May not fit before the exam",
};

/** Factor breakdown for a topic's priority, as horizontal bars of each factor's contribution. */
export function PriorityFactors({ priority }: { priority: Priority }) {
  const max = Math.max(...priority.factors.map((f) => f.contribution), 0.0001);
  return (
    <div className="flex flex-col gap-1.5">
      <p className="text-sm">
        <span className="font-medium">{BUCKET_LABELS[priority.bucket]}</span>{" "}
        <span className="text-muted-foreground">· score {Math.round(priority.score * 100)}/100</span>
      </p>
      <ul className="flex flex-col gap-1 text-sm" aria-label="Priority factors">
        {priority.factors
          .filter((f) => f.contribution > 0)
          .map((f) => (
            <li key={f.key} className="grid grid-cols-[10rem_1fr_3rem] items-center gap-2">
              <span className="text-muted-foreground">{f.label}</span>
              <span className="h-2 rounded-full bg-muted" aria-hidden>
                <span
                  className="block h-2 rounded-full bg-[var(--viz-series-1)]"
                  style={{ width: `${(f.contribution / max) * 100}%` }}
                />
              </span>
              <span className="text-right tabular-nums">{Math.round(f.contribution * 100)}</span>
            </li>
          ))}
      </ul>
    </div>
  );
}

/** Lazily loads and shows why a topic has its priority. */
export function PriorityWhy({ topicId }: { topicId: string }) {
  const [priority, setPriority] = useState<Priority | null | undefined>(undefined);

  useEffect(() => {
    let cancelled = false;
    api.GET("/topics/{topic_id}/priority", { params: { path: { topic_id: topicId } } }).then(({ data }) => {
      if (!cancelled) setPriority(data ?? null);
    });
    return () => {
      cancelled = true;
    };
  }, [topicId]);

  if (priority === undefined) return <p className="text-sm text-muted-foreground">Loading…</p>;
  if (priority === null) return <p className="text-sm text-muted-foreground">Not in the current plan.</p>;
  return <PriorityFactors priority={priority} />;
}
