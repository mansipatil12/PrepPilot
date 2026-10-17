import path from "node:path";

import AxeBuilder from "@axe-core/playwright";
import { expect, type Page } from "@playwright/test";

export const DEMO = { email: "demo@example.com", password: "demo-password-1" };
export const DEMO_STATE = path.join(__dirname, ".auth", "demo.json");
export const SCREENSHOTS = path.join(__dirname, "screenshots");
export const SEED_DIR = path.resolve(__dirname, "../../backend/app/seed");

/** Sign in through the real form. */
export async function signIn(page: Page, email = DEMO.email, password = DEMO.password) {
  await page.goto("/login");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill(password);
  await page.getByRole("button", { name: "Sign in" }).click();
  await page.waitForURL(/\/(dashboard|onboarding)/);
}

/** Serious and critical axe violations on the current page (WCAG 2.x A/AA rules). */
export async function seriousViolations(page: Page) {
  const results = await new AxeBuilder({ page })
    .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"])
    .analyze();
  return results.violations.filter((v) => v.impact === "serious" || v.impact === "critical");
}

export async function expectNoSeriousViolations(page: Page) {
  const violations = await seriousViolations(page);
  expect(
    violations.map((v) => `${v.id} (${v.impact}): ${v.nodes.length} × ${v.nodes[0]?.target.join(" ")}`),
  ).toEqual([]);
}
