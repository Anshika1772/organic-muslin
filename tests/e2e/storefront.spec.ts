import { test, expect, type Page } from "@playwright/test";

const SF_URL = "http://127.0.0.1:3000";

function attachObservers(page: Page) {
  const consoleErrors: string[] = [];
  const pageErrors: string[] = [];
  const failedRequests: string[] = [];

  page.on("console", (msg) => {
    if (msg.type() === "error") {
      const txt = msg.text();
      // Ignore expected 401/404/422 probes explicitly triggered on unauth pages
      if (!txt.includes("Failed to load resource: the server responded with a status of 401")) {
        consoleErrors.push(txt);
      }
    }
  });
  page.on("pageerror", (err) => pageErrors.push(err.message));
  page.on("response", (res) => {
    if (res.status() >= 400 && !res.url().includes("/api/v1/me/") && !res.url().includes("favicon")) {
      failedRequests.push(`${res.status()} ${res.url()}`);
    }
  });
  return { consoleErrors, pageErrors, failedRequests };
}

test.describe("Organic Muslin D2C — Storefront Browser E2E", () => {
  test("Homepage images, navigation, zero runtime errors", async ({ page }) => {
    const obs = attachObservers(page);
    await page.goto(`${SF_URL}/`, { waitUntil: "networkidle" });
    await expect(page.getByRole("heading", { name: /Breathable softness/i })).toBeVisible();
    await expect(page.getByText("Shop by category")).toBeVisible();
    await expect(page.getByText("Everyday best sellers")).toBeVisible();

    // Scroll down to trigger lazy images and wait for all images to decode
    const imgStatus = await page.evaluate(async () => {
      const imgs = Array.from(document.querySelectorAll("img"));
      for (const img of imgs) {
        img.scrollIntoView();
        if (!img.complete) {
          await new Promise((resolve) => {
            img.addEventListener("load", resolve, { once: true });
            img.addEventListener("error", resolve, { once: true });
            setTimeout(resolve, 4000);
          });
        }
      }
      return imgs.map((i) => ({ src: i.getAttribute("src"), complete: i.complete, w: i.naturalWidth }));
    });
    const broken = imgStatus.filter((i) => !i.complete || i.w === 0);
    expect(broken, `Broken images on /: ${JSON.stringify(broken)}`).toEqual([]);
    expect(obs.pageErrors, `Page errors: ${obs.pageErrors.join(" | ")}`).toEqual([]);
    expect(obs.failedRequests, `Failed requests: ${obs.failedRequests.join(" | ")}`).toEqual([]);
  });

  test("Full customer journey: Shop -> Filter -> PDP -> Cert Gate -> Cart -> Coupon -> Checkout -> Sandbox Pay -> Confirmation", async ({ page }) => {
    const obs = attachObservers(page);
    const uniqueEmail = `pw-buyer-${Date.now()}@example.com`;

    // 1. Navigate to Shop & filter
    await page.goto(`${SF_URL}/shop`, { waitUntil: "networkidle" });
    await expect(page.getByText("Sage Muslin Swaddle")).toBeVisible();
    await page.getByLabel("Sort products").selectOption("price_asc");
    await expect(page).toHaveURL(/sort=price_asc/);

    // 2. Open verified demo cert PDP -> Certification Record accordion visible
    await page.getByRole("link", { name: "Sage Muslin Swaddle" }).first().click();
    await page.waitForURL(/\/product\/sage-muslin-swaddle/);
    await expect(page.getByRole("button", { name: /Certification Record/i })).toBeVisible();

    // Variant selection updates SKU
    await page.getByRole("button", { name: "Warm Ivory", exact: true }).click();
    await expect(page.getByText("OMD-SWD-PLAIN-IVORY-ONE")).toBeVisible();

    // 3. Add to bag -> mini-cart drawer opens
    await page.getByRole("button", { name: "Add to Bag" }).click();
    await expect(page.getByRole("dialog", { name: "Shopping bag" })).toBeVisible();

    // 4. Open full Cart & apply WELCOME10
    await page.getByRole("link", { name: "View Full Bag" }).click();
    await page.waitForURL(/\/cart/);
    await page.getByPlaceholder("Try WELCOME10").fill("WELCOME10");
    await page.getByRole("button", { name: "Apply" }).click();
    await expect(page.getByText("WELCOME10", { exact: true })).toBeVisible();

    // 5. Proceed to Checkout & fill guest details + gift option
    await page.getByRole("link", { name: /Proceed to Checkout/i }).click();
    await page.waitForURL(/\/checkout/);
    await page.getByPlaceholder("parent@example.com").fill(uniqueEmail);
    await page.getByPlaceholder("+91 98765 43210").fill("+919876543210");
    await page.getByPlaceholder("Recipient full name").fill("Playwright Buyer");
    await page.getByPlaceholder("House no., street name").fill("42 Park Street");
    await page.locator('input[required]').nth(4).fill("Lucknow");
    await page.getByPlaceholder("226001").fill("226001");

    await page.getByText("Sending as a gift?").click();
    await page.getByPlaceholder("Welcome, little one!").fill("Sweet dreams little one!");

    // Wait for live quote to enable payment button
    const payBtn = page.getByRole("button", { name: /Continue to Payment/i });
    await expect(payBtn).toBeEnabled();
    await payBtn.click();

    // 6. Sandbox Payment Modal: Test failure & retry first, then succeed!
    await expect(page.getByText("Sandbox Payment Gateway")).toBeVisible();
    await page.getByRole("button", { name: /Simulate Failed Payment/i }).click();
    await expect(page.getByText(/did not go through/i)).toBeVisible();

    await page.getByRole("button", { name: /Simulate Successful Payment/i }).click();
    await page.waitForURL(/\/order\/confirmation\/OMD-/);
    await expect(page.getByRole("heading", { name: "Order confirmed" })).toBeVisible();
    await expect(page.getByText(/Gift order noted/i)).toBeVisible();

    // 7. Pending & Expired certs strictly hidden on storefront
    await page.goto(`${SF_URL}/product/eucalyptus-leaf-swaddle`, { waitUntil: "networkidle" });
    await expect(page.getByRole("button", { name: /Certification Record/i })).toHaveCount(0);
    await page.goto(`${SF_URL}/product/oat-kimono-muslin-romper`, { waitUntil: "networkidle" });
    await expect(page.getByRole("button", { name: /Certification Record/i })).toHaveCount(0);

    expect(obs.pageErrors, `Page errors: ${obs.pageErrors.join(" | ")}`).toEqual([]);
  });

  test("Search no-result state shows suggestions (UAT-19)", async ({ page }) => {
    await page.goto(`${SF_URL}/search?q=xyzxyzunknown`, { waitUntil: "networkidle" });
    await expect(page.getByText("No matching essentials found")).toBeVisible();
  });

  for (const vp of [
    { name: "mobile-360", width: 360, height: 780 },
    { name: "tablet-768", width: 768, height: 1024 },
    { name: "desktop-1280", width: 1280, height: 800 },
  ]) {
    test(`Responsive layout check (${vp.name}) — no horizontal overflow`, async ({ page }) => {
      await page.setViewportSize({ width: vp.width, height: vp.height });
      for (const path of ["/", "/shop", "/product/sage-muslin-swaddle"]) {
        await page.goto(`${SF_URL}${path}`, { waitUntil: "networkidle" });
        const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
        expect(overflow, `Horizontal overflow on ${path} at ${vp.name}: ${overflow}px`).toBeLessThanOrEqual(2);
      }
      if (vp.name === "mobile-360") {
        await page.goto(`${SF_URL}/`, { waitUntil: "networkidle" });
        await page.screenshot({ path: "test-results/sf-home-360.png", fullPage: false });
      }
    });
  }
});
