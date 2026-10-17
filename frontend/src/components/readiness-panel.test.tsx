import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { ReadinessPanel } from "@/components/readiness-panel";
import { mockApi } from "@/test/utils";

const OVERVIEW = {
  subjects: [
    {
      subject_id: "s1",
      subject_name: "Physics",
      exam_date: "2026-11-12",
      days_to_exam: 10,
      coverage: 0.5,
      mastery: null,
      readiness: 0,
      assessed_share: 0,
      provisional: true,
      evidence: ["3 of 6 topics completed"],
      limitations: ["100% of the syllabus (by weight) hasn't been assessed"],
      trend: [],
    },
  ],
  risk: {
    level: "high",
    signals: [{ key: "exam_unprepared", severity: "high", message: "Physics exam in 4 days with 6 of 6 topics weak or not yet assessed." }],
    recovery_recommended: true,
  },
  note: "Readiness is the share of the syllabus you've demonstrated. It is not a probability of passing.",
};

describe("ReadinessPanel", () => {
  it("shows coverage, mastery and readiness separately, flags provisional estimates and risk", async () => {
    mockApi([{ path: "/api/readiness", body: OVERVIEW }]);
    render(<ReadinessPanel />);
    expect(await screen.findByText("Syllabus covered")).toBeInTheDocument();
    expect(screen.getByText("Mastery of assessed topics")).toBeInTheDocument();
    expect(screen.getByText("Demonstrated readiness")).toBeInTheDocument();
    expect(screen.getByText("Provisional")).toBeInTheDocument();
    expect(screen.getByText("—")).toBeInTheDocument(); // no mastery number invented
    expect(screen.getByRole("status")).toHaveTextContent("High preparation risk");
    expect(screen.getByRole("link", { name: "See recovery options" })).toHaveAttribute("href", "/rescue");
    expect(screen.getByText(/not a probability of passing/)).toBeInTheDocument();
  });
});
