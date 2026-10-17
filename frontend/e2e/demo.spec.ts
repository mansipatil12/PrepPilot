import path from "node:path";

import { expect, test } from "@playwright/test";

import { DEMO_STATE, SEED_DIR } from "./support";

test.use({ storageState: DEMO_STATE });

test("the demo student's dashboard shows today's plan and the prediction card", async ({ page }) => {
  await page.goto("/dashboard");
  await expect(page.getByRole("heading", { name: "Today", exact: true })).toBeVisible();
  const card = page.getByRole("heading", { name: "Chance you'll get the next question right" });
  await expect(card).toBeVisible();
  // The navigation marks where you are.
  await expect(page.getByRole("navigation", { name: "Main" }).getByRole("link", { name: "Dashboard" })).toHaveAttribute(
    "aria-current",
    "page",
  );
});

test("Model Lab renders its charts and the confusion matrix", async ({ page }) => {
  await page.goto("/model-lab");
  await expect(page.getByRole("heading", { name: "Formula vs trained models" })).toBeVisible();
  // Charts load lazily; each one is an image with a data table behind it.
  const comparison = page.getByRole("img", { name: /How each model scores/ });
  await expect(comparison).toBeVisible();
  await expect(comparison.locator(".recharts-bar-rectangle").first()).toBeVisible();
  await expect(page.getByRole("heading", { name: /^Confusion matrix: / })).toBeVisible();
  const matrix = page.getByRole("heading", { name: /^Confusion matrix: / }).locator("xpath=ancestor::figure[1]");
  await expect(matrix.getByRole("columnheader", { name: "Model predicted wrong" })).toBeVisible();
  await expect(matrix.getByRole("rowheader", { name: "Student was right" })).toBeVisible();
  await expect(matrix.getByText(/False positive \(FP\)/)).toBeVisible();
});

test("Ask my notes answers from uploaded notes with a TRACE citation", async ({ page }) => {
  await page.goto("/materials");
  await page.locator('input[type="file"][name="file"]').setInputFiles(path.join(SEED_DIR, "sample_notes_generative_ai.md"));
  await page.getByRole("button", { name: /^upload/i }).click();
  await expect(page.getByRole("heading", { name: "sample_notes_generative_ai.md" }).first()).toBeVisible({ timeout: 20_000 });

  await page.getByRole("navigation", { name: "Main" }).getByRole("link", { name: "Ask my notes" }).click();
  await page.getByRole("textbox", { name: /your question/i }).fill("What does Ms. Iyer's TRACE checklist stand for?");
  await page.getByRole("button", { name: "Ask", exact: true }).click();

  const answer = page.getByRole("region", { name: "Answer" });
  await expect(answer.getByRole("heading", { name: "From your notes" })).toBeVisible({ timeout: 20_000 });
  await expect(answer.getByRole("button", { name: /^Source S\d+: sample_notes_generative_ai\.md/ }).first()).toBeVisible();
  await expect(answer).toContainText("TRACE");

  await answer.getByText("Show how it found this").click();
  await expect(answer.locator("details[open]")).toBeVisible();
});

test("handwritten notes show four stages plus covered and missing terms", async ({ page }) => {
  await page.goto("/handwritten");
  await page.getByLabel(/photo of your notes/i).setInputFiles(path.join(SEED_DIR, "handwritten_notes_sample.jpg"));
  await page.getByRole("combobox", { name: /topic/i }).selectOption({ label: "Newton's laws of motion" });
  await page.getByRole("button", { name: /read my notes/i }).click();

  const stages = page.getByRole("list", { name: "How the machine sees your notes" });
  await expect(stages).toBeVisible({ timeout: 60_000 });
  await expect(stages.getByRole("listitem")).toHaveCount(4);
  await expect(page.getByRole("list", { name: "Covered terms" })).toBeVisible();
  await expect(page.getByRole("list", { name: "Missing terms" })).toBeVisible();
});

test("the planner shows the day-wise plan", async ({ page }) => {
  await page.goto("/planner");
  await expect(page.getByRole("heading", { name: "Study plan", level: 1 })).toBeVisible();
  await expect(page.getByRole("button", { name: /regenerate/i }).first()).toBeVisible();
});

test("a diagnostic can be taken from start to results", async ({ page }) => {
  test.setTimeout(120_000);
  await page.goto("/assessments");
  await expect(page.getByRole("heading", { name: "Diagnostics", level: 1 })).toBeVisible();
  const start = page.getByRole("button", { name: /^(Start diagnostic|Resume)/ }).first();
  await start.click();
  await page.waitForURL(/\/assessments\/[0-9a-f-]+$/);

  const progress = page.getByText(/^Question \d+ of (\d+)/);
  await expect(progress).toBeVisible();
  const total = Number((await progress.textContent())!.match(/of (\d+)/)![1]);
  for (let i = 0; i < total; i++) {
    await page.getByRole("group", { name: "Choose one answer" }).getByRole("radio").first().check();
    if (i < total - 1) await page.getByRole("button", { name: "Next" }).click();
  }
  await page.getByRole("button", { name: "Submit answers" }).click();
  await expect(page.getByRole("heading", { level: 1, name: /: results$/ })).toBeVisible({ timeout: 20_000 });
  await expect(page.getByRole("heading", { name: "By topic" })).toBeVisible();
});
