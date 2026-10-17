import { expect, test } from "@playwright/test";

import { uniqueEmail } from "./support";

function isoInDays(days: number) {
  const d = new Date();
  d.setDate(d.getDate() + days);
  return d.toISOString().slice(0, 10);
}

test("a new student registers and completes onboarding", async ({ page }) => {
  test.setTimeout(120_000);
  await page.goto("/register");
  await page.getByLabel("Name").fill("Asha");
  await page.getByLabel("Email").fill(uniqueEmail("register"));
  await page.getByLabel("Password", { exact: true }).fill("a-good-password-1");
  await page.getByRole("button", { name: "Create account" }).click();

  // A new account has no setup yet, so the dashboard hands over to onboarding.
  await page.waitForURL(/\/onboarding$/);
  await expect(page.getByRole("heading", { level: 1, name: "About you" })).toBeVisible();
  await page.getByLabel("Academic level").fill("Class 12");
  await page.getByLabel("Board or university").fill("CBSE");
  await page.getByRole("button", { name: "Save and continue" }).click();

  await expect(page.getByRole("heading", { level: 1, name: "Syllabus" })).toBeVisible();
  await page.getByRole("button", { name: "Use the sample syllabus" }).click();
  await expect(page.getByRole("heading", { level: 2, name: "Physics" })).toBeVisible();
  await page.getByRole("button", { name: "Continue" }).click();

  await expect(page.getByRole("heading", { level: 1, name: "Exam dates" })).toBeVisible();
  const physics = page.getByLabel("Physics exam date");
  await physics.fill(isoInDays(30));
  await physics.blur();
  await expect(page.getByText("Physics exam date saved")).toBeVisible();
  await page.getByRole("button", { name: "Continue" }).click();

  await expect(page.getByRole("heading", { level: 1, name: "Study time" })).toBeVisible();
  await page.getByRole("button", { name: "Continue" }).click();

  await expect(page.getByRole("heading", { level: 1, name: "Self-check" })).toBeVisible();
  await page.getByRole("button", { name: "Finish setup" }).click();

  await page.waitForURL(/\/assessments$/);
  await expect(page.getByRole("heading", { level: 1, name: "Diagnostics" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Start diagnostic" }).first()).toBeVisible();
});
