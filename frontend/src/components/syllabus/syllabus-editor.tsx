"use client";

import { useState } from "react";
import { toast } from "sonner";

import { ErrorBlock, LoadingBlock, MasteryBadge, SelfRating } from "@/components/common";
import { InlineAdd } from "@/components/inline-add";
import { CsvImport } from "@/components/syllabus/csv-import";
import { TopicDialog } from "@/components/syllabus/topic-dialog";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { api, errorMessage, type Schemas } from "@/lib/api/client";
import { DIFFICULTY_LABELS, dateLabel, minutesLabel } from "@/lib/format";
import { queries, useQuery } from "@/lib/queries";

type Syllabus = Schemas["SyllabusOut"];
type Topic = Schemas["TopicOut"];

const STATUS_LABELS: Record<string, string> = {
  not_started: "Not started",
  in_progress: "In progress",
  completed: "Completed",
};

/** Create, edit and organise Subject → Chapter → Topic. Works without any AI service. */
export function SyllabusEditor({ onChange }: { onChange?: () => void }) {
  const syllabus = useQuery(queries.syllabus);
  const [editing, setEditing] = useState<Topic | null>(null);
  const [importing, setImporting] = useState(false);

  async function refresh() {
    await syllabus.reload();
    onChange?.();
  }

  async function run(promise: Promise<{ error?: unknown }>, success?: string): Promise<boolean> {
    const { error } = await promise;
    if (error) {
      toast.error(errorMessage(error));
      return false;
    }
    if (success) toast.success(success);
    await refresh();
    return true;
  }

  async function importSample() {
    setImporting(true);
    const { data, error } = await api.POST("/syllabus/import-sample");
    setImporting(false);
    if (error || !data) {
      toast.error(errorMessage(error));
      return;
    }
    toast.success(
      `Added ${data.subjects_created} subjects, ${data.topics_created} topics and ${data.questions_created} practice questions`,
    );
    await refresh();
  }

  function confirmDelete(what: string) {
    return window.confirm(`Delete ${what}? This also deletes everything inside it.`);
  }

  if (syllabus.loading && !syllabus.data) return <LoadingBlock />;
  if (syllabus.error) return <ErrorBlock message={syllabus.error} onRetry={syllabus.reload} />;
  const subjects = (syllabus.data as Syllabus).subjects;

  return (
    <div className="flex flex-col gap-6">
      {subjects.length === 0 && (
        <Card>
          <CardHeader>
            <CardTitle>Upload your syllabus, use a sample, or build your own</CardTitle>
          </CardHeader>
          <CardContent className="flex flex-col gap-3 text-sm text-muted-foreground">
            <p>
              The sample is a small Class 11 Science syllabus (Physics, Maths, Chemistry) with practice
              questions for the diagnostic. You can edit or delete anything afterwards.
            </p>
            <div>
              <Button onClick={importSample} disabled={importing}>
                {importing ? "Loading…" : "Use the sample syllabus"}
              </Button>
            </div>
          </CardContent>
        </Card>
      )}

      <Card>
        <CardHeader>
          <CardTitle>{subjects.length === 0 ? "Upload your syllabus (CSV)" : "Add more from a CSV"}</CardTitle>
        </CardHeader>
        <CardContent>
          <CsvImport onImported={refresh} />
        </CardContent>
      </Card>

      {subjects.map((subject) => (
        <Card key={subject.id}>
          <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-2">
            <div className="flex flex-wrap items-center gap-2">
              <CardTitle>
                <h2 className="text-lg">{subject.name}</h2>
              </CardTitle>
              {subject.next_exam ? (
                <Badge variant="outline">Exam {dateLabel(subject.next_exam.exam_date)}</Badge>
              ) : (
                <Badge variant="outline" className="text-muted-foreground">
                  No exam date
                </Badge>
              )}
            </div>
            <Button
              variant="ghost"
              size="sm"
              onClick={() =>
                confirmDelete(`the subject "${subject.name}"`) &&
                run(api.DELETE("/subjects/{subject_id}", { params: { path: { subject_id: subject.id } } }), "Subject deleted")
              }
            >
              Delete subject
            </Button>
          </CardHeader>
          <CardContent className="flex flex-col gap-5">
            {subject.chapters.map((chapter) => (
              <section key={chapter.id} aria-labelledby={`ch-${chapter.id}`} className="flex flex-col gap-2">
                <div className="flex items-center justify-between gap-2">
                  <h3 id={`ch-${chapter.id}`} className="font-medium">
                    {chapter.name}
                  </h3>
                  <Button
                    variant="ghost"
                    size="xs"
                    onClick={() =>
                      confirmDelete(`the chapter "${chapter.name}"`) &&
                      run(api.DELETE("/chapters/{chapter_id}", { params: { path: { chapter_id: chapter.id } } }))
                    }
                  >
                    Delete chapter
                  </Button>
                </div>
                {chapter.topics.length > 0 && (
                  <div className="overflow-x-auto">
                    <table className="w-full min-w-[640px] text-sm">
                      <thead className="text-left text-muted-foreground">
                        <tr>
                          <th className="py-1 pr-3 font-normal">Topic</th>
                          <th className="py-1 pr-3 font-normal">Difficulty</th>
                          <th className="py-1 pr-3 font-normal">Weightage</th>
                          <th className="py-1 pr-3 font-normal">Time</th>
                          <th className="py-1 pr-3 font-normal">Status</th>
                          <th className="py-1 pr-3 font-normal">You rated</th>
                          <th className="py-1 pr-3 font-normal">Assessed mastery</th>
                          <th className="py-1 font-normal">
                            <span className="sr-only">Actions</span>
                          </th>
                        </tr>
                      </thead>
                      <tbody className="divide-y">
                        {chapter.topics.map((topic) => (
                          <tr key={topic.id}>
                            <td className="py-2 pr-3">
                              <span className="font-medium">{topic.name}</span>
                              {topic.calibration.status === "overconfident" && (
                                <Badge variant="destructive" className="ml-2" title={topic.calibration.message}>
                                  Check again
                                </Badge>
                              )}
                              {topic.calibration.status === "underconfident" && (
                                <Badge variant="secondary" className="ml-2" title={topic.calibration.message}>
                                  Better than you think
                                </Badge>
                              )}
                              {(topic.open_mistakes ?? 0) > 0 && (
                                <span className="ml-2 text-xs text-muted-foreground">
                                  {topic.open_mistakes} mistake{topic.open_mistakes === 1 ? "" : "s"}
                                </span>
                              )}
                              {topic.prerequisite_ids.length > 0 && (
                                <span className="ml-2 text-xs text-muted-foreground">
                                  {topic.prerequisite_ids.length} prerequisite
                                  {topic.prerequisite_ids.length > 1 ? "s" : ""}
                                </span>
                              )}
                            </td>
                            <td className="py-2 pr-3">{DIFFICULTY_LABELS[topic.difficulty]}</td>
                            <td className="py-2 pr-3">
                              {topic.weightage == null ? (
                                <span className="text-muted-foreground">Unknown</span>
                              ) : (
                                <>
                                  {topic.weightage_source ? "~" : ""}
                                  {topic.weightage}%
                                  {topic.weightage_source && (
                                    <Badge
                                      variant="outline"
                                      className="ml-1.5"
                                      title="Estimated when you imported the syllabus, not official. Edit the topic to set your own."
                                    >
                                      {topic.weightage_source === "ai_estimate" ? "AI estimate" : "Even split"}
                                    </Badge>
                                  )}
                                </>
                              )}
                            </td>
                            <td className="py-2 pr-3">{minutesLabel(topic.estimated_minutes)}</td>
                            <td className="py-2 pr-3">{STATUS_LABELS[topic.status]}</td>
                            <td className="py-2 pr-3">
                              <SelfRating value={topic.self_rating} />
                            </td>
                            <td className="py-2 pr-3">
                              <MasteryBadge
                                band={topic.mastery_band}
                                value={topic.mastery}
                                provisional={topic.mastery_provisional}
                              />
                            </td>
                            <td className="py-2 text-right whitespace-nowrap">
                              <Button variant="ghost" size="xs" onClick={() => setEditing(topic)}>
                                Edit<span className="sr-only"> {topic.name}</span>
                              </Button>
                              <Button
                                variant="ghost"
                                size="xs"
                                onClick={() =>
                                  confirmDelete(`the topic "${topic.name}"`) &&
                                  run(api.DELETE("/topics/{topic_id}", { params: { path: { topic_id: topic.id } } }))
                                }
                              >
                                Delete<span className="sr-only"> {topic.name}</span>
                              </Button>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
                <InlineAdd
                  label="Add topic"
                  placeholder={`New topic in ${chapter.name}`}
                  onAdd={(name) => run(api.POST("/topics", { body: { chapter_id: chapter.id, name } }))}
                />
              </section>
            ))}
            <InlineAdd
              label="Add chapter"
              placeholder={`New chapter in ${subject.name}`}
              maxLength={150}
              onAdd={(name) => run(api.POST("/chapters", { body: { subject_id: subject.id, name } }))}
            />
          </CardContent>
        </Card>
      ))}

      <InlineAdd
        label="Add subject"
        placeholder="New subject, e.g. Biology"
        maxLength={100}
        onAdd={(name) => run(api.POST("/subjects", { body: { name } }), `Added ${name}`)}
      />

      {editing && (
        <TopicDialog
          key={editing.id}
          topic={editing}
          subjects={subjects}
          open
          onOpenChange={(open) => !open && setEditing(null)}
          onSaved={refresh}
        />
      )}
    </div>
  );
}
