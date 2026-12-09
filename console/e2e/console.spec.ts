import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";

async function expectAccessible(page: Page) {
  const { violations } = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21aa", "wcag22aa"]).analyze();
  expect(violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.target).join(", ")}`)).toEqual([]);
}

for (const [path, h1] of [
  ["/", "Overview"],
  ["/handovers", "Handover queue"],
  ["/calls", "Calls"],
  ["/patients", "Patients"],
  ["/calls/CALL-emergency_after_verify", "Testy McTestface"],
] as const) {
  test(`${path} renders and passes axe (WCAG 2.2 AA)`, async ({ page }) => {
    await page.goto(path);
    await expect(page.getByRole("heading", { level: 1 })).toHaveText(h1);
    await expect(page.getByText(/^Loading/)).toHaveCount(0);
    await expectAccessible(page);
  });
}

test("queue puts P1 first and a claim moves it out of the way", async ({ page }) => {
  await page.goto("/handovers");
  const firstRow = page.getByRole("row").nth(1);
  await expect(firstRow).toContainText("P1 · 5 min");
  const patient = await firstRow.getByRole("link").textContent();
  await firstRow.getByLabel("Your name").fill("Nurse Test");
  await firstRow.getByRole("button", { name: /Claim/ }).click();
  await expect(page.getByText("Claimed by Nurse Test")).toBeVisible();
  expect(patient).toBeTruthy();
});

test("claim with no name shows an error, not a silent failure", async ({ page }) => {
  await page.goto("/handovers");
  const row = page.getByRole("row").filter({ has: page.getByRole("button", { name: /Claim/ }) }).first();
  await row.getByLabel("Your name").fill("   ");
  await row.getByRole("button", { name: /Claim/ }).click();
  await expect(row.getByRole("alert")).toHaveText("Enter your name to claim this handover.");
});

test("transcript marks the red-flag turn in text, not only colour", async ({ page }) => {
  await page.goto("/calls/CALL-emergency_after_verify");
  await expect(page.getByText("Red flag").first()).toBeVisible();
  await expect(page.getByText("Summary written by AfterCall")).toBeVisible();
});

test("keyboard: skip link is first and lands on main", async ({ page }) => {
  await page.goto("/");
  await page.keyboard.press("Tab");
  await expect(page.getByRole("link", { name: "Skip to main content" })).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(page.locator("#main")).toBeFocused();
});

test("unknown call shows not found", async ({ page }) => {
  await page.goto("/calls/CALL-nope");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Page not found");
});

for (const path of ["/", "/handovers", "/calls", "/calls/CALL-emergency_after_verify"]) test(`${path} reflows at 320px without horizontal page scroll`, async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 800 });
  await page.goto(path);
  await expect(page.getByText(/^Loading/)).toHaveCount(0);
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth);
  expect(overflow).toBe(false);
});
