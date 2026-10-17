"use client";

import { useState } from "react";
import type { FormEvent } from "react";
import { toast } from "sonner";

import { ErrorBlock, LoadingBlock, PageHeader } from "@/components/common";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { errorMessage, type Schemas } from "@/lib/api/client";
import { api } from "@/lib/api/client";
import { useResource } from "@/lib/use-resource";
import { cn } from "@/lib/utils";

type Material = Schemas["MaterialOut"];
type Generated = Schemas["GeneratedOut"];

type Pages = { source_pages?: number[] };
type Pack = {
  notes?: ({ heading: string; points: string[] } & Pages)[];
  flashcards?: ({ front: string; back: string } & Pages)[];
  key_terms?: ({ term: string; definition: string } & Pages)[];
  formulas?: ({ formula: string; meaning: string } & Pages)[];
  recall_prompts?: string[];
};

const selectClass =
  "h-8 rounded-lg border border-input bg-transparent px-2.5 text-sm outline-none focus-visible:border-ring focus-visible:ring-3 focus-visible:ring-ring/50";

function src(p: Pages) {
  return p.source_pages?.length ? <span className="text-xs text-muted-foreground"> (p. {p.source_pages.join(", ")})</span> : null;
}

function Flashcard({ front, back, pages }: { front: string; back: string; pages: Pages }) {
  const [flipped, setFlipped] = useState(false);
  return (
    <button
      type="button"
      onClick={() => setFlipped((f) => !f)}
      aria-pressed={flipped}
      className={cn("min-h-24 rounded-lg border p-3 text-left text-sm transition-colors", flipped ? "bg-muted" : "hover:bg-muted/50")}
    >
      <span className="sr-only">{flipped ? "Answer: " : "Question: "}</span>
      {flipped ? back : front}
      {flipped && src(pages)}
      <span className="mt-2 block text-xs text-muted-foreground">{flipped ? "Tap to see the question" : "Tap to reveal"}</span>
    </button>
  );
}

