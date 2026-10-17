import { render, screen, within } from "@testing-library/react";
import type { ReactNode } from "react";
import { describe, expect, it, vi } from "vitest";

import Home from "@/app/page";
import PrivacyPage from "@/app/privacy/page";
import TermsPage from "@/app/terms/page";
import { AuthProvider } from "@/lib/auth";
import { mockApi } from "@/test/utils";

vi.mock("next/navigation", () => ({ useRouter: () => ({ push: vi.fn(), replace: vi.fn() }) }));

const USER = {
  id: "00000000-0000-0000-0000-000000000001",
  email: "asha@example.com",
  display_name: "Asha",
  created_at: "2026-10-17T00:00:00Z",
};

function renderPage(page: ReactNode, signedIn = false) {
  mockApi([{ path: "/api/auth/me", status: signedIn ? 200 : 401, body: signedIn ? USER : {} }]);
  return render(<AuthProvider>{page}</AuthProvider>);
}

describe("Landing page", () => {
  it("renders the headline and the sign-up and sign-in calls to action", () => {
    renderPage(<Home />);
    expect(
      screen.getByRole("heading", { level: 1, name: /adapts to what you can actually show you know/ }),
    ).toBeInTheDocument();
    const main = screen.getByRole("main");
    expect(within(main).getByRole("link", { name: "Sign up" })).toHaveAttribute("href", "/register");
    expect(within(main).getByRole("link", { name: "Sign in" })).toHaveAttribute("href", "/login");
  });

  it("explains the four AI features and SDG 4, and links to privacy and terms", () => {
    renderPage(<Home />);
    for (const name of [
      "The adaptive planner",
      "The next-question predictor",
      "Ask my notes",
      "Reading handwritten notes",
    ]) {
      expect(screen.getByRole("heading", { level: 3, name })).toBeInTheDocument();
    }
    expect(screen.getByRole("heading", { name: /SDG 4: Quality Education/ })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Read the full privacy policy" })).toHaveAttribute("href", "/privacy");

    const footer = screen.getByRole("contentinfo");
    expect(within(footer).getByText("A CBSE Class 12 Artificial Intelligence capstone project")).toBeInTheDocument();
    expect(within(footer).getByText("Team: [names]")).toBeInTheDocument();
    expect(within(footer).getByRole("link", { name: "Privacy Policy" })).toHaveAttribute("href", "/privacy");
    expect(within(footer).getByRole("link", { name: "Terms of Use" })).toHaveAttribute("href", "/terms");
  });

  it("makes no invented marketing claims", () => {
    const { container } = renderPage(<Home />);
    const text = container.textContent ?? "";
    for (const banned of [
      /testimonial/i,
      /trusted by/i,
      /\d[\d,]*\+?\s+(students|users|schools)/i,
      /\d+(\.\d+)?\s*%/,
      /accuracy/i,
      /\brated by\b|\bstars?\b|★|reviews/i,
      /award/i,
      /partner(s|ed)? with/i,
      /guarantee/i,
    ]) {
      expect(text).not.toMatch(banned);
    }
    expect(container.querySelector("img")).toBeNull();
  });

  it("offers the dashboard to a signed-in student", async () => {
    renderPage(<Home />, true);
    const links = await screen.findAllByRole("link", { name: "Go to dashboard" });
    expect(links[0]).toHaveAttribute("href", "/dashboard");
    expect(screen.queryByRole("link", { name: "Sign up" })).not.toBeInTheDocument();
  });
});

describe("Privacy policy", () => {
  it("shows the notice, date, contact placeholder and every section", () => {
    renderPage(<PrivacyPage />);
    expect(screen.getByRole("heading", { level: 1, name: "Privacy Policy" })).toBeInTheDocument();
    expect(screen.getByText(/This is a student project, not a commercial service/)).toBeInTheDocument();
    expect(screen.getByText("Last updated: 17 October 2026")).toBeInTheDocument();
    expect(screen.getAllByText("[team or school contact]").length).toBeGreaterThan(0);

    const toc = screen.getByRole("navigation", { name: "Contents" });
    for (const title of [
      "What we collect",
      "Why we use it",
      "How it is protected",
      "Services outside this app",
      "AI model training",
      "Cookies and browser storage",
      "Sharing links",
      "Keeping and deleting your data",
      "Children and age",
      "Where your data is stored",
      "Changes to this policy",
    ]) {
      const link = within(toc).getByRole("link", { name: title });
      const id = link.getAttribute("href")!.slice(1);
      expect(document.getElementById(id)).toHaveAccessibleName(new RegExp(title));
    }
    expect(screen.getByText(/Argon2id, a slow hash/)).toBeInTheDocument();
    expect(screen.getAllByText("aso_session").length).toBeGreaterThan(0);
  });
});

describe("Terms of use", () => {
  it("covers the AI disclaimer and the student-project notice", () => {
    renderPage(<TermsPage />);
    expect(screen.getByRole("heading", { level: 1, name: "Terms of Use" })).toBeInTheDocument();
    expect(screen.getByText(/This is a student project, not a commercial service/)).toBeInTheDocument();
    expect(screen.getByText(/They are not predictions or guarantees of/)).toBeInTheDocument();
    expect(screen.getByText(/never real past papers/)).toBeInTheDocument();
    expect(screen.getByText(/no\s+uptime guarantee/)).toBeInTheDocument();
  });
});
