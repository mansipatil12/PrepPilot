import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { StreakChip } from "@/components/streak-chip";
import { clearQueryCache } from "@/lib/query-cache";
import { mockApi } from "@/test/utils";

describe("StreakChip", () => {
  beforeEach(() => {
    vi.useFakeTimers({ toFake: ["Date"] });
    vi.setSystemTime(new Date(2026, 10, 2, 9, 0)); // 2 Nov 2026
    clearQueryCache();
  });
  afterEach(() => vi.useRealTimers());

  it("shows the streak and, when opened, a flame on each day studied", async () => {
    mockApi([
      {
        path: "/api/study-streak",
        body: { current_streak: 2, longest_streak: 4, studied_today: true, days: ["2026-11-01", "2026-11-02", "2026-10-20"] },
      },
    ]);
    const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime });
    render(<StreakChip />);

    await user.click(await screen.findByRole("button", { name: /Study streak: 2 days/ }));
    expect(screen.getByText("2-day streak")).toBeInTheDocument();
    expect(screen.getByText(/Longest: 4 days/)).toBeInTheDocument();

    const grid = screen.getByRole("grid", { name: "Days you studied" });
    const studied = within(grid).getAllByRole("gridcell", { name: /: studied/ });
    expect(studied).toHaveLength(2); // 1 and 2 Nov are in view; 20 Oct is in the previous month
    expect(within(grid).getByRole("gridcell", { name: /\(today\)/ })).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Previous month" }));
    expect(within(screen.getByRole("grid", { name: "Days you studied" })).getAllByRole("gridcell", { name: /: studied/ })).toHaveLength(2); // 20 Oct, and 1 Nov shown in October's last week
  });

  it("renders nothing until the streak has loaded", () => {
    mockApi([{ path: "/api/study-streak", body: { current_streak: 0, longest_streak: 0, studied_today: false, days: [] } }]);
    const { container } = render(<StreakChip />);
    expect(container).toBeEmptyDOMElement();
  });
});
