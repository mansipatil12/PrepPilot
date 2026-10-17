"use client";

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

import { axis, ChartFrame, SERIES, Table, tooltipStyle, useChartAnimation } from "@/components/charts";
import type { Schemas } from "@/lib/api/client";
import { featureLabel } from "@/lib/ml";

type ModelEntry = Schemas["ModelEntry"];

const METRICS = [
  { key: "f1", label: "F1" },
  { key: "accuracy", label: "Accuracy" },
  { key: "precision", label: "Precision" },
  { key: "recall", label: "Recall" },
] as const;

const BASELINE_COLOR = "var(--viz-neutral)";

/**
 * Fixed colour per model, by order in the report (never by rank): the baseline is always the
 * neutral grey, trained models take the categorical series in order.
 */
export function modelColors(models: ModelEntry[]): Record<string, string> {
  const colors: Record<string, string> = {};
  let next = 0;
  for (const m of models) {
    if (m.kind === "baseline") colors[m.id] = BASELINE_COLOR;
    else if (next < SERIES.length) colors[m.id] = SERIES[next++];
  }
  return colors;
}

const legendStyle = { fontSize: 13, color: "var(--foreground)" };
const score = (v: unknown) => Number(v).toFixed(2);

export function MetricComparisonChart({ models }: { models: ModelEntry[] }) {
  const animate = useChartAnimation();
  const colors = modelColors(models);
  const charted = models.filter((m) => colors[m.id]);
  const rows = METRICS.map((metric) => ({
    metric: metric.label,
    ...Object.fromEntries(models.map((m) => [m.id, m.metrics[metric.key]])),
  }));

  return (
    <ChartFrame
      title="How each model scores on the test students"
      description="Higher is better on every metric. The grey bar is our rule-based formula, the baseline to beat."
      height={260}
      table={
        <Table
          head={["Model", ...METRICS.map((m) => m.label)]}
          rows={models.map((m) => [
            m.kind === "baseline" ? `${m.name} (baseline)` : m.name,
            ...METRICS.map((metric) => score(m.metrics[metric.key])),
          ])}
        />
      }
    >
      <ResponsiveContainer>
        <BarChart data={rows} barGap={2} margin={{ top: 8, right: 8, bottom: 0, left: -8 }}>
          <CartesianGrid vertical={false} stroke="var(--viz-grid)" />
          <XAxis dataKey="metric" {...axis} />
          <YAxis domain={[0, 1]} tickFormatter={score} {...axis} width={44} />
          <Tooltip {...tooltipStyle} cursor={{ fill: "var(--muted)" }} formatter={(v, name) => [score(v), name]} />
          <Legend iconType="circle" wrapperStyle={legendStyle} />
          {charted.map((m) => (
            <Bar
              isAnimationActive={animate}
              key={m.id}
              dataKey={m.id}
              name={m.kind === "baseline" ? `${m.name} (baseline)` : m.name}
              fill={colors[m.id]}
              stroke={m.kind === "baseline" ? "var(--viz-axis)" : undefined}
              strokeDasharray={m.kind === "baseline" ? "3 2" : undefined}
              radius={[4, 4, 0, 0]}
              maxBarSize={22}
            />
          ))}
        </BarChart>
      </ResponsiveContainer>
    </ChartFrame>
  );
}

export function FeatureImportanceChart({ model }: { model: ModelEntry }) {
  const animate = useChartAnimation();
  const data = [...(model.feature_importance ?? [])]
    .sort((a, b) => Math.abs(b.value) - Math.abs(a.value))
    .map((f) => ({ label: featureLabel(f.feature), value: f.value }));
  const max = Math.max(...data.map((d) => Math.abs(d.value)), 0);

  return (
    <ChartFrame
      title={`What ${model.name} pays most attention to`}
      description="Feature importance: how much each input changes the prediction. Longer bar, bigger influence."
      height={Math.max(120, data.length * 32 + 24)}
      table={<Table head={["Feature", "Importance"]} rows={data.map((d) => [d.label, d.value.toFixed(3)])} />}
    >
      <ResponsiveContainer>
        <BarChart data={data} layout="vertical" margin={{ top: 0, right: 16, bottom: 0, left: 8 }}>
          <CartesianGrid horizontal={false} stroke="var(--viz-grid)" />
          <XAxis type="number" domain={[0, max || 1]} tickFormatter={(v) => Number(v).toFixed(2)} {...axis} />
          <YAxis type="category" dataKey="label" width={170} {...axis} />
          <Tooltip {...tooltipStyle} cursor={{ fill: "var(--muted)" }} formatter={(v) => [Number(v).toFixed(3), "Importance"]} />
          <Bar isAnimationActive={animate} dataKey="value" name="Importance" fill={SERIES[0]} radius={[0, 4, 4, 0]} maxBarSize={18} />
        </BarChart>
      </ResponsiveContainer>
    </ChartFrame>
  );
}

export function LearningCurveChart({ model }: { model: ModelEntry }) {
  const animate = useChartAnimation();
  const data = model.learning_curve ?? [];
  return (
    <ChartFrame
      title="Learning curve"
      description="F1 on the data it trained on vs students it hasn't seen, as the training set grows. A big gap means overfitting."
      table={
        <Table
          head={["Training rows", "Train F1", "Validation F1"]}
          rows={data.map((d) => [d.train_size.toLocaleString(), score(d.train_f1), score(d.val_f1)])}
        />
      }
    >
      <ResponsiveContainer>
        <LineChart data={data} margin={{ top: 8, right: 16, bottom: 0, left: -8 }}>
          <CartesianGrid vertical={false} stroke="var(--viz-grid)" />
          <XAxis dataKey="train_size" tickFormatter={(v) => Number(v).toLocaleString()} padding={{ left: 12, right: 28 }} {...axis} />
          <YAxis domain={[0, 1]} ticks={[0, 0.25, 0.5, 0.75, 1]} tickFormatter={score} {...axis} width={44} />
          <Tooltip
            {...tooltipStyle}
            cursor={{ stroke: "var(--viz-axis)", strokeDasharray: "3 3" }}
            labelFormatter={(v) => `${Number(v).toLocaleString()} training rows`}
            formatter={(v, name) => [score(v), name]}
          />
          <Legend iconType="circle" wrapperStyle={legendStyle} />
          {(["train_f1", "val_f1"] as const).map((key, i) => (
            <Line
              isAnimationActive={animate}
              key={key}
              type="monotone"
              dataKey={key}
              name={key === "train_f1" ? "Training F1" : "Validation F1"}
              stroke={SERIES[i]}
              strokeWidth={2}
              dot={{ r: 4, strokeWidth: 2, stroke: "var(--viz-surface)", fill: SERIES[i] }}
              activeDot={{ r: 5 }}
            />
          ))}
        </LineChart>
      </ResponsiveContainer>
    </ChartFrame>
  );
}

