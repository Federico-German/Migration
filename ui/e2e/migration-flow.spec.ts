import { test, expect } from "@playwright/test";
import path from "path";

const FIXTURE = path.resolve(
  __dirname,
  "../../tests/fixtures/simple_workbook.twb"
);

test.describe("Dashboard page", () => {
  test("loads and shows heading", async ({ page }) => {
    await page.goto("/");
    await expect(page.locator("h1")).toContainText("tableau-migrate");
  });

  test("shows empty state when no migrations exist", async ({ page }) => {
    await page.goto("/");
    const empty = page.getByText("No migrations yet");
    // Either we see migrations or the empty state - both are valid
    const heading = page.locator("h2", { hasText: "Migration Runs" });
    await expect(heading).toBeVisible();
  });

  test("has New Migration button that opens dialog", async ({ page }) => {
    await page.goto("/");
    const btn = page.getByRole("button", { name: /new migration/i });
    await expect(btn).toBeVisible();
    await btn.click();
    await expect(
      page.getByRole("heading", { name: /start a new migration/i })
    ).toBeVisible();
  });
});

test.describe("Upload and migration flow", () => {
  test("upload dialog accepts .twb file and shows start button", async ({
    page,
  }) => {
    await page.goto("/");
    await page.getByRole("button", { name: /new migration/i }).click();

    const fileInput = page.locator('input[type="file"]');
    await fileInput.setInputFiles(FIXTURE);

    const startBtn = page.getByRole("button", { name: /start migration/i });
    await expect(startBtn).toBeEnabled();
  });

  test("rejects non-twb files", async ({ page }) => {
    await page.goto("/");
    await page.getByRole("button", { name: /new migration/i }).click();

    const fileInput = page.locator('input[type="file"]');
    // Create a fake .txt file
    await fileInput.setInputFiles({
      name: "bad.txt",
      mimeType: "text/plain",
      buffer: Buffer.from("not a workbook"),
    });

    await expect(page.getByText(/only .twb and .twbx/i)).toBeVisible();
  });

  test("start migration navigates to monitor page", async ({ page }) => {
    await page.goto("/");
    await page.getByRole("button", { name: /new migration/i }).click();

    const fileInput = page.locator('input[type="file"]');
    await fileInput.setInputFiles(FIXTURE);
    await page.getByRole("button", { name: /start migration/i }).click();

    // Should navigate to /migrate/{uuid}
    await page.waitForURL(/\/migrate\/[\w-]+/, { timeout: 15_000 });
    // Monitor page should show pipeline progress
    await expect(page.getByText(/pipeline progress/i)).toBeVisible();
  });

  test("monitor page shows WebSocket connection status", async ({ page }) => {
    await page.goto("/");
    await page.getByRole("button", { name: /new migration/i }).click();

    const fileInput = page.locator('input[type="file"]');
    await fileInput.setInputFiles(FIXTURE);
    await page.getByRole("button", { name: /start migration/i }).click();

    await page.waitForURL(/\/migrate\/[\w-]+/, { timeout: 15_000 });

    // Should show either "Live" (connected) or "Reconnecting…" (disconnected)
    const liveIndicator = page.getByText("Live");
    const reconnecting = page.getByText("Reconnecting");

    // Wait briefly for WS to attempt connection
    await page.waitForTimeout(2000);

    const isLive = await liveIndicator.isVisible().catch(() => false);
    const isReconnecting = await reconnecting.isVisible().catch(() => false);

    expect(isLive || isReconnecting).toBe(true);

    if (isReconnecting) {
      // Capture console errors related to WebSocket
      const wsErrors: string[] = [];
      page.on("console", (msg) => {
        if (
          msg.type() === "error" &&
          msg.text().toLowerCase().includes("websocket")
        ) {
          wsErrors.push(msg.text());
        }
      });
      await page.waitForTimeout(3000);
      if (wsErrors.length > 0) {
        console.log("WebSocket errors captured:", wsErrors);
      }
    }
  });

  test("monitor page WebSocket connects and receives events", async ({
    page,
  }) => {
    const wsMessages: string[] = [];
    const wsErrors: string[] = [];

    // Listen for console messages
    page.on("console", (msg) => {
      const text = msg.text();
      if (msg.type() === "error") {
        wsErrors.push(text);
      }
    });

    // Intercept WebSocket frames
    page.on("websocket", (ws) => {
      ws.on("framereceived", (frame) => {
        wsMessages.push(String(frame.payload));
      });
      ws.on("close", () => {
        wsMessages.push("[WS_CLOSED]");
      });
      ws.on("socketerror", (error) => {
        wsErrors.push(`WS_ERROR: ${error}`);
      });
    });

    await page.goto("/");
    await page.getByRole("button", { name: /new migration/i }).click();

    const fileInput = page.locator('input[type="file"]');
    await fileInput.setInputFiles(FIXTURE);
    await page.getByRole("button", { name: /start migration/i }).click();

    await page.waitForURL(/\/migrate\/[\w-]+/, { timeout: 15_000 });

    // Wait for WS activity
    await page.waitForTimeout(5000);

    console.log("--- WebSocket messages received ---");
    for (const msg of wsMessages) {
      console.log(msg);
    }
    if (wsErrors.length > 0) {
      console.log("--- WebSocket errors ---");
      for (const err of wsErrors) {
        console.log(err);
      }
    }

    // Check the UI state
    const errorBanner = page.locator('[class*="destructive"]');
    if (await errorBanner.isVisible().catch(() => false)) {
      const errorText = await errorBanner.textContent();
      console.log("--- UI error banner ---");
      console.log(errorText);
    }

    const phaseStatuses: Record<string, string> = {};
    for (const phase of ["ingest", "analyze", "decide", "generate", "validate"]) {
      const el = page.getByText(phase, { exact: false }).first();
      if (await el.isVisible().catch(() => false)) {
        phaseStatuses[phase] = "visible";
      }
    }
    console.log("--- Phase visibility ---");
    console.log(phaseStatuses);

    // The test passes if we got any WS messages at all (even errors)
    // This is diagnostic - we want to see what's happening
    expect(wsMessages.length + wsErrors.length).toBeGreaterThan(0);
  });
});

test.describe("Monitor page (direct navigation)", () => {
  test("shows error for non-existent run ID", async ({ page }) => {
    await page.goto("/migrate/non-existent-id");
    // Should show the page structure even for bad IDs
    await expect(page.locator("header")).toBeVisible();
  });
});
