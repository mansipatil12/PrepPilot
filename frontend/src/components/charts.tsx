"use client";

import { type ReactNode, useSyncExternalStore } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { dateLabel, minutesLabel, percent } from "@/lib/format";

/*
 * Chart conventions (see the dataviz guidance): one y-axis, thin marks, 2px lines, rounded bar
 * ends, recessive grid, a hover tooltip on every chart, a legend whenever there are ≥ 2 series,
 * and a table view so no value is only readable from colour or position.
 */

const REDUCED_MOTION = "(prefers-reduced-motion: reduce)";

function subscribeToMotionPreference(onChange: () => void) {
  if (typeof window.matchMedia !== "function") return () => {};
  const query = window.matchMedia(REDUCED_MOTION);
  query.addEventListener("change", onChange);
  return () => query.removeEventListener("change", onChange);
}

/**
 * Whether charts may animate. Recharts animates in JavaScript, so the global CSS rule for
 * `prefers-reduced-motion` doesn't reach it; pass this to each series' `isAnimationActive`.
 */
export function useChartAnimation(): boolean {
  return useSyncExternalStore(
    subscribeToMotionPreference,
    () => typeof window.matchMedia !== "function" || !window.matchMedia(REDUCED_MOTION).matches,
    () => false,
  );
}

export const SERIES = ["var(--viz-series-1)", "var(--viz-series-2)", "var(--viz-series-3)"];
export const axis = { stroke: "var(--viz-axis)", fontSize: 12, tickLine: false, axisLine: false };
export const tooltipStyle = {
  contentStyle: {
    background: "var(--popover)",
    color: "var(--popover-foreground)",
    border: "1px solid var(--border)",
    borderRadius: 8,
    fontSize: 13,
  },
  labelStyle: { color: "var(--popover-foreground)", fontWeight: 500 },
};
const shortDate = (iso: string) => dateLabel(iso, { weekday: undefined });

export function ChartFrame({
  title,
  description,
  table,
  children,
  height = 224,
}: {
  title: string;
  description?: string;
  table: ReactNode;
  children: ReactNode;
  /** Plot height in pixels. */
  height?: number;
}) {
  return (
    <figure className="flex flex-col gap-2">
      <figcaption>
        <h3 className="font-medium">{title}</h3>
        {description && <p className="text-sm text-muted-foreground">{description}</p>}
      </figcaption>
      <div className="w-full" style={{ height }} role="img" aria-label={`${title} chart. A data table follows.`}>
        {children}
      </div>
      <details className="text-sm">
        <summary className="cursor-pointer text-muted-foreground hover:text-foreground">Show as table</summary>
        <div className="mt-2 max-h-60 overflow-auto">{table}</div>
      </details>
    </figure>
  );
}

export function Table({ head, rows }: { head: string[]; rows: (string | number)[][] }) {
  return (
    <table className="w-full text-left">
      <thead className="text-muted-foreground">
        <tr>
          {head.map((h) => (
            <th key={h} className="py-1 pr-4 font-normal">
              {h}
            </th>
          ))}
        </tr>
      </thead>
      <tbody className="divide-y">
        {rows.map((r, i) => (
          <tr key={i}>
            {r.map((c, j) => (
              <td key={j} className="py-1 pr-4">
                {c}
              </td>
            ))}
          </tr>
        ))}
      </tbody>
    </table>
  );
}

export function StudyTimeChart({
  data,
}: {
  data: { date: string; planned_minutes: number; completed_minutes: number }[];
}) {
  const animate = useChartAnimation();
  return (
    <ChartFrame
      title="Planned vs completed study time"
      description="Minutes per day. Planned includes tasks you skipped or missed."
      table={
        <Table
          head={["Date", "Planned", "Completed"]}
          rows={data.map((d) => [dateLabel(d.date), minutesLabel(d.planned_minutes), minutesLabel(d.completed_minutes)])}
        />
      }
    >
      <ResponsiveContainer>
        <BarChart data={data} barGap={2} margin={{ top: 8, right: 8, bottom: 0, left: -8 }}>
          <CartesianGrid vertical={false} stroke="var(--viz-grid)" />
          <XAxis dataKey="date" tickFormatter={shortDate} {...axis} minTickGap={24} />
          <YAxis {...axis} width={44} />
          <Tooltip
            {...tooltipStyle}
            cursor={{ fill: "var(--muted)" }}
            labelFormatter={(v) => dateLabel(String(v))}
            formatter={(v, name) => [minutesLabel(Number(v)), name]}
          />
          <Legend iconType="circle" wrapperStyle={{ fontSize: 13, color: "var(--foreground)" }} />
          <Bar isAnimationActive={animate} dataKey="planned_minutes" name="Planned" fill="var(--viz-neutral)" radius={[4, 4, 0, 0]} maxBarSize={14} />
          <Bar isAnimationActive={animate} dataKey="completed_minutes" name="Completed" fill={SERIES[0]} radius={[4, 4, 0, 0]} maxBarSize={14} />
        </BarChart>
      </ResponsiveContainer>
    </ChartFrame>
  );
}

