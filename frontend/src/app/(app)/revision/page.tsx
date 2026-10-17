"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { toast } from "sonner";

import { EmptyState, ErrorBlock, PageHeader, PageSkeleton } from "@/components/common";
import { Badge } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
import { api, errorCode, errorMessage, type Schemas } from "@/lib/api/client";
import { dateLabel, percent } from "@/lib/format";
import { useResource } from "@/lib/use-resource";

type Row = Schemas["RevisionOut"];

const RESULT_LABEL: Record<string, string> = { recalled: "Recalled", shaky: "Shaky", forgotten: "Forgotten" };

export default function RevisionPage() {
  const router = useRouter();
  const data = useResource(() => api.GET("/revision"));

  async function quiz(row: Row) {
    const { data: a, error } = await api.POST("/revision/{topic_id}/quiz", {
      params: { path: { topic_id: row.topic_id } },
    });
    if (error || !a) {
      if (errorCode(error) === "no_questions") {
        toast.message("This topic has no questions — use the self-check instead.");
      } else toast.error(errorMessage(error));
      return;
    }
    router.push(`/assessments/${a.id}`);
  }

  async function selfCheck(row: Row, recalled: boolean) {
    const { error } = await api.POST("/revision/{topic_id}/self-check", {
      params: { path: { topic_id: row.topic_id } },
      body: { recalled },
    });
    if (error) toast.error(errorMessage(error));
    else toast.success(recalled ? "Nice — next revision moved further out" : "It'll come back tomorrow");
    void data.reload();
  }

  if (data.loading && !data.data) return <PageSkeleton title="Spaced revision" />;
  if (data.error) return <ErrorBlock message={data.error} onRetry={data.reload} />;
  const rows = data.data ?? [];
  const due = rows.filter((r) => r.is_due);
  const later = rows.filter((r) => !r.is_due);

  const list = (items: Row[]) => (
    <ul className="divide-y rounded-lg border">
      {items.map((r) => (
        <li key={r.topic_id} className="flex flex-wrap items-center justify-between gap-3 p-3">
          <div className="min-w-0">
            <p className="font-medium">{r.topic_name}</p>
            <p className="text-sm text-muted-foreground">
              {r.is_due ? (r.overdue_days ? `Overdue by ${r.overdue_days} day${r.overdue_days > 1 ? "s" : ""}` : "Due today") : `Next: ${dateLabel(r.due_date)}`}
              {" · "}every ~{Math.round(r.interval_days)} day{Math.round(r.interval_days) === 1 ? "" : "s"}
              {r.last_result && ` · last: ${RESULT_LABEL[r.last_result]}`}
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            {r.forgetting_risk != null && (
              <Badge variant={r.forgetting_risk >= 0.5 ? "destructive" : "outline"} title="Estimated chance you've forgotten it">
                Forgetting risk {percent(r.forgetting_risk)}
              </Badge>
            )}
            <Button size="sm" onClick={() => quiz(r)}>
              Recall quiz
            </Button>
            <Button size="sm" variant="outline" onClick={() => selfCheck(r, true)}>
              I remembered
            </Button>
            <Button size="sm" variant="ghost" onClick={() => selfCheck(r, false)}>
              I forgot
            </Button>
          </div>
        </li>
      ))}
    </ul>
  );

  return (
    <div className="flex flex-col gap-6">
      <PageHeader
        title="Spaced revision"
        description="Topics come back for revision just as you're likely to start forgetting them — sooner if recall was hard, further apart when it was easy. A recall quiz counts toward mastery; a self-check only moves the date."
      />
      {rows.length === 0 && (
        <EmptyState
          title="Nothing to revise yet"
          action={
            <Link href="/assessments" className={buttonVariants({ size: "sm" })}>
              Take a diagnostic
            </Link>
          }
        >
          Topics join revision once you finish them or score at least “developing” in a quiz.
        </EmptyState>
      )}
      {due.length > 0 && (
        <section aria-labelledby="due-heading" className="flex flex-col gap-2">
          <h2 id="due-heading" className="text-lg font-semibold">Due now</h2>
          {list(due)}
        </section>
      )}
      {later.length > 0 && (
        <section aria-labelledby="later-heading" className="flex flex-col gap-2">
          <h2 id="later-heading" className="text-lg font-semibold">Coming up</h2>
          {list(later)}
        </section>
      )}
    </div>
  );
}
