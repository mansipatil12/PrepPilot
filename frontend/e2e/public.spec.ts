import { expect, test } from "@playwright/test";

import { expectNoSeriousViolations, screenshot, type Theme } from "./support";

test.describe("public pages", () => {
  test("landing page explains the app and links to sign-up, privacy and terms", async ({ page }) => {
    await page.goto("/");
    await expect(page.getByRole("heading", { level: 1 })).toContainText("A study plan that adapts");
    await expect(page.getByRole("link", { name: "Sign up" })).toHaveAttribute("href", "/register");
    await expect(page.getByRole("heading", { name: "The AI inside, explained simply" })).toBeVisible();

    const footer = page.getByRole("contentinfo");
    await footer.getByRole("link", { name: "Privacy Policy" }).click();
    await expect(page).toHaveURL(/\/privacy$/);
    await expect(page.getByRole("heading", { level: 1, name: "Privacy Policy" })).toBeVisible();
    await expect(page.getByRole("navigation", { name: "Contents" })).toBeVisible();

    await page.getByRole("contentinfo").getByRole("link", { name: "Terms of Use" }).click();
    await expect(page).toHaveURL(/\/terms$/);
    await expect(page.getByRole("heading", { level: 1, name: "Terms of Use" })).toBeVisible();
  });

  test("the register page links to the terms and privacy policy it asks you to accept", async ({ page }) => {
    await page.goto("/register");
    const consent = page.getByText("By creating an account you agree to the");
    await expect(consent).toBeVisible();
    await expect(consent.getByRole("link", { name: "Terms" })).toHaveAttribute("href", "/terms");
    await expect(consent.getByRole("link", { name: "Privacy Policy" })).toHaveAttribute("href", "/privacy");
    await consent.getByRole("link", { name: "Privacy Policy" }).click();
    await expect(page.getByRole("heading", { level: 1, name: "Privacy Policy" })).toBeVisible();
  });

  test("signed-out visitors are sent to sign in, without seeing any app data", async ({ page }) => {
    await page.goto("/dashboard");
    await expect(page).toHaveURL(/\/login$/);
    await expect(page.getByRole("heading", { name: "Sign in" })).toBeVisible();
  });

  for (const theme of ["light", "dark"] as Theme[]) {
    test(`public pages pass axe and are screenshotted (${theme})`, async ({ page }) => {
      await page.emulateMedia({ colorScheme: theme });
      for (const [route, name] of [
        ["/", "landing"],
        ["/privacy", "privacy"],
        ["/terms", "terms"],
        ["/login", "login"],
        ["/register", "register"],
      ] as const) {
        await page.goto(route);
        await page.waitForLoadState("networkidle");
        await expectNoSeriousViolations(page);
        await screenshot(page, name, theme);
      }
    });
  }
});
