"use client";

import Link from "next/link";
import { useState } from "react";

import { EmptyState, ErrorBlock, PageHeader, PageSkeleton } from "@/components/common";
import { buttonVariants } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { api, type Schemas } from "@/lib/api/client";
import { useResource } from "@/lib/use-resource";
import { cn } from "@/lib/utils";

import { CATEGORY_LABELS, MistakeCard } from "./mistake-card";

type Mistake = Schemas["MistakeOut"];
type Filter = "unresolved" | "open" | "reviewed" | "resolved" | "all";

const FILTERS: { key: Filter; label: string }[] = [
  { key: "unresolved", label: "To work on" },
  { key: "open", label: "Not reviewed" },
  { key: "reviewed", label: "Reviewed" },
  { key: "resolved", label: "Resolved" },
  { key: "all", label: "All" },
];

export function MistakesView() {
  const [filter, setFilter] = useState<Filter>("unresolved");
  const [subjectId, setSubjectId] = useState("");
  const [chapterId, setChapterId] = useState("");
  const data = useResource(async () => {
    const [mistakes, patterns, subjects] = await Promise.all([
      api.GET("/mistakes"),
      api.GET("/mistakes/patterns"),
      api.GET("/subjects"),
    ]);
    const error = mistakes.error ?? patterns.error ?? subjects.error;
    if (error) return { error };
    return { data: { mistakes: mistakes.data!, patterns: patterns.data!, subjects: subjects.data! } };
  });

  if (data.loading && !data.data) return <PageSkeleton title="Mistake notebook" />;
  if (data.error) return <ErrorBlock message={data.error} onRetry={data.reload} />;
  const { mistakes, patterns, subjects } = data.data!;

  const matchesStatus = (m: Mistake) =>
    filter === "all" || (filter === "unresolved" ? m.status !== "resolved" : m.status === filter);

  // Chapters of the chosen subject that have mistakes under the current status filter, with counts.
  const chapterCounts = new Map<string, { id: string; name: string; count: number }>();
  for (const m of mistakes) {
    if (!subjectId || m.subject_id !== subjectId || !matchesStatus(m)) continue;
    const entry = chapterCounts.get(m.chapter_id) ?? { id: m.chapter_id, name: m.chapter_name, count: 0 };
    chapterCounts.set(m.chapter_id, { ...entry, count: entry.count + 1 });
  }
  const chapters = [...chapterCounts.values()].sort((x, y) => x.name.localeCompare(y.name));
  // A chapter that no longer has mistakes under the status filter stops filtering.
  const activeChapter = chapterCounts.has(chapterId) ? chapterId : "";

  const visible = mistakes.filter(
    (m) =>
      matchesStatus(m) &&
      (!subjectId || m.subject_id === subjectId) &&
      (!activeChapter || m.chapter_id === activeChapter),
  );

  async function replace(updated: Mistake) {
    const next = mistakes.map((m) => (m.id === updated.id ? updated : m));
    data.setData({ mistakes: next, patterns, subjects });
    const { data: fresh } = await api.GET("/mistakes/patterns");
    if (fresh) data.setData({ mistakes: next, patterns: fresh, subjects });
  }

  return (
    <div className="flex flex-col gap-6">
      <PageHeader
        title="Mistake notebook"
        description="Every question you got wrong. A mistake counts as resolved once you've reviewed it and answered correctly again at least a day later."
      />

      <Card>
        <CardContent className="grid gap-4 pt-4 text-sm sm:grid-cols-3">
          <div>
            <p className="text-muted-foreground">To work on</p>
            <p className="text-2xl font-semibold tabular-nums">{patterns.unresolved}</p>
            <p className="text-xs text-muted-foreground">{patterns.resolved} resolved · {patterns.repeated_questions} got wrong more than once</p>
          </div>
          <div>
            <p className="text-muted-foreground">Recurring topics</p>
            {patterns.recurring_topics.length ? (
              <ul>
                {patterns.recurring_topics.slice(0, 4).map((t) => (
                  <li key={t.topic_id}>
                    {t.topic_name} <span className="text-muted-foreground">({t.unresolved})</span>
                  </li>
                ))}
              </ul>
            ) : (
              <p>None yet</p>
            )}
          </div>
          <div>
            <p className="text-muted-foreground">Your diagnosis</p>
            {Object.keys(patterns.categories).length ? (
              <ul>
                {Object.entries(patterns.categories)
                  .sort((a, b) => b[1] - a[1])
                  .map(([k, n]) => (
                    <li key={k}>
                      {CATEGORY_LABELS[k] ?? k} <span className="text-muted-foreground">({n})</span>
                    </li>
                  ))}
              </ul>
            ) : (
              <p>Not categorised yet</p>
            )}
            {patterns.uncategorized > 0 && <p className="text-xs text-muted-foreground">{patterns.uncategorized} without a category</p>}
          </div>
        </CardContent>
      </Card>

      <div className="flex flex-wrap items-center gap-2">
        <div role="group" aria-label="Filter by status" className="flex flex-wrap gap-1">
          {FILTERS.map((f) => (
            <button
              key={f.key}
              type="button"
              aria-pressed={filter === f.key}
              onClick={() => setFilter(f.key)}
              className={cn(
                "rounded-full border px-3 py-1 text-sm",
                filter === f.key ? "border-primary bg-primary text-primary-foreground" : "hover:bg-muted",
              )}
            >
              {f.label}
            </button>
          ))}
        </div>
        <label className="ml-auto flex items-center gap-2 text-sm">
          Subject
          <select
            value={subjectId}
            onChange={(e) => {
              setSubjectId(e.target.value);
              setChapterId(""); // chapters belong to a subject
            }}
            className="h-8 rounded-lg border border-input bg-transparent px-2 text-sm"
          >
            <option value="">All</option>
            {subjects.map((s) => (
              <option key={s.id} value={s.id}>
                {s.name}
              </option>
            ))}
          </select>
        </label>
        {subjectId && chapters.length > 0 && (
          <label className="flex items-center gap-2 text-sm">
            Chapter
            <select
              value={activeChapter}
              onChange={(e) => setChapterId(e.target.value)}
              className="h-8 max-w-64 rounded-lg border border-input bg-transparent px-2 text-sm"
            >
              <option value="">All chapters</option>
              {chapters.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name} ({c.count})
                </option>
              ))}
            </select>
          </label>
        )}
      </div>

      {mistakes.length === 0 ? (
        <EmptyState
          title="No mistakes recorded yet"
          action={
            <Link href="/assessments" className={buttonVariants({ size: "sm" })}>
              Take a diagnostic
            </Link>
          }
        >
          Questions you get wrong in quizzes and diagnostics land here automatically, so you can retry them later.
        </EmptyState>
      ) : visible.length === 0 ? (
        <p className="text-muted-foreground">Nothing matches these filters.</p>
      ) : (
        <div className="flex flex-col gap-3">
          {visible.map((m) => (
            <MistakeCard key={m.id} mistake={m} onChanged={replace} />
          ))}
        </div>
      )}
    </div>
  );
}
