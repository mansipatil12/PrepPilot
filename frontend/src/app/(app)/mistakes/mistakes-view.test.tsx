import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import { mockApi } from "@/test/utils";

import { MistakesView } from "./mistakes-view";

function mistake(id: string, subject: string, chapter: string, status = "open") {
  return {
    id,
    status,
    topic_id: `t-${id}`,
    topic_name: `Topic ${id}`,
    chapter_id: chapter,
    chapter_name: `Chapter ${chapter}`,
    subject_id: subject,
    question_id: `q-${id}`,
    stem: `Question ${id}`,
    difficulty: 2,
    options: [
      { id: "a", text: "A" },
      { id: "b", text: "B" },
    ],
    your_answer_id: "a",
    correct_option_id: "b",
    explanation: "Because.",
    error_category: null,
    note: null,
    wrong_count: 1,
    first_wrong_at: "2026-10-01T00:00:00Z",
    last_wrong_at: "2026-10-01T00:00:00Z",
    reviewed_at: null,
    later_topic_accuracy: null,
  };
}

describe("Mistake notebook filters", () => {
  it("offers the chosen subject's chapters and filters by chapter", async () => {
    mockApi([
      {
        path: "/api/mistakes",
        body: [
          mistake("1", "phy", "Motion"),
          mistake("2", "phy", "Motion"),
          mistake("3", "phy", "Heat"),
          mistake("4", "chem", "Atoms"),
        ],
      },
      { path: "/api/mistakes/patterns", body: {
          total: 4,
          unresolved: 4,
          resolved: 0,
          recurring_topics: [],
          repeated_questions: 0,
          categories: {},
          uncategorized: 4,
        } },
      {
        path: "/api/subjects",
        body: [
          { id: "phy", name: "Physics" },
          { id: "chem", name: "Chemistry" },
        ],
      },
    ]);
    const user = userEvent.setup();
    render(<MistakesView />);

    await screen.findByText("Question 1");
    expect(screen.queryByLabelText("Chapter")).not.toBeInTheDocument(); // needs a subject first

    await user.selectOptions(screen.getByLabelText("Subject"), "phy");
    const chapter = screen.getByLabelText("Chapter");
    expect(chapter).toHaveTextContent("Chapter Motion (2)");
    expect(chapter).toHaveTextContent("Chapter Heat (1)");
    expect(chapter).not.toHaveTextContent("Atoms");
    expect(screen.queryByText("Question 4")).not.toBeInTheDocument();

    await user.selectOptions(chapter, "Heat");
    expect(screen.getByText("Question 3")).toBeInTheDocument();
    expect(screen.queryByText("Question 1")).not.toBeInTheDocument();

    // Changing the subject clears the chapter filter.
    await user.selectOptions(screen.getByLabelText("Subject"), "chem");
    expect(screen.getByText("Question 4")).toBeInTheDocument();
    expect(screen.getByLabelText("Chapter")).toHaveValue("");
  });
});
