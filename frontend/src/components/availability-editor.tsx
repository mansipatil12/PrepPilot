"use client";

import { useState } from "react";
import { toast } from "sonner";

import { ErrorBlock, LoadingBlock } from "@/components/common";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { api, errorMessage, type Schemas } from "@/lib/api/client";
import { WEEKDAYS, dateLabel, minutesLabel } from "@/lib/format";
import { useResource } from "@/lib/use-resource";

type Availability = Schemas["AvailabilityOut"];
type Draft = Schemas["AvailabilityIn"];

const selectClass =
  "h-8 rounded-lg border border-input bg-transparent px-2 text-sm outline-none focus-visible:border-ring focus-visible:ring-3 focus-visible:ring-ring/50";

const BUDGET_FIELDS: { key: keyof Draft["budget"]; label: string; min: number; max: number; hint: string }[] = [
  { key: "weekday_minutes", label: "Weekday study time (min)", min: 0, max: 1440, hint: "Mon–Fri" },
  { key: "weekend_minutes", label: "Weekend study time (min)", min: 0, max: 1440, hint: "Sat–Sun" },
  { key: "max_daily_minutes", label: "Never more than (min/day)", min: 15, max: 1440, hint: "Hard daily limit" },
  { key: "session_minutes", label: "Session length (min)", min: 15, max: 240, hint: "Longest single task" },
  { key: "break_minutes", label: "Break between sessions (min)", min: 0, max: 60, hint: "" },
];

export function AvailabilityEditor({ onSaved }: { onSaved?: () => void }) {
  const resource = useResource(() => api.GET("/students/me/availability"));
  if (resource.loading && !resource.data) return <LoadingBlock rows={3} />;
  if (resource.error) return <ErrorBlock message={resource.error} onRetry={resource.reload} />;
  return (
    <AvailabilityForm
      key={JSON.stringify(resource.data)}
      initial={resource.data as Availability}
      onSaved={(saved) => {
        resource.setData(saved);
        onSaved?.();
      }}
    />
  );
}

function AvailabilityForm({ initial, onSaved }: { initial: Availability; onSaved: (a: Availability) => void }) {
  const [draft, setDraft] = useState<Draft>({
    budget: initial.budget,
    windows: initial.windows,
    commitments: initial.commitments,
    exceptions: initial.exceptions,
  });
  const [pending, setPending] = useState(false);

  function update<K extends keyof Draft>(key: K, value: Draft[K]) {
    setDraft((d) => ({ ...d, [key]: value }));
  }

  async function save() {
    setPending(true);
    const { data, error } = await api.PUT("/students/me/availability", { body: draft });
    setPending(false);
    if (error || !data) {
      toast.error(errorMessage(error));
      return;
    }
    toast.success("Availability saved");
    onSaved(data);
  }

  return (
    <div className="flex flex-col gap-8">
      <section aria-labelledby="budget-heading" className="flex flex-col gap-3">
        <h3 id="budget-heading" className="font-medium">
          Study time
        </h3>
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {BUDGET_FIELDS.map((f) => (
            <div key={f.key} className="flex flex-col gap-1.5">
              <Label htmlFor={`budget-${f.key}`}>{f.label}</Label>
              <Input
                id={`budget-${f.key}`}
                type="number"
                min={f.min}
                max={f.max}
                step={5}
                value={draft.budget[f.key] ?? 0}
                onChange={(e) => update("budget", { ...draft.budget, [f.key]: Number(e.target.value) })}
              />
              {f.hint && <span className="text-xs text-muted-foreground">{f.hint}</span>}
            </div>
          ))}
        </div>
      </section>

      <TimeRows
        title="Preferred study windows"
        description="When you like to study. If a day has none, 6:00–22:00 is assumed."
        rows={draft.windows ?? []}
        onChange={(rows) => update("windows", rows)}
        newRow={() => ({ weekday: 0, start_time: "17:00", end_time: "19:00" })}
      />

      <TimeRows
        title="Regular commitments"
        description="School, college, coaching, work… Study time is never scheduled over these."
        rows={draft.commitments ?? []}
        withTitle
        onChange={(rows) => update("commitments", rows as Draft["commitments"])}
        newRow={() => ({ title: "", weekday: 0, start_time: "09:00", end_time: "15:00" })}
      />

      <section aria-labelledby="exceptions-heading" className="flex flex-col gap-3">
        <div>
          <h3 id="exceptions-heading" className="font-medium">
            Exceptions
          </h3>
          <p className="text-sm text-muted-foreground">
            Days you can&apos;t study, or temporary changes (set the minutes you&apos;ll have that day).
          </p>
        </div>
        {(draft.exceptions ?? []).map((ex, i) => (
          <div key={i} className="flex flex-wrap items-end gap-2">
            <div className="flex flex-col gap-1">
              <Label htmlFor={`ex-date-${i}`}>Date</Label>
              <Input
                id={`ex-date-${i}`}
                type="date"
                value={ex.date}
                onChange={(e) =>
                  update("exceptions", draft.exceptions!.map((x, j) => (j === i ? { ...x, date: e.target.value } : x)))
                }
                className="w-44"
              />
            </div>
            <div className="flex flex-col gap-1">
              <Label htmlFor={`ex-min-${i}`}>Minutes available</Label>
              <Input
                id={`ex-min-${i}`}
                type="number"
                min={0}
                max={1440}
                step={5}
                value={ex.available_minutes ?? 0}
                onChange={(e) =>
                  update(
                    "exceptions",
                    draft.exceptions!.map((x, j) => (j === i ? { ...x, available_minutes: Number(e.target.value) } : x)),
                  )
                }
                className="w-32"
              />
            </div>
            <div className="flex flex-col gap-1">
              <Label htmlFor={`ex-reason-${i}`}>Reason (optional)</Label>
              <Input
                id={`ex-reason-${i}`}
                value={ex.reason ?? ""}
                maxLength={200}
                onChange={(e) =>
                  update("exceptions", draft.exceptions!.map((x, j) => (j === i ? { ...x, reason: e.target.value } : x)))
                }
                className="w-56"
              />
            </div>
            <Button
              variant="ghost"
              size="sm"
              onClick={() => update("exceptions", draft.exceptions!.filter((_, j) => j !== i))}
            >
              Remove
            </Button>
          </div>
        ))}
        <div>
          <Button
            variant="outline"
            size="sm"
            onClick={() =>
              update("exceptions", [...(draft.exceptions ?? []), { date: initial.next_days[1]?.date ?? "", available_minutes: 0 }])
            }
          >
            Add exception
          </Button>
        </div>
      </section>

      <section aria-labelledby="preview-heading" className="flex flex-col gap-2">
        <h3 id="preview-heading" className="font-medium">
          Next two weeks (as saved)
        </h3>
        <ul className="grid grid-cols-2 gap-2 text-sm sm:grid-cols-4 lg:grid-cols-7">
          {initial.next_days.map((d) => (
            <li key={d.date} className="rounded-md border p-2">
              <p className="text-muted-foreground">{dateLabel(d.date)}</p>
              <p className="font-medium">{d.study_minutes ? minutesLabel(d.study_minutes) : "None"}</p>
            </li>
          ))}
        </ul>
      </section>

      <div>
        <Button onClick={save} disabled={pending}>
          {pending ? "Saving…" : "Save availability"}
        </Button>
      </div>
    </div>
  );
}

