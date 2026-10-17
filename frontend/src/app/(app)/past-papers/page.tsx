"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import type { FormEvent } from "react";
import { toast } from "sonner";

import { ErrorBlock, PageHeader, PageSkeleton } from "@/components/common";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { api, errorMessage } from "@/lib/api/client";
import { useResource } from "@/lib/use-resource";

const selectClass =
  "h-8 rounded-lg border border-input bg-transparent px-2.5 text-sm outline-none focus-visible:border-ring focus-visible:ring-3 focus-visible:ring-ring/50";

export default function PastPapersPage() {
  const router = useRouter();
  const data = useResource(async () => {
    const [list, stats, syllabus] = await Promise.all([
      api.GET("/past-papers"),
      api.GET("/past-papers/stats"),
      api.GET("/syllabus"),
    ]);
    const error = list.error ?? stats.error ?? syllabus.error;
    if (error) return { error };
    return { data: { list: list.data!, stats: stats.data!, subjects: syllabus.data!.subjects } };
  });
  const [correct, setCorrect] = useState(0);
  const [saving, setSaving] = useState(false);

  async function add(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const options = [0, 1, 2, 3].map((i) => String(form.get(`option-${i}`) ?? "").trim()).filter(Boolean);
    setSaving(true);
    const { error } = await api.POST("/past-papers", {
      body: {
        topic_id: String(form.get("topic_id")),
        stem: String(form.get("stem")),
        options,
        correct_index: correct,
        explanation: String(form.get("explanation") ?? "") || null,
        difficulty: Number(form.get("difficulty")),
        exam_year: Number(form.get("exam_year")),
        source_name: String(form.get("source_name")),
        paper_reference: String(form.get("paper_reference") ?? "") || null,
      },
    });
    setSaving(false);
    if (error) {
      toast.error(errorMessage(error));
      return;
    }
    toast.success("Question added");
    (event.target as HTMLFormElement).reset();
    setCorrect(0);
    void data.reload();
  }

  async function practise(topicId: string) {
    const { data: a, error } = await api.POST("/past-papers/practice", { body: { topic_ids: [topicId], count: 10 } });
    if (error || !a) {
      toast.error(errorMessage(error));
      return;
    }
    router.push(`/assessments/${a.id}`);
  }

  if (data.loading && !data.data) return <PageSkeleton title="Past papers" />;
  if (data.error) return <ErrorBlock message={data.error} onRetry={data.reload} />;
  const { list, stats, subjects } = data.data!;

  return (
    <div className="flex flex-col gap-6">
      <PageHeader
        title="Past papers"
        description="Questions from previous years' papers, with their year and source. Questions you add are labelled as entered by you — the app can't verify them — and AI-generated questions never appear here."
      />

      <Card>
        <CardHeader>
          <CardTitle>
            <h2>Add a question from a past paper</h2>
          </CardTitle>
          <CardDescription>Only add papers you&apos;re allowed to use.</CardDescription>
        </CardHeader>
        <CardContent>
          <form onSubmit={add} className="flex flex-col gap-3">
            <div className="flex flex-wrap gap-3">
              <label className="flex flex-col gap-1 text-sm">
                Topic
                <select name="topic_id" required className={selectClass}>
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
              <label className="flex flex-col gap-1 text-sm">
                Year
                <Input name="exam_year" type="number" min={1950} max={2100} required defaultValue={new Date().getFullYear() - 1} className="w-28" />
              </label>
              <label className="flex flex-col gap-1 text-sm">
                Paper / board
                <Input name="source_name" required minLength={2} maxLength={200} placeholder="e.g. CBSE Class 11 Physics" className="w-64" />
              </label>
              <label className="flex flex-col gap-1 text-sm">
                Question no. (optional)
                <Input name="paper_reference" maxLength={200} placeholder="e.g. Q14, Set B" className="w-40" />
              </label>
              <label className="flex flex-col gap-1 text-sm">
                Difficulty
                <select name="difficulty" defaultValue={2} className={selectClass}>
                  <option value={1}>Easy</option>
                  <option value={2}>Medium</option>
                  <option value={3}>Hard</option>
                </select>
              </label>
            </div>
            <label className="flex flex-col gap-1 text-sm">
              Question
              <Textarea name="stem" required rows={2} maxLength={5000} />
            </label>
            <fieldset className="grid gap-2 sm:grid-cols-2">
              <legend className="mb-1 text-sm">Options (select the correct one)</legend>
              {[0, 1, 2, 3].map((i) => (
                <div key={i} className="flex items-center gap-2">
                  <input
                    type="radio"
                    name="correct"
                    checked={correct === i}
                    onChange={() => setCorrect(i)}
                    aria-label={`Option ${String.fromCharCode(65 + i)} is correct`}
                  />
                  <Input name={`option-${i}`} required={i < 2} placeholder={`Option ${String.fromCharCode(65 + i)}`} maxLength={500} />
                </div>
              ))}
            </fieldset>
            <label className="flex flex-col gap-1 text-sm">
              Explanation (optional)
              <Textarea name="explanation" rows={2} maxLength={5000} />
            </label>
            <div>
              <Button type="submit" disabled={saving}>
                {saving ? "Saving…" : "Add question"}
              </Button>
            </div>
          </form>
        </CardContent>
      </Card>

      {stats.topics.length > 0 && (
        <Card>
          <CardHeader>
            <CardTitle>
              <h2>Topics in your past papers</h2>
            </CardTitle>
            <CardDescription>{stats.note}</CardDescription>
          </CardHeader>
          <CardContent className="overflow-x-auto">
            <table className="w-full min-w-[480px] text-sm">
              <thead className="text-left text-muted-foreground">
                <tr>
                  <th className="py-1 pr-3 font-normal">Topic</th>
                  {stats.years.map((y) => (
                    <th key={y} className="py-1 pr-3 font-normal tabular-nums">
                      {y}
                    </th>
                  ))}
                  <th className="py-1 font-normal">
                    <span className="sr-only">Practise</span>
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y">
                {stats.topics.map((t) => (
                  <tr key={t.topic_id}>
                    <td className="py-1.5 pr-3">{t.topic_name}</td>
                    {stats.years.map((y) => (
                      <td key={y} className="py-1.5 pr-3 tabular-nums">
                        {t.by_year[y] ?? "—"}
                      </td>
                    ))}
                    <td className="py-1.5 text-right">
                      <Button size="xs" variant="outline" onClick={() => practise(t.topic_id)}>
                        Practise
                      </Button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </CardContent>
        </Card>
      )}

      {list.length > 0 && (
        <section aria-labelledby="pp-list" className="flex flex-col gap-2">
          <h2 id="pp-list" className="text-lg font-semibold">
            All past-paper questions
          </h2>
          <ul className="divide-y rounded-lg border">
            {list.map((q) => (
              <li key={q.id} className="flex flex-col gap-1 p-3">
                <p>{q.stem}</p>
                <p className="flex flex-wrap items-center gap-2 text-sm text-muted-foreground">
                  {q.topic_name} · {q.source_name} {q.exam_year}
                  {q.paper_reference && ` · ${q.paper_reference}`}
                  <Badge variant="outline">{q.source_label}</Badge>
                </p>
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}
