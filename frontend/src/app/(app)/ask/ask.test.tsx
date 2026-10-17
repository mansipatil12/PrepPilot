import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import { mockApi } from "@/test/utils";

import AskPage from "./page";

const material = (id: string, filename: string) => ({
  id,
  topic_id: null,
  filename,
  content_type: "text/markdown",
  size_bytes: 1000,
  extraction_status: "ok",
  extraction_error: null,
  extracted_chars: 900,
  page_count: 0,
  created_at: "2026-11-01T09:00:00Z",
  generated: [],
});

const ANSWER = {
  question: "What does TRACE stand for?",
  mode: "grounded",
  answer: "T is Trace the source [S1].",
  covered: true,
  citations: [
    { id: "S1", material_id: "m1", filename: "genai.md", page: null, section: "TRACE", snippet: "T stands for Trace the source.", score: 5 },
  ],
  retrieval: [],
  query_terms: ["trace", "stand"],
  materials_searched: 1,
  chunks_searched: 4,
  dropped_citations: [],
  without_notes: {
    answer: "TRACE stands for Test, Review, Analyse, Check, Evaluate.",
    available: true,
    provider: "anthropic",
    model: "claude-test",
    is_mock: false,
    label: "Answer without your notes, may be confidently wrong.",
    error: null,
  },
  provider: "anthropic",
  model: "claude-test",
  is_mock: false,
  ai_generated: true,
  labels: [],
};

describe("Ask my notes page", () => {
  it("sends the question, filter and compare flag, and shows both answers side by side", async () => {
    const { calls } = mockApi([
      { path: "/api/materials", body: [material("m1", "genai.md"), material("m2", "physics.md")] },
      { method: "POST", path: "/api/notes/ask", body: ANSWER },
    ]);
    render(<AskPage />);
    await userEvent.type(await screen.findByLabelText("Your question"), "What does TRACE stand for?");
    await userEvent.click(screen.getByLabelText("genai.md"));
    await userEvent.click(screen.getByLabelText(/Compare: also answer without my notes/));
    await userEvent.click(screen.getByRole("button", { name: "Ask" }));

    expect(await screen.findByText("From your notes")).toBeInTheDocument();
    expect(calls.at(-1)!.body).toEqual({
      question: "What does TRACE stand for?",
      material_ids: ["m1"],
      compare_without_notes: true,
    });
    expect(screen.getByRole("button", { name: "Source S1: genai.md, § TRACE" })).toBeInTheDocument();
    expect(screen.getByText("Without your notes")).toBeInTheDocument();
    expect(screen.getByText("Answer without your notes, may be confidently wrong.")).toBeInTheDocument();
    expect(screen.getByText(/Generative vs discriminative AI/)).toBeInTheDocument();
  });
});
