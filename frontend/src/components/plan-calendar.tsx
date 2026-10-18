"use client";

import { ChevronLeftIcon, ChevronRightIcon } from "lucide-react";
import { useMemo, useState } from "react";

import { PriorityBadge } from "@/components/common";
import { TaskCard } from "@/components/task-card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import type { Schemas } from "@/lib/api/client";
import { addDays, mondayOf, monthStart, parse } from "@/lib/dates";
import { ACTIVITY_LABELS, dateLabel, minutesLabel, todayIso } from "@/lib/format";
import { cn } from "@/lib/utils";

type Plan = Schemas["PlanOut"];
type Task = Schemas["TaskOut"];
type Day = Plan["days"][number];

type View = "month" | "week" | "day";
const VIEWS: { id: View; label: string }[] = [
  { id: "month", label: "Month" },
  { id: "week", label: "Week" },
  { id: "day", label: "Day" },
];
const SHORT_WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
const SUBJECT_COLOURS = ["var(--chart-1)", "var(--chart-2)", "var(--chart-3)"];

// --- Task detail (shared by hover cards) -----------------------------------------------------

function TaskDetail({ task }: { task: Task }) {
  return (
    <div className="flex flex-col gap-1 text-sm">
      <p className={cn("font-medium", task.status === "completed" && "line-through decoration-1")}>{task.title}</p>
      <div className="flex flex-wrap items-center gap-1.5 text-xs text-muted-foreground">
        {task.subject_name && <span>{task.subject_name}</span>}
        <span aria-hidden>·</span>
        <span>{ACTIVITY_LABELS[task.activity_type]}</span>
        <span aria-hidden>·</span>
        <span>{minutesLabel(task.duration_minutes)}</span>
        {task.screen_free && <Badge variant="outline">Screen-free</Badge>}
        {task.status === "pending" && <PriorityBadge level={task.priority_level} />}
        {task.status === "completed" && <Badge variant="secondary">Done</Badge>}
        {task.status === "skipped" && <Badge variant="outline">Skipped</Badge>}
        {task.status === "missed" && <Badge variant="outline">Missed</Badge>}
      </div>
      {task.original_date && <p className="text-xs text-muted-foreground">Moved from {dateLabel(task.original_date)}</p>}
      <p>
        <span className="font-medium">Why: </span>
        {task.reason}
      </p>
      <p className="text-muted-foreground">
        <span className="font-medium">Aim: </span>
        {task.expected_outcome}
      </p>
    </div>
  );
}

/** Hover / keyboard-focus card. `col` and `row` keep it inside the grid's edges. */
function HoverCard({
  id,
  col,
  row,
  children,
}: {
  id: string;
  col: number;
  row: number;
  children: React.ReactNode;
}) {
  return (
    <div
      id={id}
      role="tooltip"
      className={cn(
        "invisible absolute z-30 flex max-h-96 w-80 max-w-[85vw] flex-col gap-3 overflow-y-auto rounded-lg border bg-popover p-3 text-left text-popover-foreground opacity-0 shadow-lg transition-opacity",
        "group-focus-within:visible group-focus-within:opacity-100 group-hover:visible group-hover:opacity-100",
        row >= 2 ? "bottom-full mb-1" : "top-full mt-1",
        col <= 2 ? "left-0" : col >= 4 ? "right-0" : "left-1/2 -translate-x-1/2",
      )}
    >
      {children}
    </div>
  );
}

function colourFor(colours: Map<string, string>, task: Task): string {
  return colours.get(task.subject_name ?? "") ?? "var(--chart-4)";
}

function Chip({ task, colours, compact }: { task: Task; colours: Map<string, string>; compact?: boolean }) {
  return (
    <span
      className={cn(
        "block truncate rounded-sm border-l-4 bg-muted/60 px-1.5 text-xs leading-5",
        task.status === "completed" && "text-muted-foreground line-through decoration-1",
        task.status !== "pending" && task.status !== "completed" && "opacity-60",
      )}
      style={{ borderLeftColor: colourFor(colours, task) }}
    >
      {compact ? task.title : `${task.title} · ${minutesLabel(task.duration_minutes)}`}
    </span>
  );
}

// --- Views -----------------------------------------------------------------------------------

