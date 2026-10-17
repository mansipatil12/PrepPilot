"use client";

import Link from "next/link";

import { EmptyState, ErrorBlock, LoadingBlock, PageHeader } from "@/components/common";
import { buttonVariants } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { api, type Schemas } from "@/lib/api/client";
import { percent } from "@/lib/format";
import { useResource } from "@/lib/use-resource";

type Graph = Schemas["GraphOut"];
type Node = Schemas["GraphNode"];

const W = 190;
const H = 58;
const GAP_X = 70;
const GAP_Y = 14;

const BAND_FILL: Record<string, string> = {
  not_assessed: "var(--muted)",
  weak: "color-mix(in oklch, #e34948 22%, var(--background))",
  developing: "color-mix(in oklch, #eda100 22%, var(--background))",
  strong: "color-mix(in oklch, #1baf7a 22%, var(--background))",
};
const BAND_TEXT: Record<string, string> = {
  not_assessed: "not assessed",
  weak: "weak",
  developing: "developing",
  strong: "strong",
};

function SubjectGraph({ nodes, edges }: { nodes: Node[]; edges: Graph["edges"] }) {
  // Columns by prerequisite depth, rows in syllabus order within each column.
  const columns = new Map<number, Node[]>();
  for (const n of nodes) columns.set(n.depth, [...(columns.get(n.depth) ?? []), n]);
  const pos = new Map<string, { x: number; y: number }>();
  for (const [depth, col] of columns) {
    col.forEach((n, i) => pos.set(n.id, { x: depth * (W + GAP_X), y: i * (H + GAP_Y) }));
  }
  const width = (Math.max(...columns.keys()) + 1) * (W + GAP_X) - GAP_X;
  const height = Math.max(...[...columns.values()].map((c) => c.length)) * (H + GAP_Y) - GAP_Y;
  const ids = new Set(nodes.map((n) => n.id));
  const local = edges.filter((e) => ids.has(e.topic_id) && ids.has(e.prerequisite_id));

  return (
    <div className="overflow-x-auto">
      <svg
        width={width}
        height={height}
        viewBox={`0 0 ${width} ${height}`}
        role="img"
        aria-label="Prerequisite graph: arrows point from a topic to the topics that build on it"
        className="max-w-none"
      >
        <defs>
          <marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
            <path d="M 0 0 L 10 5 L 0 10 z" fill="var(--muted-foreground)" />
          </marker>
          <marker id="arrow-weak" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
            <path d="M 0 0 L 10 5 L 0 10 z" fill="#e34948" />
          </marker>
        </defs>
        {local.map((e) => {
          const a = pos.get(e.prerequisite_id)!;
          const b = pos.get(e.topic_id)!;
          const x1 = a.x + W;
          const y1 = a.y + H / 2;
          const x2 = b.x - 2;
          const y2 = b.y + H / 2;
          const mid = (x1 + x2) / 2;
          return (
            <path
              key={`${e.prerequisite_id}-${e.topic_id}`}
              d={`M ${x1} ${y1} C ${mid} ${y1}, ${mid} ${y2}, ${x2} ${y2}`}
              fill="none"
              stroke={e.weak ? "#e34948" : "var(--muted-foreground)"}
              strokeWidth={e.weak ? 2.5 : 1.5}
              strokeDasharray={e.weak ? "6 4" : undefined}
              markerEnd={e.weak ? "url(#arrow-weak)" : "url(#arrow)"}
            />
          );
        })}
        {nodes.map((n) => {
          const p = pos.get(n.id)!;
          return (
            <g key={n.id} transform={`translate(${p.x}, ${p.y})`}>
              <title>{`${n.name} — ${BAND_TEXT[n.mastery_band]}${n.mastery != null ? ` (${percent(n.mastery)})` : ""}`}</title>
              <rect width={W} height={H} rx={8} fill={BAND_FILL[n.mastery_band]} stroke="var(--border)" />
              <foreignObject x={8} y={6} width={W - 16} height={H - 12}>
                <div className="flex h-full flex-col justify-center text-xs leading-tight text-foreground">
                  <span className="line-clamp-2 font-medium">{n.name}</span>
                  <span className="text-muted-foreground">
                    {BAND_TEXT[n.mastery_band]}
                    {n.mastery != null && ` · ${percent(n.mastery)}`}
                    {n.status === "completed" && " · done"}
                  </span>
                </div>
              </foreignObject>
            </g>
          );
        })}
      </svg>
    </div>
  );
}

export default function GraphPage() {
  const data = useResource(() => api.GET("/syllabus/graph"));
  if (data.loading && !data.data) return <LoadingBlock />;
  if (data.error) return <ErrorBlock message={data.error} onRetry={data.reload} />;
  const graph = data.data as Graph;
  const subjects = [...new Map(graph.nodes.map((n) => [n.subject_id, n.subject_name])).entries()];

  return (
    <div className="flex flex-col gap-6">
      <PageHeader
        title="How topics connect"
        description={
          <>
            Arrows point from a foundation to the topics built on it. Red dashed arrows mark a weak foundation.{" "}
            <Link href="/syllabus" className="underline underline-offset-4">Edit prerequisites in Syllabus</Link>.
          </>
        }
      />
      {graph.recommendations.length > 0 && (
        <Card className="border-bad/40">
          <CardHeader>
            <CardTitle>
              <h2>Weak foundations</h2>
            </CardTitle>
          </CardHeader>
          <CardContent>
            <ul className="flex flex-col gap-2 text-sm">
              {graph.recommendations.map((r) => (
                <li key={`${r.prerequisite_id}-${r.topic_id}`}>{r.message}</li>
              ))}
            </ul>
          </CardContent>
        </Card>
      )}
      {subjects.map(([id, name]) => (
        <Card key={id}>
          <CardHeader>
            <CardTitle>
              <h2>{name}</h2>
            </CardTitle>
          </CardHeader>
          <CardContent>
            <SubjectGraph nodes={graph.nodes.filter((n) => n.subject_id === id)} edges={graph.edges} />
          </CardContent>
        </Card>
      ))}
      {graph.nodes.length === 0 && (
        <EmptyState
          title="No topics yet"
          action={
            <Link href="/syllabus" className={buttonVariants({ size: "sm" })}>
              Add your syllabus
            </Link>
          }
        >
          Add topics and their prerequisites to see how they connect.
        </EmptyState>
      )}
    </div>
  );
}
