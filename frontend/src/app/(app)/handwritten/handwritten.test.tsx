import { fireEvent, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { HandwrittenResult, type HandwrittenOut } from "./handwritten-result";
import { HandwrittenView } from "./handwritten-view";

const stage = (key: HandwrittenOut["stages"][number]["key"], cv_stage: HandwrittenOut["stages"][number]["cv_stage"], title: string) => ({
  key,
  cv_stage,
  title,
  explanation: `${title} explained.`,
  image_png_base64: "iVBORw0KGgo=",
});

const RESULT: HandwrittenOut = {
  stages: [
    stage("original", "acquisition", "1. Acquisition"),
    stage("greyscale", "preprocessing", "2. Greyscale, resize, denoise"),
    stage("thresholded", "preprocessing", "3. Adaptive threshold"),
    stage("deskewed", "preprocessing", "4. Deskew"),
    stage("words", "feature_extraction", "Feature extraction"),
  ],
  text: "Newtons laws\nforce equals mass",
  words: [
    { text: "Newtons", confidence: 91, line: 0, low_confidence: false },
    { text: "lgws", confidence: 41, line: 0, low_confidence: true },
    { text: "force", confidence: 95, line: 1, low_confidence: false },
    { text: "equals", confidence: 88, line: 1, low_confidence: false },
    { text: "mass", confidence: 90, line: 1, low_confidence: false },
  ],
  mean_confidence: 81,
  low_confidence_threshold: 60,
  skew_angle_degrees: -4,
  image_width: 1400,
  image_height: 700,
  topic: { id: "t1", name: "Newton's laws of motion" },
  terms_from: "topic",
  covered_terms: [
    { term: "Force", source: "topic description", score: 1, matched_text: "force" },
    { term: "mass", source: "topic description", score: 1, matched_text: "mass" },
  ],
  missing_terms: [{ term: "apparent weight", source: "topic description", score: 0.4, matched_text: null }],
  coverage: 0.67,
  match_threshold: 0.8,
  engine: "tesseract 5.5.3",
  stored: false,
  material_id: null,
  labels: ["Privacy: your photo is processed in memory and not stored unless you choose to save it."],
};

describe("Handwritten notes result", () => {
  it("shows the four-stage strip, highlighted unsure words and term chips", () => {
    render(<HandwrittenResult result={RESULT} />);

    const strip = screen.getByRole("list", { name: "How the machine sees your notes" });
    const steps = within(strip).getAllByRole("listitem");
    expect(steps).toHaveLength(4);
    expect(within(steps[0]).getByText("Acquisition")).toBeInTheDocument();
    expect(within(steps[3]).getByRole("heading", { name: "4. Deskew" })).toBeInTheDocument();
    expect(within(strip).getAllByRole("img")).toHaveLength(4);
    expect(within(strip).getAllByRole("img")[0]).toHaveAttribute("src", "data:image/png;base64,iVBORw0KGgo=");

    const text = screen.getByLabelText("Recognised text");
    const marked = text.querySelectorAll("mark");
    expect(marked).toHaveLength(1);
    expect(marked[0]).toHaveTextContent("lgws");
    expect(marked[0]).toHaveAttribute("title", "Confidence 41%");
    expect(screen.getByText(/1 highlighted word had less than 60% confidence/)).toBeInTheDocument();
    expect(screen.getByText(/average confidence 81% · rotated -4°/)).toBeInTheDocument();

    const covered = screen.getByRole("list", { name: "Covered terms" });
    expect(within(covered).getByText("Force")).toBeInTheDocument();
    expect(within(covered).getByText("mass")).toBeInTheDocument();
    const missing = screen.getByRole("list", { name: "Missing terms" });
    expect(within(missing).getByText("apparent weight")).toBeInTheDocument();
    expect(screen.getByText(/You covered/)).toHaveTextContent("You covered 2 of 3 key terms from the topic “Newton's laws of motion”.");
    expect(screen.getByText(/Privacy: your photo is processed in memory/)).toBeInTheDocument();
  });

  it("asks for a topic or terms when there were none to check", () => {
    render(<HandwrittenResult result={{ ...RESULT, terms_from: "none", covered_terms: [], missing_terms: [], coverage: null }} />);
    expect(screen.getByText(/Pick a topic or type some key terms/)).toBeInTheDocument();
    expect(screen.queryByRole("list", { name: "Covered terms" })).not.toBeInTheDocument();
  });
});

describe("Handwritten notes page", () => {
  it("uploads the photo with the topic and opt-in flag, then shows the result", async () => {
    const sent: FormData[] = [];
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
        const url = input instanceof Request ? input.url : String(input);
        if (url.endsWith("/api/syllabus")) {
          const subjects = [
            { id: "s1", name: "Physics", chapters: [{ id: "c1", name: "Laws of Motion", topics: [{ id: "t1", name: "Newton's laws of motion" }] }] },
          ];
          return new Response(JSON.stringify({ subjects }), { status: 200, headers: { "Content-Type": "application/json" } });
        }
        sent.push(init?.body as FormData);
        return new Response(JSON.stringify(RESULT), { status: 200, headers: { "Content-Type": "application/json" } });
      }),
    );
    render(<HandwrittenView />);
    const file = new File([new Uint8Array([0x89, 0x50])], "notes.png", { type: "image/png" });
    await userEvent.upload(await screen.findByLabelText("Photo of your notes"), file);
    await userEvent.selectOptions(screen.getByLabelText("Topic"), "t1");
    // jsdom's required-field check can't see files added by userEvent.upload, so submit directly.
    fireEvent.submit(screen.getByRole("button", { name: "Read my notes" }).closest("form")!);

    expect(await screen.findByText("How the machine sees your notes")).toBeInTheDocument();
    expect(sent).toHaveLength(1);
    expect(sent[0].get("topic_id")).toBe("t1");
    expect(sent[0].get("save_photo")).toBe("false");
    expect(sent[0].has("key_terms")).toBe(false);
    expect(sent[0].has("image")).toBe(true); // jsdom sends an empty file part; the browser sends the photo
    expect(screen.getByRole("heading", { name: "Ethics and privacy" })).toBeInTheDocument();
  });
});
