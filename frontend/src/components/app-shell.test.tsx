import { render, screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { AppShell } from "@/components/app-shell";
import { AuthProvider } from "@/lib/auth";
import { mockApi } from "@/test/utils";

const router = vi.hoisted(() => ({ replace: vi.fn(), push: vi.fn(), prefetch: vi.fn() }));
vi.mock("next/navigation", () => ({ useRouter: () => router, usePathname: () => "/dashboard" }));

describe("AppShell", () => {
  it("renders the navigation and page at once, then sends a signed-out visitor to sign in", async () => {
    const { calls } = mockApi([{ path: "/api/auth/me", status: 401, body: { error: { code: "unauthorized" } } }]);
    render(
      <AuthProvider>
        <AppShell>
          <p>Page skeleton</p>
        </AppShell>
      </AuthProvider>,
    );
    // Nothing waits for the session check: shell and page skeleton are there straight away.
    expect(screen.getAllByRole("navigation", { name: "Main" }).length).toBeGreaterThan(0);
    expect(screen.getByText("Page skeleton")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Sign out" })).toBeDisabled();

    await waitFor(() => expect(router.replace).toHaveBeenCalledWith("/login"));
    // The only request made was the session check: no student data was asked for.
    expect(calls.map((c) => c.path)).toEqual(["/api/auth/me"]);
  });

  it("shows who is signed in and links the policies in the footer", async () => {
    mockApi([
      { path: "/api/auth/me", body: { id: "u1", email: "asha@example.com", display_name: "Asha" } },
      { path: "/api/providers/status", body: [] },
      { path: "/api/study-streak", body: { current_streak: 3, longest_streak: 5, studied_today: true, days: [] } },
    ]);
    render(
      <AuthProvider>
        <AppShell>
          <p>Page</p>
        </AppShell>
      </AuthProvider>,
    );
    expect(await screen.findByText("Asha")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Sign out" })).toBeEnabled();
    // The streak counter is on every signed-in page (one in the header on phones, one on wide screens).
    expect((await screen.findAllByRole("button", { name: /Study streak: 3 days/ })).length).toBeGreaterThan(0);
    const footer = screen.getByRole("contentinfo");
    expect(within(footer).getByRole("link", { name: "Privacy" })).toHaveAttribute("href", "/privacy");
    expect(within(footer).getByRole("link", { name: "Terms" })).toHaveAttribute("href", "/terms");
  });
});
