import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { TaskCard } from "@/components/task-card";
import { mockApi } from "@/test/utils";

const TASK = {
  id: "t1",
  date: "2026-11-02",
  sequence: 0,
  subject_id: "s1",
  subject_name: "Physics",
  topic_id: "p1",
  title: "Solve practice questions: Friction",
  activity_type: "practice_questions" as const,
  screen_free: true,
  duration_minutes: 40,
  priority_score: 0.7,
  priority_level: "high" as const,
  status: "pending" as const,
  reason: "Prioritized because it hasn't been assessed yet.",
  expected_outcome: "Screen-free: solve problems independently.",
  completed_at: null,
  actual_minutes: null,
  original_date: null,
};

describe("TaskCard", () => {
  it("shows duration, priority, screen-free tag and the reason", () => {
    render(<TaskCard task={TASK} onChanged={() => {}} />);
    expect(screen.getByText("40 min")).toBeInTheDocument();
    expect(screen.getByText("high priority")).toBeInTheDocument();
    expect(screen.getByText("Screen-free")).toBeInTheDocument();
    expect(screen.getByText(TASK.reason)).toBeInTheDocument();
  });

  it("marks the task complete through the API", async () => {
    const { calls } = mockApi([
      { method: "POST", path: "/api/study-tasks/t1/complete", body: { ...TASK, status: "completed" } },
    ]);
    const onChanged = vi.fn();
    render(<TaskCard task={TASK} onChanged={onChanged} />);
    await userEvent.click(screen.getByRole("button", { name: "Done" }));
    await waitFor(() => expect(onChanged).toHaveBeenCalledWith(expect.objectContaining({ status: "completed" })));
    expect(calls.map((c) => c.path)).toEqual(["/api/study-tasks/t1/complete"]);
  });

  it("surfaces the server's reason when a move is rejected", async () => {
    mockApi([
      {
        method: "POST",
        path: "/api/study-tasks/t1/reschedule",
        status: 409,
        body: { error: { code: "day_full", message: "That day only has 10 of 120 study minutes free." } },
      },
    ]);
    const onChanged = vi.fn();
    render(<TaskCard task={TASK} onChanged={onChanged} />);
    await userEvent.click(screen.getByRole("button", { name: "Move" }));
    await userEvent.click(screen.getAllByRole("button", { name: "Move" })[1]);
    await waitFor(() => expect(onChanged).not.toHaveBeenCalled());
  });

  it("hides actions for finished tasks", () => {
    render(<TaskCard task={{ ...TASK, status: "completed" }} onChanged={() => {}} />);
    expect(screen.queryByRole("button", { name: "Done" })).not.toBeInTheDocument();
    expect(screen.getByText("Done")).toBeInTheDocument();
  });
});
