import { test, expect, type Page } from "@playwright/test";
import * as OTPAuth from "otpauth";

const ADM_URL = "http://127.0.0.1:3001";
const DEV_TOTP_SECRET = "JBSWY3DPEHPK3PXP";

function generateTotp(): string {
  const totp = new OTPAuth.TOTP({
    issuer: "Organic Muslin Admin",
    label: "admin",
    algorithm: "SHA1",
    digits: 6,
    period: 30,
    secret: OTPAuth.Secret.fromBase32(DEV_TOTP_SECRET),
  });
  return totp.generate();
}

async function adminLogin(page: Page, email: string, password: string) {
  await page.goto(`${ADM_URL}/login`, { waitUntil: "networkidle" });
  await page.locator('input[type="email"]').fill(email);
  await page.locator('input[type="password"]').fill(password);
  await page.getByRole("button", { name: /Continue to MFA/i }).click();
  await expect(page.getByText("6-Digit Authenticator Code", { exact: true })).toBeVisible();
  await page.getByPlaceholder("123456").fill(generateTotp());
  await page.getByRole("button", { name: /Verify & Sign In/i }).click();
  await page.waitForURL(`${ADM_URL}/`);
}

test.describe("Organic Muslin D2C — Separate Custom Admin E2E", () => {
  test("Owner MFA login -> Dashboard -> Products -> Inventory -> Orders -> Returns -> Refunds -> Responsive", async ({ page }) => {
    const pageErrors: string[] = [];
    page.on("pageerror", (e) => pageErrors.push(e.message));

    // Unauthenticated access redirects to /login
    await page.goto(`${ADM_URL}/`, { waitUntil: "networkidle" });
    await page.waitForURL(/\/login/);

    // Owner login with TOTP MFA
    await adminLogin(page, "owner@omd.local", "OwnerPass123!");
    await expect(page.getByRole("heading", { name: "Dashboard" })).toBeVisible();
    await expect(page.getByText("Net Revenue (Range)")).toBeVisible();
    await expect(page.getByText("MFA Verified")).toBeVisible();

    // Products page + open edit modal
    await page.getByRole("link", { name: "Products" }).click();
    await page.waitForURL(/\/products/);
    await expect(page.getByText("Sage Muslin Swaddle")).toBeVisible();
    await page.getByRole("button", { name: "Edit" }).first().click();
    await expect(page.getByRole("button", { name: "images" })).toBeVisible();
    await page.getByRole("button", { name: "Close" }).click();

    // Inventory page + ledger visible
    await page.getByRole("link", { name: "Inventory" }).click();
    await page.waitForURL(/\/inventory/);
    await expect(page.getByText("Recent Movement Ledger (Append-Only)")).toBeVisible();

    // Orders page + Manage drawer
    await page.getByRole("link", { name: "Orders" }).click();
    await page.waitForURL(/\/orders/);
    await page.getByRole("button", { name: "Manage" }).first().click();
    await expect(page.getByText(/Allowed Lifecycle Transitions/i)).toBeVisible();
    await page.locator("div.fixed button").first().click();

    // Returns page
    await page.getByRole("link", { name: "Returns" }).click();
    await page.waitForURL(/\/returns/);
    await expect(page.getByRole("heading", { name: "Returns Queue" })).toBeVisible();

    // Refunds page + dropdown of eligible captured payments
    await page.getByRole("link", { name: "Refunds" }).click();
    await page.waitForURL(/\/refunds/);
    await page.getByRole("button", { name: "Execute Refund" }).click();
    await expect(page.locator("form select")).toBeVisible();
    await expect(page.locator("form select option").first()).toContainText("Select captured order payment");

    // Suppliers & Certs page
    await page.getByRole("link", { name: /Suppliers & Certs/i }).click();
    await page.waitForURL(/\/suppliers/);
    await expect(page.getByText("DEMO-SAMPLE-001")).toBeVisible();

    // Audit Logs
    await page.getByRole("link", { name: "Audit Logs" }).click();
    await page.waitForURL(/\/audit-logs/);
    await expect(page.getByText("admin_login").first()).toBeVisible();

    // Desktop & Mobile overflow check
    await page.goto(`${ADM_URL}/`, { waitUntil: "networkidle" });
    for (const vp of [
      { width: 1280, height: 800 },
      { width: 768, height: 1024 },
      { width: 360, height: 780 },
    ]) {
      await page.setViewportSize(vp);
      const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
      expect(overflow, `Admin dashboard overflow at ${vp.width}px: ${overflow}px`).toBeLessThanOrEqual(4);
    }

    expect(pageErrors, `Admin page errors: ${pageErrors.join(" | ")}`).toEqual([]);
  });

  test("RBAC check: Operations role hides revenue cards and masks customer PII (UAT-33, UAT-40)", async ({ page }) => {
    await adminLogin(page, "ops@omd.local", "OpsPass1234!");
    await expect(page.getByText(/Financial KPIs hidden per RBAC/i)).toBeVisible();
    await expect(page.getByText("Net Revenue (Range)")).toHaveCount(0);

    await page.getByRole("link", { name: "Customers" }).click();
    await page.waitForURL(/\/customers/);
    await expect(page.getByRole("button", { name: /Reveal \(Audited\)/i }).first()).toBeVisible();
  });
});
