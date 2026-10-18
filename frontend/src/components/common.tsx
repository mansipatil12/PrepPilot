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
  level = 1,
}: {
  title: string;
  description?: ReactNode;
  actions?: ReactNode;
  /** 2 when the page is a section of another page (a dashboard tab). */
  level?: 1 | 2;
}) {
  const Heading = level === 1 ? "h1" : "h2";
  return (
    <div className="mb-6 flex flex-wrap items-end justify-between gap-4">
      <div className="min-w-0">
        <Heading className={level === 1 ? "text-[1.75rem] font-semibold tracking-tight text-ink" : "text-xl font-semibold tracking-tight text-ink"}>
          {title}
        </Heading>
        {description && <p className="prose-measure mt-1 text-pencil">{description}</p>}
      </div>
      {actions && <div className="flex flex-wrap gap-2">{actions}</div>}
    </div>
  );
}

/** A card-shaped placeholder: a title line, a description line and a few content lines. */
export function SkeletonCard({ lines = 2, className }: { lines?: number; className?: string }) {
  return (
    <div className={cn("flex flex-col gap-3 rounded-lg border border-rule bg-sheet p-4", className)} aria-hidden>
      <Skeleton className="h-5 w-2/5" />
      <Skeleton className="h-4 w-3/5" />
      {Array.from({ length: lines }, (_, i) => (
        <Skeleton key={i} className="h-9 w-full" />
      ))}
    </div>
  );
}

export function LoadingBlock({ rows = 3 }: { rows?: number }) {
  return (
    <div className="flex flex-col gap-4" aria-busy="true">
      <span className="sr-only">Loading…</span>
      {Array.from({ length: rows }, (_, i) => (
        <SkeletonCard key={i} lines={i === 0 ? 2 : 1} />
      ))}
    </div>
  );
}

/**
 * Loading state for a page whose title is known up front: the real header appears at once and
 * only the data area is a skeleton, so nothing jumps when the data arrives.
 */
export function PageSkeleton({ title, description, rows = 3 }: { title: string; description?: ReactNode; rows?: number }) {
  return (
    <div>
      <PageHeader title={title} description={description} />
      <LoadingBlock rows={rows} />
    </div>
  );
}

/** Nothing here yet: say what this area is for and offer the one next step. */
export function EmptyState({
  title,
  children,
  action,
  className,
}: {
  title: string;
  children?: ReactNode;
  action?: ReactNode;
  className?: string;
}) {
  return (
    <div className={cn("flex flex-col items-start gap-3 rounded-lg border border-dashed border-input bg-sheet p-5", className)}>
      <div>
        <h2 className="text-lg font-semibold">{title}</h2>
        {children && <div className="prose-measure mt-1 text-sm text-pencil">{children}</div>}
      </div>
      {action}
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
  weak: "bg-bad-bg text-bad",
  developing: "bg-warn-bg text-warn",
  strong: "bg-good-bg text-good",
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
