import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeAll, describe, expect, it, vi } from "vitest";

import { NextAnswerCard } from "@/components/next-answer-card";
import { mockApi } from "@/test/utils";

import REPORT from "@/test/fixtures/ml_metrics_sample.json";
import { ModelLabView, QUESTION } from "./model-lab-view";

beforeAll(() => {
  // Recharts' ResponsiveContainer needs ResizeObserver, which jsdom lacks.
  vi.stubGlobal(
    "ResizeObserver",
    class {
      observe() {}
      unobserve() {}
      disconnect() {}
    },
  );
});

describe("Model Lab", () => {
  it("tells the story: question, synthetic label, comparison, fairness and conclusion", async () => {
    mockApi([{ path: "/api/ml/model-report", body: REPORT }]);
    render(<ModelLabView />);

    expect(await screen.findByRole("heading", { name: QUESTION })).toBeInTheDocument();
    expect(screen.getByRole("note")).toHaveTextContent("Synthetic data");
    expect(screen.getByText("These students are simulated")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Formula vs trained models" })).toBeInTheDocument();
    expect(await screen.findByRole("img", { name: /How each model scores/ }, { timeout: 15_000 })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Results by student group: Neural network (MLP)" })).toBeInTheDocument();
    expect(screen.getByRole("rowheader", { name: "weak students" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Best model: Neural network (MLP)" })).toBeInTheDocument();
    expect(screen.getByText(/compared with 0\.75 for the rule-based formula \(\+0\.07\)/)).toBeInTheDocument();
    expect(screen.getByText("TP ÷ (TP + FP)")).toBeInTheDocument();
  }, 20_000); // the charts load lazily, which is slow when the whole suite runs in parallel

  it("labels the confusion matrix in plain words for the selected model", async () => {
    mockApi([{ path: "/api/ml/model-report", body: REPORT }]);
    render(<ModelLabView />);

    const matrix = (await screen.findByRole("heading", { name: "Confusion matrix: Neural network (MLP)" })).closest("figure")!;
    const m = within(matrix);
    expect(m.getByRole("columnheader", { name: "Model predicted wrong" })).toBeInTheDocument();
    expect(m.getByRole("rowheader", { name: "Student was right" })).toBeInTheDocument();
    // [[TN, FP], [FN, TP]] = [[2364, 1380], [876, 4980]]
    for (const [words, n] of [
      ["Predicted wrong, was wrong", "2,364"],
      ["Predicted right, was wrong", "1,380"],
      ["Predicted wrong, was right", "876"],
      ["Predicted right, was right", "4,980"],
    ]) {
      const cell = m.getByText(words).closest("td")!;
      expect(cell).toHaveTextContent(n);
    }
    expect(m.getByText(/False positive \(FP\)/)).toBeInTheDocument();

    await userEvent.click(screen.getByRole("button", { name: "Rule-based formula" }));
    expect(screen.getByRole("button", { name: "Rule-based formula" })).toHaveAttribute("aria-pressed", "true");
    const baseline = screen.getByRole("heading", { name: "Confusion matrix: Rule-based formula" }).closest("figure")!;
    expect(within(baseline).getByText("Predicted right, was wrong").closest("td")).toHaveTextContent("1,600");
    expect(screen.getByText(/the formula is written by hand, not trained/)).toBeInTheDocument();
  });

  it("explains when no report exists yet", async () => {
    mockApi([
      {
        path: "/api/ml/model-report",
        status: 404,
        body: { error: { code: "model_report_unavailable", message: "No model report yet." } },
      },
    ]);
    render(<ModelLabView />);
    expect(await screen.findByRole("status")).toHaveTextContent("No model report yet");
  });
});

describe("NextAnswerCard", () => {
  it("shows advisory predictions, lowest first, with explanations and missing-data topics", async () => {
    const base = { subject_id: "s1", subject_name: "Physics", model_id: "baseline_formula", model_name: "Rule-based formula", is_fallback: true };
    mockApi([
      {
        path: "/api/ml/predictions",
        body: {
          note: "Advisory only: your plan is still made by the rule-based scheduler.",
          topics: [
            { ...base, topic_id: "t1", topic_name: "Optics", status: "predicted", graded_answers: 3, probability: 0.8, contributions: [], explanation: "About 80% chance. Raising it: your accuracy." },
            { ...base, topic_id: "t2", topic_name: "Waves", status: "predicted", graded_answers: 3, probability: 0.3, contributions: [], explanation: "About 30% chance. Lowering it: your accuracy." },
            { ...base, topic_id: "t3", topic_name: "Heat", status: "not_enough_data", graded_answers: 0, probability: null, model_id: null, model_name: null, is_fallback: null, contributions: [], explanation: "Not enough data yet." },
          ],
        },
      },
    ]);
    render(<NextAnswerCard />);
    expect(await screen.findByText(/still made by the rule-based scheduler/)).toBeInTheDocument();
    const items = screen.getAllByRole("listitem");
    expect(items[0]).toHaveTextContent("Waves");
    expect(items[0]).toHaveTextContent("30%");
    expect(items[1]).toHaveTextContent("Optics");
    expect(screen.queryByText("Heat")).not.toBeInTheDocument();
    expect(screen.getByText(/1 topic has not enough data yet/)).toBeInTheDocument();
    expect(screen.getByText("Formula fallback: no trained model yet")).toBeInTheDocument();
    expect(screen.getByText(/Lowering it: your accuracy/)).toBeInTheDocument();
  });
});
