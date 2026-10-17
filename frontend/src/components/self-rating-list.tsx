"use client";

import { toast } from "sonner";

import { ErrorBlock, LoadingBlock } from "@/components/common";
import { RatingInput } from "@/components/rating-input";
import { api, errorMessage, type Schemas } from "@/lib/api/client";
import { useResource } from "@/lib/use-resource";

type Syllabus = Schemas["SyllabusOut"];

/** Quick self-ratings for every topic. These never count as demonstrated mastery. */
export function SelfRatingList() {
  const syllabus = useResource(() => api.GET("/syllabus"));

  async function rate(topicId: string, value: number) {
    const { data, error } = await api.PATCH("/topics/{topic_id}", {
      params: { path: { topic_id: topicId } },
      body: { self_rating: value },
    });
    if (error || !data) {
      toast.error(errorMessage(error));
      return;
    }
    const current = syllabus.data as Syllabus;
    syllabus.setData({
      subjects: current.subjects.map((s) => ({
        ...s,
        chapters: s.chapters.map((c) => ({
          ...c,
          topics: c.topics.map((t) => (t.id === topicId ? data : t)),
        })),
      })),
    });
  }

  if (syllabus.loading && !syllabus.data) return <LoadingBlock />;
  if (syllabus.error) return <ErrorBlock message={syllabus.error} onRetry={syllabus.reload} />;
  const subjects = (syllabus.data as Syllabus).subjects;

  return (
    <div className="flex flex-col gap-6">
      {subjects.map((s) => (
        <section key={s.id} aria-labelledby={`rate-${s.id}`}>
          <h3 id={`rate-${s.id}`} className="mb-2 font-medium">
            {s.name}
          </h3>
          <ul className="divide-y rounded-lg border">
            {s.chapters.flatMap((c) =>
              c.topics.map((t) => (
                <li key={t.id} className="flex flex-wrap items-center justify-between gap-2 p-3">
                  <span>
                    {t.name} <span className="text-sm text-muted-foreground">· {c.name}</span>
                  </span>
                  <RatingInput
                    name={`self-${t.id}`}
                    label={`How well do you understand ${t.name}?`}
                    value={t.self_rating}
                    onChange={(v) => rate(t.id, v)}
                  />
                </li>
              )),
            )}
          </ul>
        </section>
      ))}
    </div>
  );
}
