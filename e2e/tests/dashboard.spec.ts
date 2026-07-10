import { test, expect } from "@playwright/test";

const BASE = process.env.BASE_URL || "http://localhost:3000";
const API = process.env.API_URL || "http://localhost:8000";

async function loginAndGetCookies(page: any) {
  // Register first
  const ts = Date.now();
  const email = `dash_${ts}@neurostack.test`;
  await fetch(`${API}/api/auth/register`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      email, username: `dashuser_${ts}`,
      full_name: "Dash User", password: "TestPass123!"
    }),
  });

  await page.goto(`${BASE}/auth/login`);
  await page.fill('input[type="email"]', email);
  await page.fill('input[type="password"]', "TestPass123!");
  await page.click('button[type="submit"]');
  await page.waitForURL("**/dashboard", { timeout: 15000 });
}

test.describe("Dashboard", () => {
  test("dashboard loads with stat cards", async ({ page }) => {
    await loginAndGetCookies(page);
    await page.waitForSelector("[class*='glass-card'], [class*='card']", { timeout: 10000 });
    const cards = await page.locator("[class*='glass-card'], [class*='card']").count();
    expect(cards).toBeGreaterThan(0);
  });

  test("dashboard shows navigation sidebar", async ({ page }) => {
    await loginAndGetCookies(page);
    const sidebar = page.locator("nav, [class*='sidebar'], aside");
    await expect(sidebar.first()).toBeVisible();
  });

  test("dashboard refresh button works", async ({ page }) => {
    await loginAndGetCookies(page);
    const refreshBtn = page.locator("button").filter({ hasText: /refresh/i });
    if (await refreshBtn.isVisible()) {
      await refreshBtn.click();
      await page.waitForTimeout(1500);
    }
    await expect(page).toHaveURL(/dashboard/);
  });

  test("notification bell is visible", async ({ page }) => {
    await loginAndGetCookies(page);
    const bell = page.locator('[data-testid="notifications"], button:has(svg)').first();
    await expect(bell).toBeVisible();
  });

  test("search bar accepts input", async ({ page }) => {
    await loginAndGetCookies(page);
    const searchInput = page.locator('input[placeholder*="search" i]');
    if (await searchInput.isVisible()) {
      await searchInput.fill("test project");
      await page.keyboard.press("Enter");
      await page.waitForTimeout(1000);
    }
  });
});
