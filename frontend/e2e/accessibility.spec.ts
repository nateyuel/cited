// Automated WCAG A and AA checks of each screen, by day and by night.
import AxeBuilder from "@axe-core/playwright";
import { expect, type Page, test } from "@playwright/test";

import { ask, mockApi } from "./api";

const TAGS = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"];

async function violations(page: Page) {
  const { violations } = await new AxeBuilder({ page }).withTags(TAGS).analyze();
  return violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.target.join(" ")).join(", ")}`);
}

// Ink that is still settling would be measured part way through.
test.use({ contextOptions: { reducedMotion: "reduce" } });

for (const theme of ["day", "night"]) {
  test.describe(`by ${theme}`, () => {
    test.beforeEach(async ({ page }) => {
      await page.addInitScript((value) => localStorage.setItem("cited-theme", value), theme);
      await mockApi(page);
    });

    test("the reading room before and after an answer", async ({ page }) => {
      await page.goto("/");
      await expect(page.locator("html")).toHaveAttribute("data-theme", theme);
      await expect(page.getByText("1 document · 2 pages")).toBeVisible();
      expect(await violations(page)).toEqual([]);

      await ask(page, "How do visitors get in?");
      await expect(page.locator("figure canvas")).toBeVisible();
      await page.getByRole("button", { name: /Show the passages/ }).click();
      expect(await violations(page)).toEqual([]);
    });

    test("the evaluation page with a question open", async ({ page }) => {
      await page.goto("/eval");
      await page.locator("summary").first().click();
      await expect(page.getByRole("heading", { name: "Passages retrieved" }).first()).toBeVisible();
      expect(await violations(page)).toEqual([]);
    });

    test("a refusal", async ({ page }) => {
      await page.goto("/");
      await ask(page, "Where do I get a parking permit?");
      await expect(page.getByText("The library does not answer this.")).toBeVisible();
      expect(await violations(page)).toEqual([]);
    });

    test("the library and its delete dialog", async ({ page }) => {
      await page.goto("/library");
      await expect(page.getByRole("button", { name: /Delete/ })).toBeVisible();
      expect(await violations(page)).toEqual([]);

      await page.getByRole("button", { name: /Delete/ }).click();
      await expect(page.getByRole("dialog")).toBeVisible();
      expect(await violations(page)).toEqual([]);
    });

    test("the source sheet on a phone", async ({ page }) => {
      await page.setViewportSize({ width: 375, height: 740 });
      await page.goto("/");
      await ask(page, "How do visitors get in?");
      await page.getByRole("button", { name: /^\[1\] p/ }).click();
      await expect(page.getByRole("dialog").locator("figure canvas")).toBeVisible();
      expect(await violations(page)).toEqual([]);
    });
  });
}
