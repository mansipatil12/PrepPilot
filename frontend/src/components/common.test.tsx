import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { MasteryBadge } from "@/components/common";

describe("MasteryBadge", () => {
  it("labels thin evidence as provisional", () => {
    render(<MasteryBadge band="developing" value={0.6} provisional />);
    expect(screen.getByText(/Developing · 60%/)).toBeInTheDocument();
    expect(screen.getByText("(provisional)")).toBeInTheDocument();
  });

  it("doesn't invent a number for unassessed topics", () => {
    render(<MasteryBadge band="not_assessed" value={null} provisional />);
    expect(screen.getByText("Not assessed")).toBeInTheDocument();
    expect(screen.queryByText(/%/)).not.toBeInTheDocument();
    expect(screen.queryByText("(provisional)")).not.toBeInTheDocument();
  });
});
