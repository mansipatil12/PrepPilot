import { SkeletonCard } from "@/components/common";
import { Skeleton } from "@/components/ui/skeleton";

/** Same grid as the dashboard, so nothing shifts when the data arrives. */
export function DashboardSkeleton() {
  return (
    <div className="flex flex-col gap-6" aria-busy="true">
      <span className="sr-only" role="status">
        Loading your dashboard…
      </span>
      <Skeleton className="h-9 w-56" aria-hidden />
      <SkeletonCard lines={3} />
      <div className="grid gap-6 lg:grid-cols-3">
        <SkeletonCard lines={3} className="lg:col-span-2" />
        <SkeletonCard lines={2} />
      </div>
      <div className="grid gap-6 lg:grid-cols-2">
        <SkeletonCard lines={2} />
        <SkeletonCard lines={2} />
      </div>
    </div>
  );
}
