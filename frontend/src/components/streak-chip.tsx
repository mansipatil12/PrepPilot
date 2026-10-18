"use client";

import { Popover } from "@base-ui/react/popover";
import { ChevronLeftIcon, ChevronRightIcon, FlameIcon } from "lucide-react";
import { useState } from "react";

import { Button } from "@/components/ui/button";
import type { Schemas } from "@/lib/api/client";
import { addDays, mondayOf, monthStart, parse } from "@/lib/dates";
import { dateLabel, todayIso } from "@/lib/format";
import { queries, useQuery } from "@/lib/queries";
import { cn } from "@/lib/utils";

const SHORT_WEEKDAYS = ["M", "T", "W", "T", "F", "S", "S"];

type Streak = Schemas["StreakOut"];

/** A small always-visible streak counter. Opens a month calendar with a flame on each day studied. */
export function StreakChip({ className }: { className?: string }) {
  const streak = useQuery(queries.streak);
  // Nothing to show until it loads in the browser (or if it can't). This also keeps the current
  // date out of the server prerender.
  if (!streak.data) return null;
  return <StreakPopover data={streak.data} className={className} />;
}

function StreakPopover({ data, className }: { data: Streak; className?: string }) {
  const [month, setMonth] = useState(() => monthStart(todayIso()));
  const studied = new Set(data.days);
  const today = todayIso();
  const lit = data.studied_today; // flame is bright once you've studied today
  const first = parse(month);
  const gridStart = mondayOf(month);
  const rows = Math.ceil(((first.getTime() - parse(gridStart).getTime()) / 864e5 + new Date(first.getFullYear(), first.getMonth() + 1, 0).getDate()) / 7);

  return (
    <Popover.Root onOpenChange={(open) => open && setMonth(monthStart(todayIso()))}>
      <Popover.Trigger
        aria-label={`Study streak: ${data.current_streak} day${data.current_streak === 1 ? "" : "s"}. Open calendar`}
        className={cn(
          "inline-flex h-8 items-center gap-1 rounded-full border bg-paper px-2.5 text-sm font-medium tabular-nums shadow-sm outline-none hover:bg-muted focus-visible:ring-3 focus-visible:ring-ring/50",
          className,
        )}
      >
        <FlameIcon aria-hidden className={cn("size-4", lit ? "fill-orange-500 text-orange-500" : "text-muted-foreground")} />
        {data.current_streak}
      </Popover.Trigger>
      <Popover.Portal>
        <Popover.Positioner sideOffset={8} align="end" className="z-50">
          <Popover.Popup className="w-72 max-w-[92vw] rounded-lg border bg-popover p-3 text-popover-foreground shadow-lg outline-none">
            <Popover.Title className="flex items-center gap-1.5 font-heading text-base font-semibold">
              <FlameIcon aria-hidden className="size-4 fill-orange-500 text-orange-500" />
              {data.current_streak}-day streak
            </Popover.Title>
            <Popover.Description className="text-xs text-muted-foreground">
              Longest: {data.longest_streak} day{data.longest_streak === 1 ? "" : "s"}.{" "}
              {lit ? "You've studied today." : data.current_streak > 0 ? "Study today to keep it going." : "Study today to start one."}
            </Popover.Description>

            <div className="mt-3 flex items-center justify-between">
              <Button variant="ghost" size="icon-sm" aria-label="Previous month" onClick={() => setMonth(monthStart(month, -1))}>
                <ChevronLeftIcon />
              </Button>
              <p className="text-sm font-medium" aria-live="polite">
                {dateLabel(month, { weekday: undefined, day: undefined, month: "long", year: "numeric" })}
              </p>
              <Button variant="ghost" size="icon-sm" aria-label="Next month" onClick={() => setMonth(monthStart(month, 1))}>
                <ChevronRightIcon />
              </Button>
            </div>

            <div role="grid" aria-label="Days you studied" className="mt-1">
              <div role="row" className="grid grid-cols-7 text-center text-xs text-muted-foreground">
                {SHORT_WEEKDAYS.map((d, i) => (
                  <div key={i} role="columnheader" className="py-1">
                    {d}
                  </div>
                ))}
              </div>
              <div className="grid grid-cols-7 gap-y-1">
                {Array.from({ length: rows * 7 }, (_, i) => {
                  const date = addDays(gridStart, i);
                  const inMonth = parse(date).getMonth() === first.getMonth();
                  const done = studied.has(date);
                  return (
                    <div
                      key={date}
                      role="gridcell"
                      aria-label={`${dateLabel(date, { weekday: undefined })}${done ? ": studied" : ""}${date === today ? " (today)" : ""}`}
                      className={cn(
                        "flex h-9 flex-col items-center justify-center rounded-md text-xs",
                        !inMonth && "text-muted-foreground/50",
                        date === today && "ring-1 ring-primary",
                      )}
                    >
                      {done ? (
                        <FlameIcon aria-hidden className="size-4 fill-orange-500 text-orange-500" />
                      ) : (
                        <span className="h-4" aria-hidden />
                      )}
                      <span className={cn("leading-none", done && "font-semibold")}>{parse(date).getDate()}</span>
                    </div>
                  );
                })}
              </div>
            </div>
            <p className="mt-2 text-xs text-muted-foreground">
              A day counts when you complete a task, answer quiz questions, do a revision recall or finish a lesson.
            </p>
          </Popover.Popup>
        </Popover.Positioner>
      </Popover.Portal>
    </Popover.Root>
  );
}
