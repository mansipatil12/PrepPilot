"use client";

import { useParams } from "next/navigation";
import { useState } from "react";
import { toast } from "sonner";

import { ErrorBlock, LoadingBlock } from "@/components/common";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Textarea } from "@/components/ui/textarea";
import { api, errorMessage, type Schemas } from "@/lib/api/client";
import { percent } from "@/lib/format";
import { useResource } from "@/lib/use-resource";
import { cn } from "@/lib/utils";

import { AssessmentResults } from "../../assessments/[id]/assessment-results";
import { AssessmentRunner } from "../../assessments/[id]/assessment-runner";

type Session = Schemas["LearningSessionOut"];
type Assessment = Schemas["AssessmentOut"];

function clock(seconds: number) {
  const m = Math.floor(seconds / 60);
  return `${m}:${String(seconds % 60).padStart(2, "0")}`;
}

export function LearnRoute() {
  const { id } = useParams<{ id: string }>();
  const session = useResource(() => api.GET("/learning-sessions/{session_id}", { params: { path: { session_id: id } } }));
  const [quiz, setQuiz] = useState<{ stage: string; assessment: Assessment } | null>(null);
  const [start, setStart] = useState(0);
  const [notes, setNotes] = useState<string | null>(null);

  if (session.loading && !session.data) return <LoadingBlock />;
  if (session.error) return <ErrorBlock message={session.error} onRetry={session.reload} />;
  const s = session.data as Session;
  const path = { params: { path: { session_id: s.id } } };

  async function openQuiz(stage: string) {
    const { data, error } = await api.POST("/learning-sessions/{session_id}/stages/{stage}/quiz", {
      params: { path: { session_id: s.id, stage } },
    });
    if (error || !data) {
      toast.error(errorMessage(error));
      return;
    }
    setQuiz({ stage, assessment: data });
  }

  async function mark(kind: "video" | "screen") {
    const { data, error } =
      kind === "video"
        ? await api.POST("/learning-sessions/{session_id}/video-complete", path)
        : await api.POST("/learning-sessions/{session_id}/screen-free-complete", path);
    if (error || !data) toast.error(errorMessage(error));
    else session.setData(data);
  }

  async function saveNotes() {
    const { data, error } = await api.PUT("/learning-sessions/{session_id}/notes", { ...path, body: { notes: notes ?? "" } });
    if (error || !data) toast.error(errorMessage(error));
    else {
      session.setData(data);
      toast.success("Saved");
    }
  }

  const checkpoints = s.stages.filter((st) => st.kind === "checkpoint");
  return (
    <div className="flex flex-col gap-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">{s.topic_name}</h1>
        {s.topic_description && <p className="mt-1 text-muted-foreground">{s.topic_description}</p>}
        <p className="mt-1 text-sm text-muted-foreground">{s.note}</p>
      </div>

      <div className="grid gap-6 lg:grid-cols-[2fr_1fr]">
        <div className="flex flex-col gap-4">
          {s.resource ? (
            <Card>
              <CardContent className="flex flex-col gap-3 pt-4">
                <div className="aspect-video w-full overflow-hidden rounded-lg bg-black">
                  <iframe
                    key={start}
                    src={`${s.resource.embed_url}?start=${start}&rel=0`}
                    title={s.resource.title}
                    className="h-full w-full"
                    allow="accelerometer; encrypted-media; gyroscope; picture-in-picture"
                    referrerPolicy="strict-origin-when-cross-origin"
                    allowFullScreen
                  />
                </div>
                <div>
                  <p className="font-medium">{s.resource.title}</p>
                  <p className="text-sm text-muted-foreground">{s.resource.channel}</p>
                </div>
                {checkpoints.length > 0 && (
                  <p className="text-sm text-muted-foreground">
                    Pause at each checkpoint and answer its questions before carrying on.
                  </p>
                )}
                <div>
                  <Button size="sm" variant="outline" onClick={() => mark("video")} disabled={!!s.video_completed_at}>
                    {s.video_completed_at ? "Video watched" : "I've finished the video"}
                  </Button>
                </div>
              </CardContent>
            </Card>
          ) : (
            <Card>
              <CardHeader>
                <CardTitle>No video for this session</CardTitle>
                <CardDescription>Study from your textbook or notes, then use the quizzes to check yourself.</CardDescription>
              </CardHeader>
            </Card>
          )}

          {quiz && (
            <Card>
              <CardContent className="pt-4">
                {quiz.assessment.status === "submitted" ? (
                  <>
                    <AssessmentResults assessment={quiz.assessment} />
                    <Button className="mt-4" variant="outline" onClick={() => setQuiz(null)}>
                      Close
                    </Button>
                  </>
                ) : (
                  <AssessmentRunner
                    compact
                    assessment={quiz.assessment}
                    submit={(answers) =>
                      api.POST("/learning-sessions/{session_id}/submit-quiz", {
                        ...path,
                        body: { stage: quiz.stage, answers },
                      })
                    }
                    onSubmitted={(a) => {
                      setQuiz({ stage: quiz.stage, assessment: a });
                      void session.reload();
                    }}
                  />
                )}
              </CardContent>
            </Card>
          )}
        </div>

        <aside className="flex flex-col gap-4">
          <Card>
            <CardHeader>
              <CardTitle>
                <h2>Checks</h2>
              </CardTitle>
            </CardHeader>
            <CardContent className="flex flex-col gap-2">
              {s.stages.map((st) => {
                const locked = st.kind === "followup" && !s.screen_free_completed_at;
                return (
                  <div key={st.stage} className="flex flex-wrap items-center justify-between gap-2 rounded-md border p-2 text-sm">
                    <div>
                      <p className="font-medium">{st.label}</p>
                      <p className="text-xs text-muted-foreground">
                        {st.questions} questions
                        {st.at_seconds != null && st.kind === "checkpoint" && (
                          <>
                            {" · at "}
                            <button type="button" className="underline" onClick={() => setStart(Math.max(0, (st.at_seconds ?? 0) - 5))}>
                              {clock(st.at_seconds)}
                            </button>
                          </>
                        )}
                        {locked && " · after the screen-free work"}
                      </p>
                    </div>
                    {st.submitted ? (
                      <Badge variant="secondary">{percent(st.score)}</Badge>
                    ) : (
                      <Button size="sm" onClick={() => openQuiz(st.stage)} disabled={locked}>
                        Start
                      </Button>
                    )}
                  </div>
                );
              })}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>
                <h2>Learning sequence</h2>
              </CardTitle>
            </CardHeader>
            <CardContent className="flex flex-col gap-3">
              <ol className="flex flex-col gap-1.5 text-sm">
                {s.steps.map((step, i) => (
                  <li key={i} className={cn("flex gap-2", step.done && "text-muted-foreground line-through")}>
                    <span aria-hidden>{step.done ? "✓" : `${i + 1}.`}</span>
                    <span>
                      <span className="sr-only">{step.done ? "Done: " : "To do: "}</span>
                      {step.step}
                    </span>
                  </li>
                ))}
              </ol>
              <Button size="sm" variant="outline" onClick={() => mark("screen")} disabled={!!s.screen_free_completed_at}>
                {s.screen_free_completed_at ? "Screen-free work done" : "I've done the screen-free reading and practice"}
              </Button>
              <label className="flex flex-col gap-1 text-sm">
                Doubts or mistakes to follow up
                <Textarea value={notes ?? s.notes ?? ""} onChange={(e) => setNotes(e.target.value)} rows={3} maxLength={5000} />
              </label>
              <Button size="sm" onClick={saveNotes} disabled={notes === null}>
                Save notes
              </Button>
            </CardContent>
          </Card>
        </aside>
      </div>
    </div>
  );
}
