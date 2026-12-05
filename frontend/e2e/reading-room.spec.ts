import { expect, type Page, test } from "@playwright/test";

import { ask, mockApi, PDF_PATH } from "./api";

const note = (page: Page, n: number) =>
  page.getByRole("button", { name: new RegExp(`^\\[${n}\\] p`) });

/** The mark must sit where the quote is on the page, whatever size the page is drawn at. */
async function expectMarkAt(page: Page, number: number, x: number, y: number) {
  const mark = page.locator(`[data-highlight="${number}"]`);
  await expect(mark).toBeVisible();
  const sheet = (await page.locator("figure").boundingBox())!;
  const box = (await mark.boundingBox())!;
  expect((box.x - sheet.x) / sheet.width).toBeCloseTo(x / 612, 2);
  expect((box.y - sheet.y) / sheet.height).toBeCloseTo(y / 792, 2);
}

test("upload a document, ask, and see the quote marked on its page", async ({ page }) => {
  await mockApi(page, { documents: [] });

  await page.goto("/library");
  await expect(page.getByText("The shelf is empty.")).toBeVisible();
  await page.locator('input[type="file"]').setInputFiles(PDF_PATH);
  await expect(page.getByRole("button", { name: /Delete/ })).toBeVisible();

  await page.getByRole("link", { name: "Reading room" }).click();
  await ask(page, "How do visitors get in?");
  await expect(page.getByText("3 sentences · 2 verified · 1 citation rejected")).toBeVisible();

  await expect(page.locator("figure canvas")).toBeVisible();
  await expectMarkAt(page, 1, 150, 142);
  await expect(page.getByTestId("evidence-thread")).toBeVisible();

  await note(page, 2).click();
  await expect(page.getByText("page 2 of 2")).toBeVisible();
  await expectMarkAt(page, 2, 178.2, 114);
});

test("every request, the PDF's included, says which visitor it is from", async ({ page }) => {
  await mockApi(page);
  const seen = new Map<string, string | undefined>();
  page.on("request", (request) => {
    const url = new URL(request.url());
    if (url.port === "8000" && request.method() !== "OPTIONS") {
      seen.set(url.pathname, request.headers()["x-visitor-id"]);
    }
  });
  await page.goto("/");
  await ask(page, "How do visitors get in?");
  await expect(page.locator("figure canvas")).toBeVisible();

  const ids = ["/documents", "/ask", "/documents/1/pdf"].map((path) => seen.get(path));
  expect(ids[0]).toMatch(/^[0-9a-f]{32}$/);
  expect(new Set(ids).size).toBe(1);
});

test("the keyboard reaches the question, the sentences and the page", async ({ page }) => {
  await mockApi(page);
  await page.goto("/");
  // The count is fetched by the app, so by now it is listening for keys.
  await expect(page.getByText("1 document · 2 pages")).toBeVisible();

  await page.keyboard.press("/");
  await expect(page.getByRole("textbox", { name: "Ask the library" })).toBeFocused();
  await page.keyboard.type("How do visitors get in?");
  await page.keyboard.press("Enter");
  await expect(note(page, 1)).toBeVisible();

  await page.keyboard.press("Escape");
  await page.keyboard.press("j");
  await expect(note(page, 1)).toBeFocused();
  await page.keyboard.press("j");
  await expect(note(page, 2)).toBeFocused();
  await expect(page.getByText("page 2 of 2")).toBeVisible();
});

test("shortcuts of a page that was left do not act", async ({ page }) => {
  await mockApi(page);
  await page.goto("/");
  await page.getByRole("link", { name: "Library", exact: true }).click();
  await expect(page.getByRole("heading", { name: /documents answers can cite/ })).toBeVisible();

  const handled = await page.evaluate(() => {
    const event = new KeyboardEvent("keydown", { key: "/", cancelable: true, bubbles: true });
    document.body.dispatchEvent(event);
    return event.defaultPrevented;
  });
  expect(handled).toBe(false);
});

test.describe("on a phone", () => {
  test.use({ viewport: { width: 375, height: 740 }, hasTouch: true });

  test("the page comes up as a sheet and gives the keyboard back", async ({ page }) => {
    await mockApi(page);
    await page.goto("/");
    await ask(page, "How do visitors get in?");
    await expect(note(page, 2)).toBeVisible();
    await expect(page.getByRole("dialog")).toBeHidden();

    await note(page, 2).focus();
    await page.keyboard.press("Enter");
    const sheet = page.getByRole("dialog", { name: "Source" });
    await expect(sheet).toBeVisible();
    await expect(sheet.locator("figure canvas")).toBeVisible();
    await expect(sheet.locator('[data-highlight="2"]')).toBeInViewport();
    const box = (await sheet.boundingBox())!;
    expect(box.width).toBe(375);
    await expect.poll(async () => (await sheet.boundingBox())!.y + box.height).toBeCloseTo(740, 0);

    await page.keyboard.press("Escape");
    await expect(sheet).toBeHidden();
    await expect(note(page, 2)).toBeFocused();
  });

  test("a tap outside the sheet closes it", async ({ page }) => {
    await mockApi(page);
    await page.goto("/");
    await ask(page, "How do visitors get in?");
    await note(page, 1).click();
    await expect(page.getByRole("dialog", { name: "Source" })).toBeVisible();

    await page.mouse.click(180, 20);

    await expect(page.getByRole("dialog")).toBeHidden();
  });

  test("nothing scrolls sideways at the narrowest width", async ({ page }) => {
    await page.setViewportSize({ width: 320, height: 640 });
    await mockApi(page);
    const overflow = () =>
      page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);

    await page.goto("/");
    await ask(page, "How do visitors get in?");
    await expect(note(page, 1)).toBeVisible();
    expect(await overflow()).toBeLessThanOrEqual(0);

    await page.goto("/library");
    await expect(page.getByRole("button", { name: /Delete/ })).toBeVisible();
    expect(await overflow()).toBeLessThanOrEqual(0);

    await page.goto("/eval");
    await page.locator("summary").first().click();
    expect(await overflow()).toBeLessThanOrEqual(0);
  });
});
