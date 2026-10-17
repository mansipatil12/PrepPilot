"use client";

import { useState } from "react";
import type { FormEvent } from "react";

import { MasteryBadge } from "@/components/common";
import { PriorityWhy } from "@/components/priority-why";
import { RatingInput } from "@/components/rating-input";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { api, errorMessage, type Schemas } from "@/lib/api/client";

type Topic = Schemas["TopicOut"];
type Subject = Schemas["SubjectOut"];

const selectClass =
  "h-8 rounded-lg border border-input bg-transparent px-2.5 text-sm outline-none focus-visible:border-ring focus-visible:ring-3 focus-visible:ring-ring/50";

export function TopicDialog({
  topic,
  subjects,
  open,
  onOpenChange,
  onSaved,
}: {
  topic: Topic;
  subjects: Subject[];
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onSaved: () => void;
}) {
  const [weightageUnknown, setWeightageUnknown] = useState(topic.weightage == null);
  const [selfRating, setSelfRating] = useState(topic.self_rating ?? null);
  const [prereqs, setPrereqs] = useState<Set<string>>(new Set(topic.prerequisite_ids));
  const [error, setError] = useState<string | null>(null);
  const [pending, setPending] = useState(false);

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setPending(true);
    setError(null);
    const { error: updateError } = await api.PATCH("/topics/{topic_id}", {
      params: { path: { topic_id: topic.id } },
      body: {
        name: String(form.get("name")),
        description: String(form.get("description") ?? "") || null,
        difficulty: Number(form.get("difficulty")),
        weightage: weightageUnknown ? null : Number(form.get("weightage")),
        estimated_minutes: Number(form.get("estimated_minutes")),
        status: form.get("status") as Topic["status"],
        ...(selfRating != null ? { self_rating: selfRating } : {}),
      },
    });
    if (updateError) {
      setPending(false);
      setError(errorMessage(updateError));
      return;
    }
    const changed =
      prereqs.size !== topic.prerequisite_ids.length ||
      topic.prerequisite_ids.some((id) => !prereqs.has(id));
    if (changed) {
      const { error: prereqError } = await api.PUT("/topics/{topic_id}/prerequisites", {
        params: { path: { topic_id: topic.id } },
        body: { prerequisite_ids: [...prereqs] },
      });
      if (prereqError) {
        setPending(false);
        setError(errorMessage(prereqError));
        return;
      }
    }
    setPending(false);
    onSaved();
    onOpenChange(false);
  }

  function togglePrereq(id: string) {
    setPrereqs((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  }

  const otherTopics = subjects.flatMap((s) =>
    s.chapters.flatMap((c) =>
      c.topics.filter((t) => t.id !== topic.id).map((t) => ({ ...t, subjectName: s.name })),
    ),
  );

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-h-[90vh] overflow-y-auto sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>Edit topic</DialogTitle>
          <DialogDescription>
            Your self-rating is stored separately from assessed mastery and never changes it.
          </DialogDescription>
        </DialogHeader>
        <form onSubmit={onSubmit} className="flex flex-col gap-4">
          {error && (
            <Alert variant="destructive" role="alert">
              <AlertDescription>{error}</AlertDescription>
            </Alert>
          )}
          <div className="flex flex-col gap-2">
            <Label htmlFor="topic-name">Name</Label>
            <Input id="topic-name" name="name" defaultValue={topic.name} required maxLength={200} />
          </div>
          <div className="flex flex-col gap-2">
            <Label htmlFor="topic-description">Description</Label>
            <Textarea id="topic-description" name="description" defaultValue={topic.description ?? ""} rows={2} />
          </div>
          <div className="grid grid-cols-2 gap-4">
            <div className="flex flex-col gap-2">
              <Label htmlFor="topic-difficulty">Difficulty</Label>
              <select id="topic-difficulty" name="difficulty" defaultValue={topic.difficulty} className={selectClass}>
                <option value={1}>Easy</option>
                <option value={2}>Medium</option>
                <option value={3}>Hard</option>
              </select>
            </div>
            <div className="flex flex-col gap-2">
              <Label htmlFor="topic-status">Status</Label>
              <select id="topic-status" name="status" defaultValue={topic.status} className={selectClass}>
                <option value="not_started">Not started</option>
                <option value="in_progress">In progress</option>
                <option value="completed">Completed</option>
              </select>
            </div>
            <div className="flex flex-col gap-2">
              <Label htmlFor="topic-weightage">Exam weightage (%)</Label>
              <Input
                id="topic-weightage"
                name="weightage"
                type="number"
                min={0}
                max={100}
                step="0.5"
                defaultValue={topic.weightage ?? ""}
                disabled={weightageUnknown}
                required={!weightageUnknown}
              />
              <label className="flex items-center gap-2 text-sm">
                <input
                  type="checkbox"
                  checked={weightageUnknown}
                  onChange={(e) => setWeightageUnknown(e.target.checked)}
                />
                Unknown
              </label>
            </div>
            <div className="flex flex-col gap-2">
              <Label htmlFor="topic-minutes">Estimated learning time (min)</Label>
              <Input
                id="topic-minutes"
                name="estimated_minutes"
                type="number"
                min={15}
                max={6000}
                step={5}
                defaultValue={topic.estimated_minutes}
                required
              />
            </div>
          </div>
          <div className="flex flex-col gap-2">
            <span className="text-sm font-medium">How well do you understand it?</span>
            <RatingInput name={`rating-${topic.id}`} label="Self-rating" value={selfRating} onChange={setSelfRating} />
          </div>
          <div className="flex flex-col gap-1">
            <span className="text-sm font-medium">Assessed mastery</span>
            <div className="flex flex-wrap items-center gap-2 text-sm">
              <MasteryBadge band={topic.mastery_band} value={topic.mastery} provisional={topic.mastery_provisional} />
              {topic.mastery_uncertainty != null && (
                <span className="text-muted-foreground">±{Math.round(topic.mastery_uncertainty * 100)} pts</span>
              )}
              {topic.mastery_trend && topic.mastery_trend !== "stable" && (
                <span className="text-muted-foreground">{topic.mastery_trend}</span>
              )}
              <span className="text-muted-foreground">from {topic.evidence_count} answers</span>
            </div>
            <p className="text-sm text-muted-foreground">{topic.calibration.message}</p>
          </div>
          {topic.priority_bucket && (
            <details className="text-sm">
              <summary className="cursor-pointer font-medium">Why this priority?</summary>
              <div className="mt-2">
                <PriorityWhy topicId={topic.id} />
              </div>
            </details>
          )}
          <fieldset className="flex flex-col gap-2">
            <legend className="mb-1 text-sm font-medium">Prerequisites (learn these first)</legend>
            <div className="max-h-40 overflow-y-auto rounded-lg border p-2">
              {otherTopics.length === 0 && <p className="text-sm text-muted-foreground">No other topics yet.</p>}
              {otherTopics.map((t) => (
                <label key={t.id} className="flex items-center gap-2 py-0.5 text-sm">
                  <input type="checkbox" checked={prereqs.has(t.id)} onChange={() => togglePrereq(t.id)} />
                  <span>
                    {t.name} <span className="text-muted-foreground">· {t.subjectName}</span>
                  </span>
                </label>
              ))}
            </div>
          </fieldset>
          <DialogFooter>
            <Button type="button" variant="outline" onClick={() => onOpenChange(false)}>
              Cancel
            </Button>
            <Button type="submit" disabled={pending}>
              {pending ? "Saving…" : "Save"}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}