type Row = { weekday: number; start_time: string; end_time: string; title?: string };

function TimeRows<T extends Row>({
  title,
  description,
  rows,
  onChange,
  newRow,
  withTitle = false,
}: {
  title: string;
  description: string;
  rows: T[];
  onChange: (rows: T[]) => void;
  newRow: () => T;
  withTitle?: boolean;
}) {
  const id = title.toLowerCase().replace(/\W+/g, "-");
  const set = (i: number, patch: Partial<Row>) => onChange(rows.map((r, j) => (j === i ? { ...r, ...patch } : r)));
  return (
    <section aria-labelledby={id} className="flex flex-col gap-3">
      <div>
        <h3 id={id} className="font-medium">
          {title}
        </h3>
        <p className="text-sm text-muted-foreground">{description}</p>
      </div>
      {rows.map((r, i) => (
        <div key={i} className="flex flex-wrap items-end gap-2">
          {withTitle && (
            <div className="flex flex-col gap-1">
              <Label htmlFor={`${id}-title-${i}`}>What</Label>
              <Input
                id={`${id}-title-${i}`}
                value={r.title ?? ""}
                maxLength={100}
                required
                onChange={(e) => set(i, { title: e.target.value })}
                className="w-40"
              />
            </div>
          )}
          <div className="flex flex-col gap-1">
            <Label htmlFor={`${id}-day-${i}`}>Day</Label>
            <select
              id={`${id}-day-${i}`}
              value={r.weekday}
              onChange={(e) => set(i, { weekday: Number(e.target.value) })}
              className={selectClass}
            >
              {WEEKDAYS.map((d, n) => (
                <option key={d} value={n}>
                  {d}
                </option>
              ))}
            </select>
          </div>
          <div className="flex flex-col gap-1">
            <Label htmlFor={`${id}-start-${i}`}>From</Label>
            <Input
              id={`${id}-start-${i}`}
              type="time"
              value={r.start_time.slice(0, 5)}
              onChange={(e) => set(i, { start_time: e.target.value })}
              className="w-32"
            />
          </div>
          <div className="flex flex-col gap-1">
            <Label htmlFor={`${id}-end-${i}`}>To</Label>
            <Input
              id={`${id}-end-${i}`}
              type="time"
              value={r.end_time.slice(0, 5)}
              onChange={(e) => set(i, { end_time: e.target.value })}
              className="w-32"
            />
          </div>
          <Button variant="ghost" size="sm" onClick={() => onChange(rows.filter((_, j) => j !== i))}>
            Remove
          </Button>
          <Button
            variant="ghost"
            size="sm"
            title="Copy to the next day"
            onClick={() => onChange([...rows, { ...r, weekday: (r.weekday + 1) % 7 }])}
          >
            Copy to next day
          </Button>
        </div>
      ))}
      <div>
        <Button variant="outline" size="sm" onClick={() => onChange([...rows, newRow()])}>
          Add
        </Button>
      </div>
    </section>
  );
}