export function ScoreTrendChart({ data }: { data: { date: string; title: string; score: number }[] }) {
  const animate = useChartAnimation();
  return (
    <ChartFrame
      title="Quiz and diagnostic scores"
      table={<Table head={["Date", "Assessment", "Score"]} rows={data.map((d) => [dateLabel(d.date), d.title, percent(d.score)])} />}
    >
      <ResponsiveContainer>
        <LineChart data={data} margin={{ top: 8, right: 16, bottom: 0, left: -8 }}>
          <CartesianGrid vertical={false} stroke="var(--viz-grid)" />
          <XAxis dataKey="date" tickFormatter={shortDate} {...axis} minTickGap={24} />
          <YAxis domain={[0, 1]} tickFormatter={(v) => percent(Number(v))} {...axis} width={44} />
          <Tooltip
            {...tooltipStyle}
            cursor={{ stroke: "var(--viz-axis)", strokeDasharray: "3 3" }}
            labelFormatter={(_, payload) => {
              const p = payload?.[0]?.payload as { title?: string; date?: string } | undefined;
              return p ? `${p.title} · ${dateLabel(p.date ?? "")}` : "";
            }}
            formatter={(v) => [percent(Number(v)), "Score"]}
          />
          <Line isAnimationActive={animate} type="monotone" dataKey="score" name="Score" stroke={SERIES[0]} strokeWidth={2} dot={{ r: 4, strokeWidth: 2, stroke: "var(--viz-surface)" }} activeDot={{ r: 5 }} />
        </LineChart>
      </ResponsiveContainer>
    </ChartFrame>
  );
}

export function MasteryTrendChart({ data }: { data: { date: string; subjects: Record<string, number> }[] }) {
  const animate = useChartAnimation();
  // Fixed colour per subject, by first appearance (never by rank). Max 3 series; more → table.
  const subjects: string[] = [];
  for (const point of data) for (const s of Object.keys(point.subjects)) if (!subjects.includes(s)) subjects.push(s);
  const shown = subjects.slice(0, SERIES.length);
  const rows = data.map((d) => ({ date: d.date, ...d.subjects }));

  return (
    <ChartFrame
      title="Average assessed mastery by subject"
      description={subjects.length > shown.length ? `Showing ${shown.join(", ")}; see the table for all subjects.` : undefined}
      table={
        <Table
          head={["Date", ...subjects]}
          rows={data.map((d) => [dateLabel(d.date), ...subjects.map((s) => percent(d.subjects[s]))])}
        />
      }
    >
      <ResponsiveContainer>
        <LineChart data={rows} margin={{ top: 8, right: 16, bottom: 0, left: -8 }}>
          <CartesianGrid vertical={false} stroke="var(--viz-grid)" />
          <XAxis dataKey="date" tickFormatter={shortDate} {...axis} minTickGap={24} />
          <YAxis domain={[0, 1]} tickFormatter={(v) => percent(Number(v))} {...axis} width={44} />
          <Tooltip
            {...tooltipStyle}
            cursor={{ stroke: "var(--viz-axis)", strokeDasharray: "3 3" }}
            labelFormatter={(v) => dateLabel(String(v))}
            formatter={(v, name) => [percent(Number(v)), name]}
          />
          {shown.length > 1 && <Legend iconType="circle" wrapperStyle={{ fontSize: 13, color: "var(--foreground)" }} />}
          {shown.map((s, i) => (
            <Line
              isAnimationActive={animate}
              key={s}
              type="monotone"
              dataKey={s}
              name={s}
              stroke={SERIES[i]}
              strokeWidth={2}
              connectNulls
              dot={{ r: 4, strokeWidth: 2, stroke: "var(--viz-surface)", fill: SERIES[i] }}
              activeDot={{ r: 5 }}
            />
          ))}
        </LineChart>
      </ResponsiveContainer>
    </ChartFrame>
  );
}
