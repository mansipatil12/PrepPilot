"use client";

import { useState } from "react";
import { toast } from "sonner";

import { PriorityBadge } from "@/components/common";
import { PriorityWhy } from "@/components/priority-why";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { api, errorMessage, type Schemas } from "@/lib/api/client";
import { ACTIVITY_LABELS, dateLabel, minutesLabel, todayIso } from "@/lib/format";
import { cn } from "@/lib/utils";

type Task = Schemas["TaskOut"];

/** A study task with its reason, expected outcome and complete / skip / move actions. */
export function TaskCard({ task, onChanged }: { task: Task; onChanged: (task: Task) => void }) {
  const [moving, setMoving] = useState(false);
  const [moveDate, setMoveDate] = useState(task.date);
  const [pending, setPending] = useState(false);
  const [whyOpen, setWhyOpen] = useState(false);
  const done = task.status !== "pending";

  async function act(promise: Promise<{ data?: Task; error?: unknown }>, message: string) {
    setPending(true);
    const { data, error } = await promise;
    setPending(false);
    if (error || !data) {
      toast.error(errorMessage(error));
      return;
    }
    toast.success(message);
    setMoving(false);
    onChanged(data);
  }

  const path = { params: { path: { task_id: task.id } } };
  return (
    <article
      className={cn("rounded-lg border p-3", done && "bg-muted/40")}
      aria-label={`${task.title}, ${task.status}`}
    >
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="min-w-0 flex-1">
          <h3 className={cn("font-medium", task.status === "completed" && "line-through decoration-1")}>
            {task.title}
          </h3>
          <div className="mt-1 flex flex-wrap items-center gap-1.5 text-sm text-muted-foreground">
            {task.subject_name && <span>{task.subject_name}</span>}
            <span aria-hidden>·</span>
            <span>{ACTIVITY_LABELS[task.activity_type]}</span>
            <span aria-hidden>·</span>
            <span>{minutesLabel(task.duration_minutes)}</span>
            {task.screen_free && <Badge variant="outline">Screen-free</Badge>}
            {task.status === "pending" && <PriorityBadge level={task.priority_level} />}
            {task.status === "completed" && <Badge variant="secondary">Done</Badge>}
            {task.status === "skipped" && <Badge variant="outline">Skipped</Badge>}
            {task.original_date && <span>(moved from {dateLabel(task.original_date)})</span>}
          </div>
        </div>
        {!done && (
          <div className="flex flex-wrap gap-1.5">
            <Button size="sm" disabled={pending} onClick={() => act(api.POST("/study-tasks/{task_id}/complete", { ...path, body: {} }), "Nice work!")}>
              Done
            </Button>
            <Button size="sm" variant="outline" disabled={pending} onClick={() => setMoving((m) => !m)} aria-expanded={moving}>
              Move
            </Button>
            <Button size="sm" variant="ghost" disabled={pending} onClick={() => act(api.POST("/study-tasks/{task_id}/skip", { ...path, body: {} }), "Skipped")}>
              Skip
            </Button>
          </div>
        )}
      </div>
      <details className="mt-2 text-sm" onToggle={(e) => setWhyOpen((e.target as HTMLDetailsElement).open)}>
        <summary className="cursor-pointer text-muted-foreground hover:text-foreground">Why this, and what to aim for</summary>
        <p className="mt-1">{task.reason}</p>
        <p className="mt-1 text-muted-foreground">{task.expected_outcome}</p>
        {whyOpen && task.topic_id && task.status === "pending" && (
          <div className="mt-2 rounded-md bg-muted/40 p-2">
            <PriorityWhy topicId={task.topic_id} />
          </div>
        )}
      </details>
      {moving && (
        <form
          className="mt-3 flex flex-wrap items-center gap-2"
          onSubmit={(e) => {
            e.preventDefault();
            void act(api.POST("/study-tasks/{task_id}/reschedule", { ...path, body: { date: moveDate } }), "Task moved");
          }}
        >
          <label htmlFor={`move-${task.id}`} className="text-sm">
            Move to
          </label>
          <Input id={`move-${task.id}`} type="date" min={todayIso()} value={moveDate} onChange={(e) => setMoveDate(e.target.value)} className="w-44" />
          <Button size="sm" type="submit" disabled={pending}>
            Move
          </Button>
        </form>
      )}
    </article>
  );
}
