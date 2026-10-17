import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { mockApi } from "@/test/utils";

import { AssessmentRunner } from "./assessment-runner";

const question = (n: number, selected: string | null = null) => ({
  confidence: null,
  question_id: `q${n}`,
  position: n,
  topic_id: "t1",
  topic_name: "Equations of motion",
  difficulty: 1,
  source: "seeded" as const,
  stem: `Question ${n}?`,
  options: [
    { id: `q${n}a`, text: "Option A" },
    { id: `q${n}b`, text: "Option B" },
  ],
  selected_option_id: selected,
});

const ASSESSMENT = {
  id: "a1",
  kind: "diagnostic" as const,
  status: "in_progress" as const,
  title: "Diagnostic: Physics",
  subject_id: "s1",
  started_at: "2026-11-02T09:00:00Z",
  submitted_at: null,
  answered_count: 1,
  total_count: 2,
  correct_count: null,
  questions: [question(0, "q0a"), question(1)],
  skipped_topics: [],
  resumed: true,
  result: null,
};

describe("AssessmentRunner", () => {
  it("resumes at the first unanswered question and saves each answer", async () => {
    const { calls } = mockApi([
      { method: "PUT", path: "/api/assessments/a1/answers", body: { answered_count: 2 } },
    ]);
    render(<AssessmentRunner assessment={ASSESSMENT} onSubmitted={() => {}} />);
    expect(screen.getByRole("heading", { name: "Question 1?" })).toBeInTheDocument();
    expect(screen.getByText(/Resuming where you left off/)).toBeInTheDocument();

    await userEvent.click(screen.getByLabelText(/Option B/));
    await waitFor(() => expect(calls).toHaveLength(1));
    expect(calls[0].body).toEqual({ question_id: "q1", option_id: "q1b", confidence: null });
  });

  it("records how sure the student is alongside the answer", async () => {
    const { calls } = mockApi([{ method: "PUT", path: "/api/assessments/a1/answers", body: {} }]);
    render(<AssessmentRunner assessment={ASSESSMENT} onSubmitted={() => {}} />);
    await userEvent.click(screen.getByLabelText(/Option A/));
    await userEvent.click(screen.getByText("Certain"));
    await waitFor(() => expect(calls).toHaveLength(2));
    expect(calls[1].body).toEqual({ question_id: "q1", option_id: "q1a", confidence: 3 });
  });

  it("submits all chosen answers and hands back the graded result", async () => {
    const graded = { ...ASSESSMENT, status: "submitted" };
    const { calls } = mockApi([
      { method: "PUT", path: "/api/assessments/a1/answers", body: {} },
      { method: "POST", path: "/api/assessments/a1/submit", body: graded },
    ]);
    const onSubmitted = vi.fn();
    render(<AssessmentRunner assessment={ASSESSMENT} onSubmitted={onSubmitted} />);
    await userEvent.click(screen.getByLabelText(/Option A/));
    await userEvent.click(screen.getByRole("button", { name: "Submit answers" }));

    await waitFor(() => expect(onSubmitted).toHaveBeenCalledWith(graded));
    const submit = calls.find((c) => c.path.endsWith("/submit"));
    expect(submit?.body).toEqual({
      answers: [
        { question_id: "q0", option_id: "q0a", confidence: null },
        { question_id: "q1", option_id: "q1a", confidence: null },
      ],
    });
  });
});
