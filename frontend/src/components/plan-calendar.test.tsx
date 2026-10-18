import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { PlanCalendar } from "@/components/plan-calendar";
import type { Schemas } from "@/lib/api/client";

type Plan = Schemas["PlanOut"];
type Task = Schemas["TaskOut"];

function task(over: Partial<Task>): Task {
  return {
    id: "t1",
    date: "2026-10-20",
    sequence: 0,
    subject_id: "s1",
    subject_name: "Physics",
    topic_id: null,
    title: "Newton's laws of motion",
    activity_type: "practice_questions",
    screen_free: false,
    duration_minutes: 45,
    priority_score: 0.9,
    priority_level: "high",
    status: "pending",
    reason: "Weak topic with an exam in 3 weeks.",
    expected_outcome: "Score 70% on a short quiz.",
    completed_at: null,
    actual_minutes: null,
    original_date: null,
    ...over,
  } as Task;
}

const plan = {
  start_date: "2026-10-19",
  end_date: "2026-10-30",
  days: [
    {
      date: "2026-10-20",
      capacity_minutes: 120,
      planned_minutes: 75,
      note: null,
      tasks: [task({}), task({ id: "t2", title: "Friction", duration_minutes: 30, subject_name: "Maths", reason: "Prerequisite for later topics.", expected_outcome: "Solve 5 numericals." })],
    },
  ],
} as unknown as Plan;

describe("PlanCalendar", () => {
  beforeEach(() => {
    vi.useFakeTimers({ toFake: ["Date"] });
    vi.setSystemTime(new Date(2026, 9, 20, 9, 0));
  });
  afterEach(() => vi.useRealTimers());

  it("shows the month with each task's details in the day's hover card", () => {
    render(<PlanCalendar plan={plan} onChanged={() => {}} />);
    expect(screen.getByRole("heading", { name: /October 2026/ })).toBeInTheDocument();
    const day = screen.getByRole("button", { name: /Tuesday.*2 tasks, 1 h 15 min/ });
    expect(day).toHaveTextContent("Newton's laws of motion");
    const card = screen.getByRole("tooltip");
    expect(within(card).getByText("Weak topic with an exam in 3 weeks.")).toBeInTheDocument();
    expect(within(card).getByText(/Score 70% on a short quiz/)).toBeInTheDocument();
    expect(within(card).getByText("Friction")).toBeInTheDocument();
  });

  it("switches to week and day views, and the day view has the task actions", async () => {
    const user = userEvent.setup();
    render(<PlanCalendar plan={plan} onChanged={() => {}} />);
    await user.click(screen.getByRole("button", { name: "Week" }));
    expect(screen.getByRole("region", { name: /Tuesday/ })).toHaveTextContent("Friction");
    await user.click(screen.getByRole("button", { name: "Day" }));
    expect(screen.getAllByRole("button", { name: "Done" })).toHaveLength(2);
    await user.click(screen.getByRole("button", { name: "Next day" }));
    expect(screen.getByText(/Nothing planned for/)).toBeInTheDocument();
  });

  it("opens a day from the month grid", async () => {
    const user = userEvent.setup();
    render(<PlanCalendar plan={plan} onChanged={() => {}} />);
    await user.click(screen.getByRole("button", { name: /Tuesday.*2 tasks/ }));
    expect(screen.getByRole("button", { name: "Day", pressed: true })).toBeInTheDocument();
    expect(screen.getAllByRole("article")).toHaveLength(2);
  });
});
