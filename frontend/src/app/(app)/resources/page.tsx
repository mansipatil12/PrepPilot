"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { toast } from "sonner";

import { ErrorBlock, PageHeader, PageSkeleton } from "@/components/common";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { api, errorMessage, type Schemas } from "@/lib/api/client";
import { minutesLabel } from "@/lib/format";
import { useResource } from "@/lib/use-resource";

type Search = Schemas["SearchOut"];
type Resource = Schemas["ResourceOut"];

const selectClass =
  "h-8 rounded-lg border border-input bg-transparent px-2.5 text-sm outline-none focus-visible:border-ring focus-visible:ring-3 focus-visible:ring-ring/50";

function duration(seconds: number | null | undefined) {
  return seconds ? minutesLabel(Math.round(seconds / 60)) : "length unknown";
}

export default function ResourcesPage() {
  const router = useRouter();
  const syllabus = useResource(() => api.GET("/syllabus"));
  const [topicId, setTopicId] = useState("");
  const [results, setResults] = useState<Search | null>(null);
  const [attached, setAttached] = useState<Resource[]>([]);
  const [searching, setSearching] = useState(false);

  async function choose(id: string) {
    setTopicId(id);
    setResults(null);
    if (!id) return;
    const { data } = await api.GET("/topics/{topic_id}/resources", { params: { path: { topic_id: id } } });
    setAttached(data ?? []);
  }

  async function search() {
    setSearching(true);
    const { data, error } = await api.GET("/resources/search", { params: { query: { topic_id: topicId } } });
    setSearching(false);
    if (error || !data) {
      toast.error(errorMessage(error));
      return;
    }
    setResults(data);
  }

  async function select(c: Search["candidates"][number]) {
    const { data, error } = await api.POST("/topics/{topic_id}/resources", {
      params: { path: { topic_id: topicId } },
      body: { candidate: c, score: c.score, reasons: c.reasons },
    });
    if (error || !data) {
      toast.error(errorMessage(error));
      return;
    }
    toast.success("Saved to this topic");
    setAttached((a) => (a.some((r) => r.id === data.id) ? a : [...a, data]));
  }

  async function learn(resourceId: string) {
    const { data, error } = await api.POST("/learning-sessions", { body: { topic_id: topicId, resource_id: resourceId } });
    if (error || !data) {
      toast.error(errorMessage(error));
      return;
    }
    router.push(`/learn/${data.id}`);
  }

  if (syllabus.loading && !syllabus.data) return <PageSkeleton title="Learning resources" />;
  if (syllabus.error) return <ErrorBlock message={syllabus.error} onRetry={syllabus.reload} />;
  const subjects = syllabus.data!.subjects;

  return (
    <div className="flex flex-col gap-6">
      <PageHeader
        title="Learning resources"
        description="Find a video for a topic, then learn it properly: watch, check yourself, then put the screen away and practise."
      />
      <div className="flex flex-wrap items-end gap-2">
        <label className="flex flex-col gap-1 text-sm">
          Topic
          <select value={topicId} onChange={(e) => void choose(e.target.value)} className={selectClass}>
            <option value="">Choose a topic…</option>
            {subjects.map((s) => (
              <optgroup key={s.id} label={s.name}>
                {s.chapters.flatMap((c) => c.topics).map((t) => (
                  <option key={t.id} value={t.id}>
                    {t.name}
                  </option>
                ))}
              </optgroup>
            ))}
          </select>
        </label>
        <Button onClick={search} disabled={!topicId || searching}>
          {searching ? "Searching…" : "Find videos"}
        </Button>
        {topicId && (
          <Button variant="outline" onClick={() => learn("")} title="Start a session with questions only">
            Session without a video
          </Button>
        )}
      </div>

      {attached.length > 0 && (
        <Card>
          <CardHeader>
            <CardTitle>
              <h2>Saved for this topic</h2>
            </CardTitle>
          </CardHeader>
          <CardContent className="flex flex-col gap-2">
            {attached.map((r) => (
              <div key={r.id} className="flex flex-wrap items-center justify-between gap-2 rounded-md border p-2">
                <div>
                  <p className="font-medium">{r.title}</p>
                  <p className="text-sm text-muted-foreground">
                    {r.channel} · {duration(r.duration_seconds)}
                  </p>
                </div>
                <Button size="sm" onClick={() => learn(r.id)}>
                  Start learning session
                </Button>
              </div>
            ))}
          </CardContent>
        </Card>
      )}

      {results && (
        <section aria-labelledby="results-heading" className="flex flex-col gap-3">
          <h2 id="results-heading" className="text-lg font-semibold">
            Suggestions
          </h2>
          <Alert>
            <AlertDescription>{results.notice}</AlertDescription>
          </Alert>
          {results.candidates.length === 0 && <p className="text-muted-foreground">No suitable videos found.</p>}
          {results.candidates.map((c, i) => (
            <article key={c.video_id ?? i} className="flex flex-col gap-3 rounded-lg border p-3 sm:flex-row">
              {c.video_id && (
                // eslint-disable-next-line @next/next/no-img-element
                <img
                  src={`https://i.ytimg.com/vi/${c.video_id}/mqdefault.jpg`}
                  alt=""
                  width={192}
                  height={108}
                  className="h-27 w-48 shrink-0 rounded object-cover"
                />
              )}
              <div className="flex min-w-0 flex-1 flex-col gap-1">
                <h3 className="font-medium">{c.title}</h3>
                <p className="text-sm text-muted-foreground">
                  {c.channel ?? "Unknown channel"} · {duration(c.duration_seconds)}
                  {c.provenance === "mock" && <Badge variant="outline" className="ml-2">Placeholder</Badge>}
                </p>
                <ul className="text-xs text-muted-foreground">
                  {c.reasons.map((r) => (
                    <li key={r}>• {r}</li>
                  ))}
                </ul>
                <div className="mt-1 flex gap-2">
                  {c.url && (
                    <a href={c.url} target="_blank" rel="noreferrer" className="text-sm underline underline-offset-4">
                      Open on YouTube
                    </a>
                  )}
                  <Button size="sm" variant="outline" onClick={() => select(c)} disabled={c.provenance !== "external"}>
                    Use this video
                  </Button>
                </div>
              </div>
            </article>
          ))}
          <Card>
            <CardHeader>
              <CardTitle>
                <h3>How to learn a topic</h3>
              </CardTitle>
            </CardHeader>
            <CardContent>
              <ol className="list-decimal pl-5 text-sm">
                {results.learning_sequence.map((s) => (
                  <li key={s}>{s}</li>
                ))}
              </ol>
            </CardContent>
          </Card>
        </section>
      )}
    </div>
  );
}
