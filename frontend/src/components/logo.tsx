import { cn } from "@/lib/utils";

/** The PrepPilot mark: a paper plane (a pilot's heading) on a pen-blue tile. Matches `src/app/icon.svg`. */
export function LogoMark({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 64 64" aria-hidden className={cn("size-7 shrink-0", className)}>
      <rect width="64" height="64" rx="15" className="fill-primary" />
      <path d="M13 30 L51 13 L37 52 L31 36 Z" className="fill-primary-foreground" />
      <path d="M31 36 L51 13" className="stroke-primary" strokeWidth="2.6" strokeLinecap="round" fill="none" />
    </svg>
  );
}

/** Mark plus the name, for headers. */
export function Logo({ className }: { className?: string }) {
  return (
    <span className={cn("inline-flex items-center gap-2", className)}>
      <LogoMark />
      <span>
        Prep<span className="text-pen">Pilot</span>
      </span>
    </span>
  );
}
