import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { mockApi } from "@/test/utils";

import { MistakeCard } from "./mistake-card";

const MISTAKE = {
  id: "m1",
  status: "open" as const,
  topic_id: "t1",
  topic_name: "Friction",
  chapter_id: "c1",
  chapter_name: "Laws of Motion",
  subject_id: "s1",
  question_id: "q1",
  stem: "What is μs at the point of sliding?",
  difficulty: 3,
  options: [
    { id: "o1", text: "tan θ" },
    { id: "o2", text: "sin θ" },
  ],
  your_answer_id: "o2",
  correct_option_id: "o1",
  explanation: "mg sin θ = μs mg cos θ.",
  error_category: null,
  note: null,
  wrong_count: 2,
  first_wrong_at: "2026-11-02T09:00:00Z",
  last_wrong_at: "2026-11-02T09:00:00Z",
  reviewed_at: null,
  resolved_at: null,
  later_topic_accuracy: null,
};

describe("MistakeCard", () => {
  it("hides the answer while retrying and explains why a quick retry doesn't resolve it", async () => {
    mockApi([
      {
        method: "POST",
        path: "/api/mistakes/m1/retry",
        body: { correct: true, correct_option_id: "o1", explanation: "x", status: "reviewed", resolves_after: "2026-11-03T09:00:00Z" },
      },
    ]);
    const onChanged = vi.fn();
    render(<MistakeCard mistake={MISTAKE} onChanged={onChanged} />);
    expect(screen.getByText("✓ correct")).toBeInTheDocument();
    expect(screen.getByText("Wrong 2 times")).toBeInTheDocument();

    await userEvent.click(screen.getByRole("button", { name: "Try again" }));
    expect(screen.queryByText("✓ correct")).not.toBeInTheDocument();
    expect(screen.queryByText(MISTAKE.explanation)).not.toBeInTheDocument();

    await userEvent.click(screen.getByRole("button", { name: "tan θ" }));
    expect(await screen.findByRole("status")).toHaveTextContent("right again after a day");
    expect(onChanged).toHaveBeenCalledWith(expect.objectContaining({ status: "reviewed" }));
  });

  it("only sends an error category when the student picks one", async () => {
    const { calls } = mockApi([{ method: "POST", path: "/api/mistakes/m1/review", body: { ...MISTAKE, status: "reviewed" } }]);
    render(<MistakeCard mistake={MISTAKE} onChanged={() => {}} />);
    await userEvent.click(screen.getByRole("button", { name: "Mark reviewed" }));
    await waitFor(() => expect(calls).toHaveLength(1));
    expect(calls[0].body).toEqual({ error_category: null, note: "" });
  });
});
