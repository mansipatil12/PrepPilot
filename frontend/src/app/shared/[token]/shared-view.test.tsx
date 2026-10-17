import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { mockApi } from "@/test/utils";

import { SharedView } from "./shared-view";

vi.mock("next/navigation", () => ({ useParams: () => ({ token: "tok" }) }));

const VIEW = {
  student: "Asha",
  week_start: "2026-11-02",
  planned_minutes: 600,
  completed_minutes: 420,
  completion_rate: 0.7,
  days_studied: 5,
  goal_progress: 0.7,
  trend: [],
  scores_shared: false,
  assessments: null,
  note: "Shared privately by the student. It shows effort and consistency; scores are kept private.",
};

describe("SharedView", () => {
  it("shows effort and consistency but no scores unless shared", async () => {
    mockApi([{ path: "/api/shared/tok", body: VIEW }]);
    render(<SharedView />);
    expect(await screen.findByText("Asha's study week")).toBeInTheDocument();
    expect(screen.getByText("7 h")).toBeInTheDocument();
    expect(screen.queryByText("Quizzes this week")).not.toBeInTheDocument();
  });

  it("explains an inactive link", async () => {
    mockApi([{ path: "/api/shared/tok", status: 404, body: { error: { code: "not_found", message: "x" } } }]);
    render(<SharedView />);
    expect(await screen.findByText(/isn't active/)).toBeInTheDocument();
  });
});