function PackView({ g }: { g: Generated }) {
  const pack = g.content as Pack;
  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-wrap items-center gap-2">
        {g.provenance === "generated" ? (
          <Badge>AI-generated{g.model ? ` · ${g.model}` : ""}</Badge>
        ) : (
          <Badge variant="outline">Automatic extract (no AI)</Badge>
        )}
        {g.questions_saved > 0 && <Badge variant="secondary">{g.questions_saved} practice questions added to the topic</Badge>}
      </div>
      <ul className="text-xs text-muted-foreground">
        {g.limitations.map((l) => (
          <li key={l}>• {l}</li>
        ))}
      </ul>
      {!!pack.notes?.length && (
        <section>
          <h4 className="font-medium">Revision notes</h4>
          {pack.notes.map((n) => (
            <div key={n.heading} className="mt-2">
              <p className="text-sm font-medium">
                {n.heading}
                {src(n)}
              </p>
              <ul className="list-disc pl-5 text-sm">
                {n.points.map((p) => (
                  <li key={p}>{p}</li>
                ))}
              </ul>
            </div>
          ))}
        </section>
      )}
      {!!pack.flashcards?.length && (
        <section>
          <h4 className="mb-2 font-medium">Flashcards</h4>
          <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
            {pack.flashcards.map((c, i) => (
              <Flashcard key={i} front={c.front} back={c.back} pages={c} />
            ))}
          </div>
        </section>
      )}
      {!!pack.key_terms?.length && (
        <section>
          <h4 className="font-medium">Key terms</h4>
          <ul className="text-sm">
            {pack.key_terms.map((t) => (
              <li key={t.term}>
                <span className="font-medium">{t.term}</span>
                {t.definition && ` — ${t.definition}`}
                {src(t)}
              </li>
            ))}
          </ul>
        </section>
      )}
      {!!pack.formulas?.length && (
        <section>
          <h4 className="font-medium">Formulas</h4>
          <ul className="text-sm">
            {pack.formulas.map((f) => (
              <li key={f.formula}>
                <code className="rounded bg-muted px-1">{f.formula}</code>
                {f.meaning && ` — ${f.meaning}`}
                {src(f)}
              </li>
            ))}
          </ul>
        </section>
      )}
      {!!pack.recall_prompts?.length && (
        <section>
          <h4 className="font-medium">Recall prompts (answer from memory)</h4>
          <ul className="list-disc pl-5 text-sm">
            {pack.recall_prompts.map((p) => (
              <li key={p}>{p}</li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}

export default function MaterialsPage() {
  const data = useResource(async () => {
    const [materials, syllabus] = await Promise.all([api.GET("/materials"), api.GET("/syllabus")]);
    if (materials.error || syllabus.error) return { error: materials.error ?? syllabus.error };
    return { data: { materials: materials.data!, subjects: syllabus.data!.subjects } };
  });
  const [uploading, setUploading] = useState(false);
  const [generating, setGenerating] = useState<string | null>(null);

  async function upload(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    if (!form.get("topic_id")) form.delete("topic_id");
    setUploading(true);
    // Multipart upload goes straight through the same-origin /api proxy.
    const res = await fetch("/api/materials", { method: "POST", body: form, credentials: "same-origin" });
    setUploading(false);
    if (!res.ok) {
      toast.error(errorMessage(await res.json().catch(() => undefined)));
      return;
    }
    toast.success("Uploaded");
    (event.target as HTMLFormElement).reset();
    void data.reload();
  }

  async function generate(m: Material) {
    setGenerating(m.id);
    const { error } = await api.POST("/materials/{material_id}/generate", {
      params: { path: { material_id: m.id } },
      body: { question_count: 5 },
    });
    setGenerating(null);
    if (error) toast.error(errorMessage(error));
    void data.reload();
  }

  async function remove(m: Material) {
    if (!window.confirm(`Delete ${m.filename} and everything made from it?`)) return;
    await api.DELETE("/materials/{material_id}", { params: { path: { material_id: m.id } } });
    void data.reload();
  }

  if (data.loading && !data.data) return <LoadingBlock />;
  if (data.error) return <ErrorBlock message={data.error} onRetry={data.reload} />;
  const { materials, subjects } = data.data!;
  const topicName = new Map(subjects.flatMap((s) => s.chapters.flatMap((c) => c.topics.map((t) => [t.id, t.name] as const))));

  return (
    <div className="flex flex-col gap-6">
      <PageHeader
        title="Study materials"
        description="Upload your notes or a chapter (PDF, .txt or .md, up to 10 MB) and turn it into revision notes, flashcards and recall prompts."
      />
      <Card>
        <CardContent className="pt-4">
          <form onSubmit={upload} className="flex flex-wrap items-end gap-3">
            <label className="flex flex-col gap-1 text-sm">
              File
              <Input name="file" type="file" accept=".pdf,.txt,.md" required className="max-w-xs" />
            </label>
            <label className="flex flex-col gap-1 text-sm">
              Topic (optional)
              <select name="topic_id" className={selectClass} defaultValue="">
                <option value="">Not linked</option>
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
            <Button type="submit" disabled={uploading}>
              {uploading ? "Uploading…" : "Upload"}
            </Button>
          </form>
          <p className="mt-2 text-xs text-muted-foreground">
            Only upload material you&apos;re allowed to use. Generated content is based on your file alone and may not cover the full syllabus.
          </p>
        </CardContent>
      </Card>

      {materials.length === 0 && <p className="text-muted-foreground">No materials yet.</p>}
      {materials.map((m) => (
        <Card key={m.id}>
          <CardHeader>
            <CardTitle>
              <h2 className="break-all">{m.filename}</h2>
            </CardTitle>
            <CardDescription>
              {(m.size_bytes / 1024).toFixed(0)} KB
              {m.page_count > 0 && ` · ${m.page_count} pages`}
              {m.topic_id && ` · ${topicName.get(m.topic_id) ?? "topic"}`}
              {m.extraction_status !== "ok" && ` · ${m.extraction_error}`}
            </CardDescription>
          </CardHeader>
          <CardContent className="flex flex-col gap-4">
            <div className="flex flex-wrap gap-2">
              <Button size="sm" onClick={() => generate(m)} disabled={generating !== null || m.extraction_status !== "ok"}>
                {generating === m.id ? "Generating…" : m.generated.length ? "Generate again" : "Make revision aids"}
              </Button>
              <a href={`/api/materials/${m.id}/file`} className="text-sm underline underline-offset-4">
                Download original
              </a>
              <Button size="sm" variant="ghost" onClick={() => remove(m)}>
                Delete
              </Button>
            </div>
            {m.generated[0] && <PackView g={m.generated[0]} />}
          </CardContent>
        </Card>
      ))}
    </div>
  );
}
