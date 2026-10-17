"use client";

import Link from "next/link";

import { Badge } from "@/components/ui/badge";
import { buttonVariants } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { api, type Schemas } from "@/lib/api/client";
import { daysLeftLabel, percent } from "@/lib/format";
import { useResource } from "@/lib/use-resource";
import { cn } from "@/lib/utils";

type Overview = Schemas["ReadinessOverviewOut"];

const RISK_STYLE: Record<string, string> = {
  low: "border-emerald-300",
  medium: "border-amber-300",
  high: "border-red-400",
};

const RISK_LABEL: Record<string, string> = {
  low: "Low preparation risk",
  medium: "Some preparation risk",
  high: "High preparation risk",
};

function Measure({ label, value, hint }: { label: string; value: number | null | undefined; hint: string }) {
  return (
    <div className="flex flex-col gap-1">
      <div className="flex justify-between text-sm">
        <span title={hint}>{label}</span>
        <span className="tabular-nums">{percent(value)}</span>
      </div>
      <div className="h-2 rounded-full bg-muted" aria-hidden>
        <div className="h-2 rounded-full bg-[var(--viz-series-1)]" style={{ width: `${Math.round((value ?? 0) * 100)}%` }} />
      </div>
    </div>
  );
}

/** Coverage, mastery and readiness per subject — three separate measures (SPEC §22). */
export function ReadinessPanel({ showRiskCard = true }: { showRiskCard?: boolean }) {
  const data = useResource(() => api.GET("/readiness"));
  if (!data.data) return null;
  const { subjects, risk, note } = data.data as Overview;

  return (
    <div className="flex flex-col gap-4">
      {showRiskCard && risk.level !== "low" && (
        <Card className={cn("border-2", RISK_STYLE[risk.level])} role="status">
          <CardHeader>
            <CardTitle>
              <h2>{RISK_LABEL[risk.level]}</h2>
            </CardTitle>
            <CardDescription>Based on these signals:</CardDescription>
          </CardHeader>
          <CardContent className="flex flex-col gap-3 text-sm">
            <ul className="list-disc pl-5">
              {risk.signals.map((s) => (
                <li key={`${s.key}-${s.subject_id ?? ""}`}>{s.message}</li>
              ))}
            </ul>
            {risk.recovery_recommended && (
              <div>
                <Link href="/rescue" className={buttonVariants({ size: "sm" })}>
                  See recovery options
                </Link>
              </div>
            )}
          </CardContent>
        </Card>
      )}
      <Card>
        <CardHeader>
          <CardTitle>
            <h2>Exam readiness</h2>
          </CardTitle>
          <CardDescription>{note}</CardDescription>
        </CardHeader>
        <CardContent className="grid gap-6 md:grid-cols-2 xl:grid-cols-3">
          {subjects.map((s) => (
            <section key={s.subject_id} aria-labelledby={`ready-${s.subject_id}`} className="flex flex-col gap-2">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h3 id={`ready-${s.subject_id}`} className="font-medium">
                  {s.subject_name}
                </h3>
                <div className="flex gap-1">
                  {s.days_to_exam != null && <Badge variant="outline">{daysLeftLabel(s.days_to_exam)}</Badge>}
                  {s.provisional && <Badge variant="secondary">Provisional</Badge>}
                </div>
              </div>
              <Measure label="Syllabus covered" value={s.coverage} hint="Share of topics (by weightage) you've finished learning" />
              <Measure label="Mastery of assessed topics" value={s.mastery} hint="Average assessed mastery, only where you've been tested" />
              <Measure label="Demonstrated readiness" value={s.readiness} hint="Share of the whole syllabus you've demonstrated" />
              <details className="text-xs text-muted-foreground">
                <summary className="cursor-pointer">Evidence and limits</summary>
                <ul className="mt-1 list-disc pl-4">
                  {s.evidence.map((e) => (
                    <li key={e}>{e}</li>
                  ))}
                  {s.limitations.map((e) => (
                    <li key={e}>{e}</li>
                  ))}
                </ul>
              </details>
            </section>
          ))}
        </CardContent>
      </Card>
    </div>
  );
}
