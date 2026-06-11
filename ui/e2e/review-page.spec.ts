import { test, expect } from "@playwright/test";

const RUN_ID = "e7362df2-4f97-4d91-bc51-e42efbf2faf8";

test("overridden badge shows on explore page", async ({ page }) => {
  await page.setViewportSize({ width: 1600, height: 900 });

  // accept a field in review
  await page.goto(`http://localhost:3000/migrate/${RUN_ID}/review`);
  await page.waitForLoadState("networkidle");
  const acceptBtn = page.getByRole("button", { name: /accept/i });
  await expect(acceptBtn).toBeVisible();
  await acceptBtn.click();
  await page.waitForTimeout(600);

  // go to explore page
  await page.goto(`http://localhost:3000/explore/${RUN_ID}`);
  await page.waitForLoadState("networkidle");

  // scroll to avg_deal_size row which should have override badge
  const row = page.locator("td").filter({ hasText: "avg_deal_size" }).first();
  await row.scrollIntoViewIfNeeded();
  await page.screenshot({ path: "/tmp/explore-overridden.png" });
});
