import { Skeleton } from "@/components/ui/skeleton";

/**
 * Stands in for a chart while its code (recharts, the heaviest dependency) loads. Same shape as
 * `ChartFrame`: title, description, plot area and the "Show as table" toggle, so nothing shifts.
 */
export function ChartPlaceholder({ height = 224 }: { height?: number }) {
  return (
    <div className="flex flex-col gap-2" aria-hidden data-testid="chart-placeholder">
      <Skeleton className="h-5 w-1/2" />
      <Skeleton className="h-4 w-3/4" />
      <Skeleton className="w-full" style={{ height }} />
      <Skeleton className="h-4 w-28" />
    </div>
  );
}
