"use client";

import { toast } from "sonner";

import { ErrorBlock, LoadingBlock } from "@/components/common";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { api, errorMessage } from "@/lib/api/client";
import { daysLeftLabel, todayIso } from "@/lib/format";
import { useResource } from "@/lib/use-resource";

/** One row per subject: set or change the next exam date. */
export function ExamsEditor({ onChange }: { onChange?: () => void }) {
  const data = useResource(async () => {
    const [subjects, exams] = await Promise.all([api.GET("/subjects"), api.GET("/exams")]);
    if (subjects.error || exams.error) return { error: subjects.error ?? exams.error };
    return { data: { subjects: subjects.data ?? [], exams: exams.data ?? [] } };
  });

  if (data.loading && !data.data) return <LoadingBlock rows={2} />;
  if (data.error) return <ErrorBlock message={data.error} onRetry={data.reload} />;
  const { subjects, exams } = data.data!;
  if (subjects.length === 0) {
    return <p className="text-muted-foreground">Add subjects to your syllabus first.</p>;
  }

  async function save(subjectId: string, subjectName: string, examDate: string, examId?: string) {
    if (!examDate) return;
    const res = examId
      ? await api.PATCH("/exams/{exam_id}", {
          params: { path: { exam_id: examId } },
          body: { exam_date: examDate },
        })
      : await api.POST("/exams", {
          body: { subject_id: subjectId, name: `${subjectName} exam`, exam_date: examDate },
        });
    if (res.error) {
      toast.error(errorMessage(res.error));
      return;
    }
    toast.success(`${subjectName} exam date saved`);
    await data.reload();
    onChange?.();
  }

  async function remove(examId: string) {
    const { error } = await api.DELETE("/exams/{exam_id}", { params: { path: { exam_id: examId } } });
    if (error) toast.error(errorMessage(error));
    await data.reload();
    onChange?.();
  }

  const today = todayIso();
  return (
    <ul className="flex flex-col divide-y rounded-lg border">
      {subjects.map((s) => {
        const exam = exams.find((e) => e.subject_id === s.id);
        const days = exam
          ? Math.round((Date.parse(exam.exam_date) - Date.parse(today)) / 86_400_000)
          : null;
        return (
          <li key={s.id} className="flex flex-wrap items-center justify-between gap-3 p-3">
            <div>
              <p className="font-medium">{s.name}</p>
              <p className="text-sm text-muted-foreground">
                {exam ? daysLeftLabel(days!) : "No exam date yet — it won't be scheduled"}
              </p>
            </div>
            <div className="flex items-center gap-2">
              <label className="sr-only" htmlFor={`exam-${s.id}`}>
                {s.name} exam date
              </label>
              <Input
                id={`exam-${s.id}`}
                type="date"
                min={today}
                defaultValue={exam?.exam_date ?? ""}
                key={exam?.exam_date ?? "none"}
                onBlur={(e) => {
                  if (e.target.value && e.target.value !== exam?.exam_date) {
                    void save(s.id, s.name, e.target.value, exam?.id);
                  }
                }}
                className="w-44"
              />
              {exam && (
                <Button variant="ghost" size="sm" onClick={() => remove(exam.id)}>
                  Clear<span className="sr-only"> {s.name} exam date</span>
                </Button>
              )}
            </div>
          </li>
        );
      })}
    </ul>
  );
}