function MonthView({
  anchor,
  days,
  colours,
  onOpenDay,
}: {
  anchor: string;
  days: Map<string, Day>;
  colours: Map<string, string>;
  onOpenDay: (date: string) => void;
}) {
  const first = monthStart(anchor);
  const gridStart = mondayOf(first);
  const month = parse(first).getMonth();
  const weeks = Math.ceil(((parse(first).getTime() - parse(gridStart).getTime()) / 864e5 + new Date(parse(first).getFullYear(), month + 1, 0).getDate()) / 7);
  const today = todayIso();

  return (
    <div role="grid" aria-label={dateLabel(first, { weekday: undefined, day: undefined, month: "long", year: "numeric" })} className="rounded-lg border">
      <div role="row" className="grid grid-cols-7 border-b bg-muted/40 text-center text-xs font-medium text-muted-foreground">
        {SHORT_WEEKDAYS.map((d) => (
          <div key={d} role="columnheader" className="py-1.5">
            {d}
          </div>
        ))}
      </div>
      <div className="grid grid-cols-7">
        {Array.from({ length: weeks * 7 }, (_, i) => {
          const date = addDays(gridStart, i);
          const col = i % 7;
          const row = Math.floor(i / 7);
          const inMonth = parse(date).getMonth() === month;
          const day = days.get(date);
          const tasks = day?.tasks ?? [];
          const label = `${dateLabel(date, { weekday: "long" })}: ${tasks.length ? `${tasks.length} task${tasks.length > 1 ? "s" : ""}, ${minutesLabel(day!.planned_minutes)}` : "nothing planned"}`;
          return (
            <div key={date} role="gridcell" className={cn("group relative min-h-24 border-b border-r p-1 last:border-r-0 [&:nth-child(7n)]:border-r-0", !inMonth && "bg-muted/30 text-muted-foreground")}>
              <button
                type="button"
                aria-label={label}
                aria-describedby={tasks.length ? `tip-${date}` : undefined}
                onClick={() => onOpenDay(date)}
                className="flex h-full w-full flex-col items-stretch gap-0.5 rounded-sm text-left focus-visible:outline-2 focus-visible:outline-offset-1"
              >
                <span
                  className={cn(
                    "mb-0.5 inline-flex size-6 items-center justify-center self-start rounded-full text-xs",
                    date === today && "bg-primary font-semibold text-primary-foreground",
                  )}
                >
                  {parse(date).getDate()}
                </span>
                {tasks.slice(0, 3).map((t) => (
                  <Chip key={t.id} task={t} colours={colours} compact />
                ))}
                {tasks.length > 3 && <span className="px-1 text-xs text-muted-foreground">+{tasks.length - 3} more</span>}
              </button>
              {tasks.length > 0 && (
                <HoverCard id={`tip-${date}`} col={col} row={row}>
                  <div className="flex items-baseline justify-between gap-2">
                    <p className="font-semibold">{dateLabel(date, { weekday: "long" })}</p>
                    <p className="text-xs text-muted-foreground">
                      {minutesLabel(day!.planned_minutes)} of {minutesLabel(day!.capacity_minutes)}
                    </p>
                  </div>
                  {day!.note && <p className="text-xs text-muted-foreground">{day!.note}</p>}
                  {tasks.map((t) => (
                    <div key={t.id} className="border-t pt-2 first-of-type:border-t-0 first-of-type:pt-0">
                      <TaskDetail task={t} />
                    </div>
                  ))}
                </HoverCard>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}

function WeekView({
  anchor,
  days,
  colours,
  onOpenDay,
}: {
  anchor: string;
  days: Map<string, Day>;
  colours: Map<string, string>;
  onOpenDay: (date: string) => void;
}) {
  const start = mondayOf(anchor);
  const today = todayIso();
  return (
    <div className="grid grid-cols-1 gap-2 md:grid-cols-7">
      {Array.from({ length: 7 }, (_, col) => {
        const date = addDays(start, col);
        const day = days.get(date);
        const tasks = day?.tasks ?? [];
        return (
          <section key={date} aria-label={dateLabel(date, { weekday: "long" })} className={cn("flex min-h-32 flex-col gap-1 rounded-lg border p-2", date === today && "border-primary")}>
            <button type="button" onClick={() => onOpenDay(date)} className="text-left text-sm font-medium underline-offset-4 hover:underline">
              {dateLabel(date, { weekday: "short" })}
              {date === today && <span className="ml-1 text-xs text-primary">Today</span>}
            </button>
            <p className="text-xs text-muted-foreground">
              {tasks.length ? `${minutesLabel(day!.planned_minutes)} of ${minutesLabel(day!.capacity_minutes)}` : "Nothing planned"}
            </p>
            {tasks.map((t) => (
              <div key={t.id} className="group relative">
                <button type="button" aria-describedby={`tip-${t.id}`} onClick={() => onOpenDay(date)} className="block w-full text-left focus-visible:outline-2">
                  <Chip task={t} colours={colours} />
                </button>
                <HoverCard id={`tip-${t.id}`} col={col} row={0}>
                  <TaskDetail task={t} />
                </HoverCard>
              </div>
            ))}
          </section>
        );
      })}
    </div>
  );
}

function DayView({ date, days, onChanged }: { date: string; days: Map<string, Day>; onChanged: (task: Task) => void }) {
  const day = days.get(date);
  if (!day || day.tasks.length === 0)
    return <p className="rounded-lg border p-4 text-muted-foreground">Nothing planned for {dateLabel(date, { weekday: "long" })}.</p>;
  return (
    <div className="flex flex-col gap-2">
      <p className="text-sm text-muted-foreground">
        {minutesLabel(day.planned_minutes)} of {minutesLabel(day.capacity_minutes)} available
        {day.note ? ` · ${day.note}` : ""}
      </p>
      {day.tasks.map((t) => (
        <TaskCard key={t.id} task={t} onChanged={onChanged} />
      ))}
    </div>
  );
}

// --- Calendar --------------------------------------------------------------------------------

/** The study plan as a month / week / day calendar. Hover or focus a day (or task) for details. */
export function PlanCalendar({ plan, onChanged }: { plan: Plan; onChanged: (task: Task) => void }) {
  const today = todayIso();
  const [view, setView] = useState<View>("month");
  const [anchor, setAnchor] = useState(today >= plan.start_date && today <= plan.end_date ? today : plan.start_date);

  const days = useMemo(() => new Map(plan.days.map((d) => [d.date, d])), [plan.days]);
  const colours = useMemo(() => {
    const names = [...new Set(plan.days.flatMap((d) => d.tasks.map((t) => t.subject_name)).filter(Boolean))].sort() as string[];
    return new Map(names.map((n, i) => [n, SUBJECT_COLOURS[i % SUBJECT_COLOURS.length]]));
  }, [plan.days]);

  function step(direction: -1 | 1) {
    setAnchor((a) => (view === "month" ? monthStart(a, direction) : addDays(a, direction * (view === "week" ? 7 : 1))));
  }
  const title =
    view === "month"
      ? dateLabel(anchor, { weekday: undefined, day: undefined, month: "long", year: "numeric" })
      : view === "week"
        ? `${dateLabel(mondayOf(anchor), { weekday: undefined })} – ${dateLabel(addDays(mondayOf(anchor), 6), { weekday: undefined, year: "numeric" })}`
        : dateLabel(anchor, { weekday: "long", year: "numeric" });

  return (
    <div className="flex flex-col gap-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-1.5">
          <Button variant="outline" size="icon-sm" aria-label={`Previous ${view}`} onClick={() => step(-1)}>
            <ChevronLeftIcon />
          </Button>
          <Button variant="outline" size="icon-sm" aria-label={`Next ${view}`} onClick={() => step(1)}>
            <ChevronRightIcon />
          </Button>
          <Button variant="outline" size="sm" onClick={() => setAnchor(today)}>
            Today
          </Button>
          <h2 className="ml-2 text-lg font-semibold" aria-live="polite">
            {title}
          </h2>
        </div>
        <div role="group" aria-label="Calendar view" className="flex rounded-lg border p-0.5">
          {VIEWS.map((v) => (
            <Button key={v.id} size="sm" variant={view === v.id ? "default" : "ghost"} aria-pressed={view === v.id} onClick={() => setView(v.id)}>
              {v.label}
            </Button>
          ))}
        </div>
      </div>

      {colours.size > 0 && (
        <ul aria-label="Subjects" className="flex flex-wrap gap-3 text-xs text-muted-foreground">
          {[...colours].map(([name, colour]) => (
            <li key={name} className="flex items-center gap-1.5">
              <span aria-hidden className="inline-block h-3 w-1 rounded-sm" style={{ background: colour }} />
              {name}
            </li>
          ))}
        </ul>
      )}

      {view === "month" && (
        <MonthView
          anchor={anchor}
          days={days}
          colours={colours}
          onOpenDay={(d) => {
            setAnchor(d);
            setView("day");
          }}
        />
      )}
      {view === "week" && (
        <WeekView
          anchor={anchor}
          days={days}
          colours={colours}
          onOpenDay={(d) => {
            setAnchor(d);
            setView("day");
          }}
        />
      )}
      {view === "day" && <DayView date={anchor} days={days} onChanged={onChanged} />}
      <p className="text-xs text-muted-foreground">
        Hover or tab to a day for the details of each task. Select a day to open it and mark tasks done, move or skip them.
      </p>
    </div>
  );
}
