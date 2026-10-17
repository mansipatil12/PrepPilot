import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { mockApi } from "@/test/utils";

import RescuePage from "./page";

vi.mock("next/navigation", () => ({ useRouter: () => ({ push: vi.fn() }) }));

const STATUS = {
  recommended: false,
  level: "low",
  signals: [],
  thresholds: {},
  modes: [
    { mode: "balanced", description: "Balanced: spreads effort." },
    { mode: "max_attainable", description: "Maximum attainable: goes for the biggest gains." },
  ],
  pending: [],
};

describe("Rescue page", () => {
  it("creates a quick session that fits the chosen minutes", async () => {
    const { calls } = mockApi([
      { path: "/api/study-plans/recovery", body: STATUS },
      {
        method: "POST",
        path: "/api/rescue-sessions",
        status: 201,
        body: {
          id: "r1",
          minutes: 15,
          planned_minutes: 15,
          items: [
            { kind: "recall", title: "Quick recall: Friction", minutes: 5, instructions: "Write what you remember." },
            { kind: "questions", title: "Quick questions: Friction", minutes: 6, instructions: "Answer these.", assessment_id: "a1" },
          ],
          assessment_id: "a1",
          created_at: "2026-11-02T09:00:00Z",
          completed_at: null,
          outcome: {},
        },
      },
    ]);
    render(<RescuePage />);
    await userEvent.click(await screen.findByRole("button", { name: "15 minutes" }));
    expect(await screen.findByText("Quick recall: Friction")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Answer the questions" })).toHaveAttribute("href", "/assessments/a1");
    await waitFor(() => expect(calls.find((c) => c.path === "/api/rescue-sessions")?.body).toEqual({ minutes: 15 }));
    expect(screen.getByText("Your plan looks manageable")).toBeInTheDocument();
  });
});
