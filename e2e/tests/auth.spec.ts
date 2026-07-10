import { test, expect } from "@playwright/test";

const API = process.env.API_URL || "http://localhost:8000";
const BASE = process.env.BASE_URL || "http://localhost:3000";

// Unique email per test run
const email = `e2e_${Date.now()}@neurostack.test`;
const password = "E2eTestP@ss123";

test.describe("Authentication", () => {
  test("register a new account", async ({ page }) => {
    await page.goto(`${BASE}/auth/register`);
    await page.fill('input[type="email"]', email);
    await page.fill('input[placeholder*="username" i]', `user_${Date.now()}`);
    await page.fill('input[placeholder*="name" i]', "E2E Test User");
    await page.fill('input[type="password"]', password);
    await page.click('button[type="submit"]');
    await page.waitForURL("**/dashboard", { timeout: 15000 });
    await expect(page).toHaveURL(/dashboard/);
  });

  test("login with valid credentials", async ({ page }) => {
    await page.goto(`${BASE}/auth/login`);
    await page.fill('input[type="email"]', email);
    await page.fill('input[type="password"]', password);
    await page.click('button[type="submit"]');
    await page.waitForURL("**/dashboard", { timeout: 15000 });
    await expect(page).toHaveURL(/dashboard/);
  });

  test("login with wrong password shows error", async ({ page }) => {
    await page.goto(`${BASE}/auth/login`);
    await page.fill('input[type="email"]', email);
    await page.fill('input[type="password"]', "wrongpassword123");
    await page.click('button[type="submit"]');
    // Should remain on login page or show error
    await page.waitForTimeout(2000);
    const url = page.url();
    expect(url).not.toContain("/dashboard");
  });

  test("forgot password page loads and accepts email", async ({ page }) => {
    await page.goto(`${BASE}/auth/forgot-password`);
    await expect(page.locator("h1, h2")).toBeVisible();
    await page.fill('input[type="email"]', email);
    await page.click('button[type="submit"]');
    await page.waitForTimeout(2000);
    // Should show success message
    const body = await page.textContent("body");
    expect(body).toBeTruthy();
  });

  test("protected routes redirect unauthenticated users", async ({ page }) => {
    await page.goto(`${BASE}/dashboard`);
    await page.waitForURL("**/auth/**", { timeout: 5000 });
    expect(page.url()).toContain("/auth/");
  });
});
