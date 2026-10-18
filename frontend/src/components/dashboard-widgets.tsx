import type { LucideIcon } from "lucide-react";
import type { ReactNode } from "react";

import { percent } from "@/lib/format";
import { cn } from "@/lib/utils";

/** A circular gauge for a 0–1 share. One hue; the number is always written out in the middle. */
export function Ring({
  value,
  label,
  size = 84,
  stroke = 9,
  className,
}: {
  value: number | null | undefined;
  label: string;
  size?: number;
  stroke?: number;
  className?: string;
}) {
  const r = (size - stroke) / 2;
  const c = 2 * Math.PI * r;
  const v = Math.min(1, Math.max(0, value ?? 0));
  return (
    <div
      role="img"
      aria-label={`${label}: ${value == null ? "not available yet" : percent(value)}`}
      className={cn("relative shrink-0", className)}
      style={{ width: size, height: size }}
    >
      <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`} className="-rotate-90" aria-hidden>
        <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke="var(--viz-grid)" strokeWidth={stroke} />
        {value != null && v > 0 && (
          <circle
            cx={size / 2}
            cy={size / 2}
            r={r}
            fill="none"
            stroke="var(--viz-series-1)"
            strokeWidth={stroke}
            strokeLinecap="round"
            strokeDasharray={`${c * v} ${c}`}
          />
        )}
      </svg>
      <span className="absolute inset-0 flex items-center justify-center text-lg font-semibold tabular-nums" aria-hidden>
        {value == null ? "—" : percent(value)}
      </span>
    </div>
  );
}

/** A headline number with a small icon, a hint line and an optional visual on the right. */
export function KpiCard({
  label,
  value,
  hint,
  Icon,
  iconClassName,
  visual,
  children,
}: {
  label: string;
  value?: ReactNode;
  hint?: ReactNode;
  Icon: LucideIcon;
  iconClassName?: string;
  visual?: ReactNode;
  children?: ReactNode;
}) {
  return (
    <div className="flex items-center justify-between gap-3 rounded-lg border border-rule bg-card p-4">
      <div className="min-w-0">
        <p className="flex items-center gap-1.5 text-sm text-muted-foreground">
          <Icon aria-hidden className={cn("size-4", iconClassName)} />
          {label}
        </p>
        {value != null && <p className="mt-1 text-3xl font-semibold tabular-nums leading-none">{value}</p>}
        {hint && <p className="mt-1.5 text-xs text-muted-foreground">{hint}</p>}
        {children}
      </div>
      {visual}
    </div>
  );
}

/** Horizontal bars for comparing a few magnitudes: one hue, value written at the end of each bar. */
export function BarList({ items, ariaLabel }: { items: { label: string; value: number; display: string }[]; ariaLabel: string }) {
  const max = Math.max(1, ...items.map((i) => i.value));
  return (
    <ul aria-label={ariaLabel} className="flex flex-col gap-2.5">
      {items.map((i) => (
        <li key={i.label} className="grid grid-cols-[6.5rem_1fr_5.5rem] items-center gap-2 text-sm">
          <span className="truncate" title={i.label}>
            {i.label}
          </span>
          <span className="h-2.5 rounded-full bg-muted" aria-hidden>
            <span className="block h-2.5 rounded-full bg-[var(--viz-series-1)]" style={{ width: `${Math.max(2, (i.value / max) * 100)}%` }} />
          </span>
          <span className="whitespace-nowrap text-right tabular-nums text-muted-foreground">{i.display}</span>
        </li>
      ))}
    </ul>
  );
}
