import { render, screen, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { AppNav, isActive, NAV_GROUPS } from "@/components/app-nav";
import { config } from "@/proxy";

const pathname = vi.hoisted(() => ({ current: "/model-lab" }));
vi.mock("next/navigation", () => ({ usePathname: () => pathname.current }));

const hrefs = NAV_GROUPS.flatMap((g) => g.items.map((i) => i.href));

describe("NAV_GROUPS", () => {
  it("groups the pages by what the student is doing", () => {
    expect(NAV_GROUPS.map((g) => g.title)).toEqual(["Plan", "Learn", "Practice", "Insights", "Account"]);
    expect(new Set(hrefs).size).toBe(hrefs.length);
  });

  it("links every protected page except the ones reached from inside a flow", () => {
    const protectedRoots = config.matcher.map((m) => m.replace("/:path*", ""));
    // Onboarding runs once after sign-up; a lesson opens from Lessons; /exams redirects to the
    // study plan, and /weekly and /analytics to dashboard tabs.
    const reachedFromFlows = ["/onboarding", "/learn", "/exams", "/weekly", "/analytics"];
    expect(new Set(hrefs)).toEqual(new Set(protectedRoots.filter((r) => !reachedFromFlows.includes(r))));
  });
});

describe("isActive", () => {
  it("matches the page and its sub-pages, not look-alike prefixes", () => {
    expect(isActive("/syllabus", "/syllabus")).toBe(true);
    expect(isActive("/syllabus/graph", "/syllabus")).toBe(true);
    expect(isActive("/assessments/123", "/assessments")).toBe(true);
    expect(isActive("/mock-tests", "/mock")).toBe(false);
    expect(isActive(null, "/dashboard")).toBe(false);
  });
});

describe("AppNav", () => {
  it("marks exactly the current page", () => {
    pathname.current = "/model-lab";
    render(
      <nav aria-label="Main">
        <AppNav idPrefix="test" />
      </nav>,
    );
    const nav = screen.getByRole("navigation", { name: "Main" });
    expect(within(nav).getByRole("link", { name: "Model Lab" })).toHaveAttribute("aria-current", "page");
    expect(nav.querySelectorAll('[aria-current="page"]')).toHaveLength(1);
    expect(within(nav).getByRole("region", { name: "Insights" })).toBeInTheDocument();
    for (const label of ["Dashboard", "Ask my notes", "Handwritten notes"]) {
      expect(within(nav).getByRole("link", { name: label })).not.toHaveAttribute("aria-current");
    }
  });

  it("highlights the parent page on a sub-page", () => {
    pathname.current = "/assessments/abc";
    render(<AppNav idPrefix="test" />);
    expect(screen.getByRole("link", { name: "Diagnostics" })).toHaveAttribute("aria-current", "page");
  });
});
