import { test, expect } from "@playwright/test";

const BASE = process.env.BASE_URL || "http://localhost:3000";
const API = process.env.API_URL || "http://localhost:8000";

let authToken: string;
let testEmail: string;

test.beforeAll(async () => {
  const ts = Date.now();
  testEmail = `proj_${ts}@neurostack.test`;
  const res = await fetch(`${API}/api/auth/register`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      email: testEmail, username: `projuser_${ts}`,
      full_name: "Project User", password: "TestPass123!"
    }),
  });
  const data = await res.json();
  authToken = data.access_token;
});

test.describe("Projects", () => {
  test("create a project via API", async ({ request }) => {
    const res = await request.post(`${API}/api/projects/`, {
      data: { name: "E2E Test Project", description: "Created by E2E", type: "classification" },
      headers: { Authorization: `Bearer ${authToken}` },
    });
    expect(res.status()).toBe(201);
    const proj = await res.json();
    expect(proj.name).toBe("E2E Test Project");
    expect(proj.type).toBe("classification");
  });

  test("list projects via API", async ({ request }) => {
    const res = await request.get(`${API}/api/projects/`, {
      headers: { Authorization: `Bearer ${authToken}` },
    });
    expect(res.status()).toBe(200);
    const projects = await res.json();
    expect(Array.isArray(projects)).toBe(true);
  });

  test("projects page loads in browser", async ({ page }) => {
    await page.goto(`${BASE}/auth/login`);
    await page.fill('input[type="email"]', testEmail);
    await page.fill('input[type="password"]', "TestPass123!");
    await page.click('button[type="submit"]');
    await page.waitForURL("**/dashboard", { timeout: 15000 });
    await page.goto(`${BASE}/projects`);
    await page.waitForLoadState("networkidle");
    await expect(page).toHaveURL(/projects/);
  });
});
