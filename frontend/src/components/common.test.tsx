import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { EmptyState, MasteryBadge, PageSkeleton } from "@/components/common";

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

describe("EmptyState", () => {
  it("says what the area is for and offers the next step", () => {
    render(
      <EmptyState title="No materials yet" action={<a href="/materials">Upload notes</a>}>
        Upload a file to get started.
      </EmptyState>,
    );
    expect(screen.getByRole("heading", { name: "No materials yet" })).toBeInTheDocument();
    expect(screen.getByText("Upload a file to get started.")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Upload notes" })).toHaveAttribute("href", "/materials");
  });
});

describe("PageSkeleton", () => {
  it("shows the real page title while the data area is a placeholder", () => {
    const { container } = render(<PageSkeleton title="Study plan" />);
    expect(screen.getByRole("heading", { level: 1, name: "Study plan" })).toBeInTheDocument();
    expect(container.querySelector('[aria-busy="true"]')).toBeInTheDocument();
    expect(screen.getByText("Loading…")).toHaveClass("sr-only");
  });
});
