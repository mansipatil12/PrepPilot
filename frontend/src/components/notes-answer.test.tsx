import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import { AnswerLabels, CitedAnswer, RetrievalPanel } from "@/components/notes-answer";
import type { Schemas } from "@/lib/api/client";

const CITATIONS: Schemas["CitationOut"][] = [
  {
    id: "S1",
    material_id: "m1",
    filename: "genai.pdf",
    page: 4,
    section: null,
    snippet: "T stands for Trace the source: find where the claim came from.",
    score: 7.93,
  },
  {
    id: "S2",
    material_id: "m1",
    filename: "notes.md",
    page: null,
    section: "Hallucination",
    snippet: "A hallucination is when a generative model produces fluent but false text.",
    score: 3.1,
  },
];

const RESULT: Schemas["AskOut"] = {
  question: "What does TRACE stand for?",
  mode: "grounded",
  answer: "T is Trace the source [S1]. Models can hallucinate [S2][S9].",
  covered: true,
  citations: CITATIONS,
  retrieval: [
    {
      id: "S1",
      material_id: "m1",
      filename: "genai.pdf",
      page: 4,
      section: null,
      chunk_index: 3,
      text: "Ms. Iyer's TRACE checklist. T stands for Trace the source.",
      score: 7.93,
      matched_terms: ["trace", "stand"],
    },
  ],
  query_terms: ["trace", "stand"],
  materials_searched: 1,
  chunks_searched: 6,
  dropped_citations: [],
  without_notes: null,
  provider: "anthropic",
  model: "claude-test",
  is_mock: false,
  ai_generated: true,
  labels: ["AI-generated from your notes. Check the cited passages."],
};

describe("CitedAnswer", () => {
  it("turns [S1] markers into chips that reveal the snippet and page", async () => {
    render(<CitedAnswer answer={RESULT.answer} citations={CITATIONS} />);
    expect(screen.queryByText(/S9/)).not.toBeInTheDocument(); // unknown citation never shown
    const chip = screen.getByRole("button", { name: "Source S1: genai.pdf, p. 4" });
    expect(screen.queryByText(/find where the claim came from/)).not.toBeInTheDocument();

    await userEvent.click(chip);
    expect(chip).toHaveAttribute("aria-pressed", "true");
    const quote = screen.getByText(/find where the claim came from/).closest("blockquote")!;
    expect(within(quote).getByText(/genai\.pdf · p\. 4 · BM25 7\.93/)).toBeInTheDocument();

    await userEvent.click(screen.getByRole("button", { name: "Source S2: notes.md, § Hallucination" }));
    expect(screen.getByText(/fluent but false text/)).toBeInTheDocument();
    expect(screen.queryByText(/find where the claim came from/)).not.toBeInTheDocument();
  });
});

describe("AnswerLabels and RetrievalPanel", () => {
  it("labels AI output and shows BM25 scores with matched terms", () => {
    render(
      <>
        <AnswerLabels result={RESULT} />
        <RetrievalPanel result={RESULT} />
      </>,
    );
    expect(screen.getByText("AI-generated · claude-test")).toBeInTheDocument();
    expect(screen.getByText("Found in your notes")).toBeInTheDocument();
    expect(screen.getByText("Show how it found this")).toBeInTheDocument();
    expect(screen.getByText("BM25 7.93")).toBeInTheDocument();
    expect(screen.getByText("Matched: trace, stand")).toBeInTheDocument();
    expect(screen.getByText(/Searched 6 chunks from 1 file\./)).toBeInTheDocument();
  });

  it("labels the no-AI extractive fallback", () => {
    render(<AnswerLabels result={{ ...RESULT, ai_generated: false, is_mock: true, model: null, mode: "extractive" }} />);
    expect(screen.getByText("Extract from your notes (no AI)")).toBeInTheDocument();
    expect(screen.getByText("Demo mode: no AI configured")).toBeInTheDocument();
  });
});
