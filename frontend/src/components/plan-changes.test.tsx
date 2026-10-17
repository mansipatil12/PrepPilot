import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { PlanChanges } from "@/components/plan-changes";

describe("PlanChanges", () => {
  it("explains what changed, by how much, and why", () => {
    render(
      <PlanChanges
        trigger="assessment_submitted"
        summary="From Tue 03 Nov: 1 topic got more time and 1 got less."
        details={[
          { topic_id: "a", topic_name: "Friction", before_minutes: 60, after_minutes: 110, reason: "mastery 50% → 20% after your quiz, so more practice" },
          { topic_id: "b", topic_name: "SI units", before_minutes: 75, after_minutes: 30, reason: "mastery 50% → 85% after your quiz, so less time needed" },
        ]}
      />,
    );
    expect(screen.getByRole("heading")).toHaveTextContent("Your plan was updated after your latest results");
    expect(screen.getByText("+50 min")).toBeInTheDocument();
    expect(screen.getByText("−45 min")).toBeInTheDocument();
    expect(screen.getByText(/so more practice/)).toBeInTheDocument();
  });

  it("renders nothing without a change summary", () => {
    const { container } = render(<PlanChanges summary={null} details={[]} />);
    expect(container).toBeEmptyDOMElement();
  });
});
