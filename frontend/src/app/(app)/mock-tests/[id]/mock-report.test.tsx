import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { MockReport } from "./mock-route";

describe("MockReport", () => {
  it("shows score, timing issues, weak topics and follow-ups — and no outcome promises", () => {
    render(
      <MockReport
        report={{
          assessment_id: "a1",
          title: "Mock test: Physics",
          score: 0.7,
          correct: 7,
          answered: 8,
          total: 10,
          time_limit_seconds: 1200,
          time_used_seconds: 600,
          submitted_late: false,
          median_seconds_per_question: 60,
          per_topic: [
            { topic_id: "t1", topic_name: "Friction", correct: 0, answered: 2, total: 2, accuracy: 0, seconds: 30 },
            { topic_id: "t2", topic_name: "SI units", correct: 2, answered: 2, total: 2, accuracy: 1, seconds: 120 },
          ],
          strengths: ["SI units"],
          weak_topics: ["Friction"],
          timing_issues: ["2 questions left unanswered."],
          slow_questions: [],
          rushed_questions: [],
          error_categories: {},
          follow_ups: ["Practise Friction: targeted questions and a short recall quiz."],
          sources: { seeded: 10 },
          note: "A practice score, not a prediction of your exam result.",
        }}
      />,
    );
    expect(screen.getByText(/7 of 10 correct \(70%\)/)).toBeInTheDocument();
    expect(screen.getByText("2 questions left unanswered.")).toBeInTheDocument();
    expect(screen.getByText("Weak")).toBeInTheDocument();
    expect(screen.getByText(/Practise Friction/)).toBeInTheDocument();
    expect(screen.getByText(/not a prediction/)).toBeInTheDocument();
  });
});
