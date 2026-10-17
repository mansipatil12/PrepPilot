import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { minutesLabel } from "@/lib/format";

type Change = {
  topic_id: string;
  topic_name: string;
  before_minutes: number;
  after_minutes: number;
  reason: string;
};

const TRIGGER_LABELS: Record<string, string> = {
  assessment_submitted: "after your latest results",
  task_skipped: "after you skipped a task",
  missed_tasks: "to fit in tasks you missed",
  availability_changed: "after your availability changed",
};

/** "What changed and why" for an adapted plan version (SPEC §6, §9). */
export function PlanChanges({
  trigger,
  summary,
  details,
}: {
  trigger?: string | null;
  summary?: string | null;
  details: Change[];
}) {
  if (!summary) return null;
  return (
    <Card className="border-primary/40" role="status">
      <CardHeader>
        <CardTitle>
          <h2>Your plan was updated{trigger && TRIGGER_LABELS[trigger] ? ` ${TRIGGER_LABELS[trigger]}` : ""}</h2>
        </CardTitle>
        <CardDescription>{summary} Completed work and today&apos;s earlier tasks were kept.</CardDescription>
      </CardHeader>
      {details.length > 0 && (
        <CardContent>
          <ul className="flex flex-col gap-2 text-sm">
            {details.slice(0, 8).map((d) => {
              const delta = d.after_minutes - d.before_minutes;
              return (
                <li key={d.topic_id} className="flex flex-wrap items-baseline justify-between gap-x-4">
                  <span>
                    <span className="font-medium">{d.topic_name}</span>{" "}
                    <span className="text-muted-foreground">— {d.reason}</span>
                  </span>
                  <span className="tabular-nums">
                    {delta > 0 ? "+" : "−"}
                    {minutesLabel(Math.abs(delta))}
                  </span>
                </li>
              );
            })}
            {details.length > 8 && <li className="text-muted-foreground">…and {details.length - 8} more</li>}
          </ul>
        </CardContent>
      )}
    </Card>
  );
}
