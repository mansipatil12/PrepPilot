import type { ReactNode } from "react";

import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Skeleton } from "@/components/ui/skeleton";
import { percent } from "@/lib/format";
import { cn } from "@/lib/utils";

export function PageHeader({
  title,
  description,
  actions,
}: {
  title: string;
  description?: ReactNode;
  actions?: ReactNode;
}) {
  return (
    <div className="mb-6 flex flex-wrap items-end justify-between gap-4">
      <div className="min-w-0">
        <h1 className="text-2xl font-semibold tracking-tight">{title}</h1>
        {description && <p className="mt-1 text-muted-foreground">{description}</p>}
      </div>
      {actions && <div className="flex flex-wrap gap-2">{actions}</div>}
    </div>
  );
}

export function LoadingBlock({ rows = 3 }: { rows?: number }) {
  return (
    <div className="flex flex-col gap-3" aria-busy="true" aria-label="Loading">
      {Array.from({ length: rows }, (_, i) => (
        <Skeleton key={i} className="h-16 w-full" />
      ))}
    </div>
  );
}

export function ErrorBlock({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <Alert variant="destructive" role="alert">
      <AlertTitle>Couldn&apos;t load this</AlertTitle>
      <AlertDescription>
        {message}{" "}
        {onRetry && (
          <button type="button" className="underline underline-offset-4" onClick={onRetry}>
            Try again
          </button>
        )}
      </AlertDescription>
    </Alert>
  );
}

const BAND_STYLES: Record<string, string> = {
  not_assessed: "bg-muted text-muted-foreground",
  weak: "bg-red-100 text-red-900 dark:bg-red-950 dark:text-red-200",
  developing: "bg-amber-100 text-amber-900 dark:bg-amber-950 dark:text-amber-200",
  strong: "bg-emerald-100 text-emerald-900 dark:bg-emerald-950 dark:text-emerald-200",
};

const BAND_LABELS: Record<string, string> = {
  not_assessed: "Not assessed",
  weak: "Weak",
  developing: "Developing",
  strong: "Strong",
};

/** Assessed mastery. Always labelled as provisional when evidence is thin (SPEC §16). */
export function MasteryBadge({
  band,
  value,
  provisional,
}: {
  band: string;
  value?: number | null;
  provisional?: boolean;
}) {
  const label =
    band === "not_assessed" ? BAND_LABELS[band] : `${BAND_LABELS[band] ?? band} · ${percent(value)}`;
  return (
    <Badge
      className={cn(BAND_STYLES[band])}
      title={provisional && band !== "not_assessed" ? "Based on only a few answers" : undefined}
    >
      {label}
      {provisional && band !== "not_assessed" && <span className="font-normal">(provisional)</span>}
    </Badge>
  );
}

const PRIORITY_STYLES: Record<string, string> = {
  high: "bg-primary text-primary-foreground",
  medium: "bg-secondary text-secondary-foreground",
  low: "border-border text-muted-foreground",
};

export function PriorityBadge({ level }: { level: string }) {
  return (
    <Badge variant="outline" className={cn(PRIORITY_STYLES[level])}>
      {level} priority
    </Badge>
  );
}

export function SelfRating({ value }: { value: number | null | undefined }) {
  if (value == null) return <span className="text-muted-foreground">—</span>;
  return (
    <span aria-label={`Self-rated ${value} out of 5`} title="Your own rating">
      {value}/5
    </span>
  );
}
