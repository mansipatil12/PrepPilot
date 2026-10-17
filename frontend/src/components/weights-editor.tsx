"use client";

import { useState } from "react";
import { toast } from "sonner";

import { ErrorBlock, LoadingBlock } from "@/components/common";
import { Button } from "@/components/ui/button";
import { api, errorMessage, type Schemas } from "@/lib/api/client";
import { useResource } from "@/lib/use-resource";

type Weights = Schemas["SchedulingWeightsIO"];
type WeightsOut = Schemas["SchedulingWeightsOut"];

const FIELDS: { key: keyof Weights; label: string; hint: string }[] = [
  { key: "weightage", label: "Exam weightage", hint: "Topics worth more marks" },
  { key: "knowledge_gap", label: "Knowledge gap", hint: "Topics you scored low on" },
  { key: "urgency", label: "Exam urgency", hint: "Subjects with exams coming soon" },
  { key: "difficulty", label: "Difficulty", hint: "Harder topics" },
  { key: "prerequisite", label: "Foundations", hint: "Topics other topics depend on" },
  { key: "time_needed", label: "Study time needed", hint: "Big topics start earlier" },
  { key: "mistakes", label: "Unresolved mistakes", hint: "Topics in your mistake notebook" },
  { key: "forgetting_risk", label: "Forgetting risk", hint: "Topics overdue for revision" },
];

/** How much each factor counts in topic priority. Takes effect when the plan is next rebuilt. */
export function WeightsEditor() {
  const resource = useResource(() => api.GET("/students/me/scheduling-weights"));
  if (resource.loading && !resource.data) return <LoadingBlock rows={2} />;
  if (resource.error) return <ErrorBlock message={resource.error} onRetry={resource.reload} />;
  return (
    <WeightsForm
      key={JSON.stringify(resource.data)}
      initial={resource.data as WeightsOut}
      onSaved={() => void resource.reload()}
    />
  );
}

function WeightsForm({ initial, onSaved }: { initial: WeightsOut; onSaved: () => void }) {
  const [values, setValues] = useState<Weights>(() =>
    Object.fromEntries(FIELDS.map((f) => [f.key, initial[f.key] ?? 0])) as Weights,
  );
  const [pending, setPending] = useState(false);
  const total = FIELDS.reduce((sum, f) => sum + (values[f.key] ?? 0), 0);

  async function save() {
    setPending(true);
    const { error } = await api.PUT("/students/me/scheduling-weights", { body: values });
    setPending(false);
    if (error) {
      toast.error(errorMessage(error));
      return;
    }
    toast.success("Saved. Regenerate your plan to apply it.");
    onSaved();
  }

  async function reset() {
    setPending(true);
    await api.DELETE("/students/me/scheduling-weights");
    setPending(false);
    toast.success("Back to the defaults");
    onSaved();
  }

  return (
    <div className="flex flex-col gap-4">
      <p className="text-sm text-muted-foreground">
        {initial.is_default ? "Using the default balance." : "Using your custom balance."} Shares are relative: what matters is
        how big each one is compared with the others.
      </p>
      <div className="grid gap-x-8 gap-y-3 sm:grid-cols-2">
        {FIELDS.map((f) => {
          const share = total > 0 ? Math.round(((values[f.key] ?? 0) / total) * 100) : 0;
          return (
            <label key={f.key} className="flex flex-col gap-1 text-sm">
              <span className="flex justify-between">
                <span className="font-medium">{f.label}</span>
                <span className="tabular-nums text-muted-foreground">{share}%</span>
              </span>
              <input
                type="range"
                min={0}
                max={1}
                step={0.05}
                value={values[f.key] ?? 0}
                onChange={(e) => setValues((v) => ({ ...v, [f.key]: Number(e.target.value) }))}
                aria-valuetext={`${share}% of priority`}
              />
              <span className="text-xs text-muted-foreground">{f.hint}</span>
            </label>
          );
        })}
      </div>
      <div className="flex gap-2">
        <Button onClick={save} disabled={pending || total <= 0}>
          Save weights
        </Button>
        {!initial.is_default && (
          <Button variant="outline" onClick={reset} disabled={pending}>
            Reset to defaults
          </Button>
        )}
      </div>
    </div>
  );
}
