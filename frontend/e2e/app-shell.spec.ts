import { expect, test, type Page } from "@playwright/test";

import { DEMO_STATE, expectNoSeriousViolations, screenshot, settle, signIn, type Theme } from "./support";

/** Every signed-in page in the navigation, with its h1. */
const NAV: [label: string, href: string, h1: RegExp][] = [
  ["Dashboard", "/dashboard", /^Good (morning|afternoon|evening)|^Hi\b|Today|Dashboard/],
  ["Study plan", "/planner", /^Study plan$/],
  ["Exam dates", "/exams", /^Exams?/],
  ["Revision", "/revision", /^Spaced revision$/],
  ["Exam rescue", "/rescue", /^Exam rescue$/],
  ["Syllabus", "/syllabus", /^Syllabus$/],
  ["Lessons", "/resources", /^Learning resources$/],
  ["Materials", "/materials", /^Study materials$/],
  ["Ask my notes", "/ask", /^Ask my notes$/],
  ["Handwritten notes", "/handwritten", /^Read my handwritten notes$/],
  ["Diagnostics", "/assessments", /^Diagnostics$/],
  ["Mistake notebook", "/mistakes", /^Mistake notebook$/],
  ["Mock tests", "/mock-tests", /^Mock tests$/],
  ["Past papers", "/past-papers", /^Past papers$/],
  ["Weekly review", "/weekly", /^Weekly review/],
  ["Analytics", "/analytics", /^Analytics$/],
  ["Model Lab", "/model-lab", /^Model Lab$/],
  ["Settings", "/settings", /^Settings$/],
  ["Account and devices", "/account", /^Account/],
];

const html = (page: Page) => page.locator("html");

test.describe("signed in", () => {
  test.use({ storageState: DEMO_STATE });

  test("every page in the navigation is one click away and marked as current", async ({ page }) => {
    test.setTimeout(120_000);
    await page.goto("/dashboard");
    const nav = page.getByRole("navigation", { name: "Main" });
    for (const [label, href, h1] of NAV) {
      await nav.getByRole("link", { name: label, exact: true }).click();
      await page.waitForURL(`**${href}`);
      await expect(page.getByRole("heading", { level: 1 }).first()).toHaveText(h1, { timeout: 15_000 });
      await expect(nav.getByRole("link", { name: label, exact: true })).toHaveAttribute("aria-current", "page");
      await expect(nav.locator('[aria-current="page"]')).toHaveCount(1);
    }
    // The app footer links to the policies.
    const footer = page.getByRole("contentinfo");
    await expect(footer.getByRole("link", { name: "Privacy" })).toHaveAttribute("href", "/privacy");
    await expect(footer.getByRole("link", { name: "Terms" })).toHaveAttribute("href", "/terms");
  });

  test("the theme choice persists across reloads and is applied before the page's JavaScript runs", async ({ page }) => {
    await page.goto("/dashboard");
    const themes = page.getByRole("radiogroup", { name: "Colour theme" });
    await themes.getByRole("radio", { name: "Dark" }).click();
    await expect(html(page)).toHaveClass(/\bdark\b/);
    await expect(themes.getByRole("radio", { name: "Dark" })).toHaveAttribute("aria-checked", "true");
    expect(await page.evaluate(() => localStorage.getItem("theme"))).toBe("dark");

    await page.reload();
    await expect(html(page)).toHaveClass(/\bdark\b/);
    await expect(themes.getByRole("radio", { name: "Dark" })).toHaveAttribute("aria-checked", "true");

    // No flash: with the app's JavaScript blocked, the inline theme script still sets the class.
    await page.route("**/_next/static/chunks/**", (route) => route.abort());
    await page.reload({ waitUntil: "domcontentloaded" });
    await expect(html(page)).toHaveClass(/\bdark\b/);
    await page.unroute("**/_next/static/chunks/**");

    // "System" follows the device.
    await page.reload();
    await themes.getByRole("radio", { name: "System" }).click();
    await page.emulateMedia({ colorScheme: "light" });
    await expect(html(page)).not.toHaveClass(/\bdark\b/);
    await page.emulateMedia({ colorScheme: "dark" });
    await expect(html(page)).toHaveClass(/\bdark\b/);
    expect(await page.evaluate(() => localStorage.getItem("theme"))).toBe("system");
  });

  test("Ask my notes points to Materials when there are no notes yet", async ({ page }) => {
    await page.route("**/api/materials", (route) =>
      route.request().method() === "GET" ? route.fulfill({ json: [] }) : route.continue(),
    );
    await page.goto("/ask");
    await expect(page.getByRole("heading", { name: "Upload your notes first" })).toBeVisible();
    await page.getByRole("link", { name: "Upload notes" }).click();
    await expect(page).toHaveURL(/\/materials$/);
  });

  test.describe("on a phone (390px)", () => {
    test.use({ viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true });

    test("the menu opens, lists every page, navigates and closes", async ({ page }) => {
      await page.goto("/dashboard");
      await expect(page.getByRole("heading", { name: "Today", exact: true })).toBeVisible();
      expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);

      await page.getByRole("button", { name: "Menu" }).click();
      const drawer = page.getByRole("dialog", { name: "Menu" });
      await expect(drawer).toBeVisible();
      for (const [label] of NAV) await expect(drawer.getByRole("link", { name: label, exact: true })).toBeVisible();
      await expect(drawer.getByRole("radiogroup", { name: "Colour theme" })).toBeVisible();
      await screenshot(page, "mobile-menu", "light");

      await drawer.getByRole("link", { name: "Model Lab", exact: true }).click();
      await page.waitForURL("**/model-lab");
      await expect(drawer).toBeHidden();
      await expect(page.getByRole("heading", { level: 1, name: "Model Lab" })).toBeVisible();

      await page.getByRole("button", { name: "Menu" }).click();
      await expect(drawer.getByRole("link", { name: "Model Lab", exact: true })).toHaveAttribute("aria-current", "page");
      await page.keyboard.press("Escape");
      await expect(drawer).toBeHidden();
      expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
    });
  });

  const KEY_PAGES: [string, string][] = [
    ["/dashboard", "dashboard"],
    ["/planner", "planner"],
    ["/model-lab", "model-lab"],
    ["/ask", "ask"],
    ["/materials", "materials"],
    ["/handwritten", "handwritten"],
    ["/assessments", "diagnostics"],
    ["/analytics", "analytics"],
    ["/mistakes", "mistakes"],
    ["/revision", "revision"],
    ["/syllabus", "syllabus"],
    ["/settings", "settings"],
  ];

  for (const theme of ["light", "dark"] as Theme[]) {
    test(`key pages pass axe and are screenshotted (${theme})`, async ({ page }) => {
      test.setTimeout(180_000);
      await page.emulateMedia({ colorScheme: theme });
      for (const [route, name] of KEY_PAGES) {
        await page.goto(route);
        await expect(page.getByRole("heading", { level: 1 }).first()).toBeVisible({ timeout: 20_000 });
        await settle(page);
        await expectNoSeriousViolations(page);
        await screenshot(page, name, theme);
      }
    });
  }
});

test("signing out ends the session and protects the app pages", async ({ page }) => {
  // Its own session, so the shared demo session stays valid for the other tests.
  await signIn(page);
  await page.getByRole("button", { name: "Sign out" }).click();
  await page.waitForURL(/\/login$/);
  await page.goto("/dashboard");
  await expect(page).toHaveURL(/\/login$/);
});
