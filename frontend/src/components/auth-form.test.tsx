import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { AuthForm } from "@/components/auth-form";
import { AuthProvider } from "@/lib/auth";
import { mockApi } from "@/test/utils";

const push = vi.fn();
vi.mock("next/navigation", () => ({ useRouter: () => ({ push, replace: push }) }));

const USER = {
  id: "00000000-0000-0000-0000-000000000001",
  email: "asha@example.com",
  display_name: "Asha",
  created_at: "2026-10-17T00:00:00Z",
};

function renderForm(mode: "login" | "register") {
  return render(
    <AuthProvider>
      <AuthForm mode={mode} />
    </AuthProvider>,
  );
}

describe("AuthForm", () => {
  beforeEach(() => push.mockReset());

  it("logs in and goes to the dashboard", async () => {
    let loggedIn = false;
    const { calls } = mockApi([
      { path: "/api/auth/me", status: () => (loggedIn ? 200 : 401), body: () => (loggedIn ? USER : {}) },
      {
        method: "POST",
        path: "/api/auth/login",
        body: () => {
          loggedIn = true;
          return { user: USER, expires_at: "2026-11-01T00:00:00Z" };
        },
      },
    ]);

    renderForm("login");
    await userEvent.type(screen.getByLabelText("Email"), "asha@example.com");
    await userEvent.type(screen.getByLabelText("Password"), "correct-horse-1");
    await userEvent.click(screen.getByRole("button", { name: "Sign in" }));

    await waitFor(() => expect(push).toHaveBeenCalledWith("/dashboard"));
    expect(calls.find((c) => c.path === "/api/auth/login")?.body).toEqual({
      email: "asha@example.com",
      password: "correct-horse-1",
    });
  });

  it("shows the backend's error message and stays on the page", async () => {
    mockApi([
      { path: "/api/auth/me", status: 401, body: {} },
      {
        method: "POST",
        path: "/api/auth/login",
        status: 401,
        body: { error: { code: "invalid_credentials", message: "Incorrect email or password" } },
      },
    ]);

    renderForm("login");
    await userEvent.type(screen.getByLabelText("Email"), "asha@example.com");
    await userEvent.type(screen.getByLabelText("Password"), "wrong-password");
    await userEvent.click(screen.getByRole("button", { name: "Sign in" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("Incorrect email or password");
    expect(push).not.toHaveBeenCalled();
  });

  it("asks for a name and enforces password length when registering", () => {
    mockApi([{ path: "/api/auth/me", status: 401, body: {} }]);
    renderForm("register");
    expect(screen.getByLabelText("Name")).toBeRequired();
    expect(screen.getByLabelText("Password")).toHaveAttribute("minLength", "8");
    expect(screen.getByRole("button", { name: "Create account" })).toBeInTheDocument();
  });

  it("shows the terms and privacy links only when registering", () => {
    mockApi([{ path: "/api/auth/me", status: 401, body: {} }]);
    const { unmount } = renderForm("register");
    expect(screen.getByText(/By creating an account you agree to the/)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Terms" })).toHaveAttribute("href", "/terms");
    expect(screen.getByRole("link", { name: "Privacy Policy" })).toHaveAttribute("href", "/privacy");
    expect(screen.queryByRole("checkbox")).not.toBeInTheDocument();
    unmount();

    renderForm("login");
    expect(screen.queryByText(/By creating an account/)).not.toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Terms" })).not.toBeInTheDocument();
  });
});
