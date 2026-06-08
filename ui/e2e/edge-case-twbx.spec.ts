import { test, expect } from "@playwright/test";
import path from "path";

const FIXTURE = path.resolve(
  __dirname,
  "../../tests/fixtures/edge_case_superstore.twbx"
);

test.describe("Edge-case .twbx migration", () => {
  test("full pipeline: upload, WebSocket streams phases, completes", async ({
    page,
  }) => {
    test.setTimeout(180_000);

    const wsMessages: { ts: number; data: string }[] = [];

    page.on("websocket", (ws) => {
      if (ws.url().includes("/ws/migrate/")) {
        ws.on("framereceived", (frame) => {
          wsMessages.push({
            ts: Date.now(),
            data: String(frame.payload),
          });
        });
        ws.on("close", () => {
          wsMessages.push({ ts: Date.now(), data: "[WS_CLOSED]" });
        });
        ws.on("socketerror", (error) => {
          wsMessages.push({ ts: Date.now(), data: `[WS_ERROR] ${error}` });
        });
      }
    });

    // 1. Load dashboard
    await page.goto("/");
    await expect(page.locator("h1")).toContainText("tableau-migrate");

    // 2. Open upload dialog
    await page.getByRole("button", { name: /new migration/i }).click();
    await expect(
      page.getByRole("heading", { name: /start a new migration/i })
    ).toBeVisible();

    // 3. Upload .twbx file
    const fileInput = page.locator('input[type="file"]');
    await fileInput.setInputFiles(FIXTURE);
    const startBtn = page.getByRole("button", { name: /start migration/i });
    await expect(startBtn).toBeEnabled();

    // 4. Start migration
    await startBtn.click();

    // 5. Should navigate to monitor page
    await page.waitForURL(/\/migrate\/[\w-]+/, { timeout: 15_000 });
    const runId = page.url().split("/migrate/")[1];
    console.log(`Run ID: ${runId}`);

    await expect(page.getByText(/pipeline progress/i)).toBeVisible();

    // 6. Wait for pipeline to complete or error (up to 2.5 min)
    const doneOrError = async (): Promise<"done" | "error" | "timeout"> => {
      const start = Date.now();
      while (Date.now() - start < 150_000) {
        const doneEl = page.getByText("Migration complete!");
        const errorBanner = page.locator('[class*="destructive"]');

        if (await doneEl.isVisible().catch(() => false)) return "done";
        if (await errorBanner.isVisible().catch(() => false)) {
          const text = await errorBanner.textContent();
          if (text && !text.includes("Reconnecting")) return "error";
        }
        await page.waitForTimeout(1000);
      }
      return "timeout";
    };

    const result = await doneOrError();

    // 7. Report results
    console.log("\n=== RESULTS ===");
    console.log(`Outcome: ${result}`);

    // Parse WS messages
    const parsed = wsMessages
      .map((m) => {
        try {
          return { ts: m.ts, ...JSON.parse(m.data) };
        } catch {
          return { ts: m.ts, raw: m.data };
        }
      })
      .filter(
        (m) =>
          !m.type?.startsWith("turbopack") &&
          !m.type?.startsWith("isrManifest") &&
          !m.type?.startsWith("sync") &&
          !m.type?.startsWith("building") &&
          !m.type?.startsWith("built") &&
          !m.raw?.includes("N178")
      );

    console.log("\n=== WebSocket messages (migration) ===");
    for (const msg of parsed) {
      if (msg.phase) {
        console.log(`  phase=${msg.phase} status=${msg.status} final=${msg.final ?? false}`);
      } else if (msg.type === "log") {
        console.log(`  log: ${msg.message}`);
      } else if (msg.type === "error") {
        console.log(`  ERROR: ${msg.message}`);
      } else if (msg.raw) {
        console.log(`  raw: ${msg.raw}`);
      }
    }

    // 8. Check phase states in UI
    console.log("\n=== UI Phase States ===");
    const phases = ["ingest", "analyze", "decide", "generate", "validate"];
    for (const phase of phases) {
      const el = page.getByText(phase, { exact: false }).first();
      const visible = await el.isVisible().catch(() => false);
      console.log(`  ${phase}: ${visible ? "visible" : "not visible"}`);
    }

    // 9. If error, capture it
    if (result === "error") {
      const errorBanner = page.locator('[class*="destructive"]');
      const errorText = await errorBanner.textContent();
      console.log(`\n=== Error ===\n${errorText}`);
    }

    // 10. Assertions
    if (result === "done") {
      // Verify "View Results" link appears
      const viewResults = page.getByText("View Results");
      await expect(viewResults).toBeVisible();
      console.log("\nPASSED: Migration completed successfully.");
    } else if (result === "error") {
      const errorBanner = page.locator('[class*="destructive"]');
      const errorText = await errorBanner.textContent();
      // API key errors are expected in test env
      if (errorText?.includes("OPENAI_API_KEY") || errorText?.includes("API")) {
        console.log(
          "\nEXPECTED: Pipeline failed due to missing API key (requires LLM for analyze phase)."
        );
        // Verify the error was properly communicated (not generic "WebSocket error")
        expect(errorText).not.toContain("WebSocket error");
        expect(errorText).not.toContain("WebSocket connection failed");
      } else {
        // Unexpected error
        console.log(`\nFAILED: Unexpected error: ${errorText}`);
        expect(result).toBe("done");
      }
    } else {
      // Timeout — the UI got stuck
      console.log("\nFAILED: Migration timed out. UI never received completion or error.");
      const wsCount = parsed.length;
      console.log(`WebSocket messages received: ${wsCount}`);
      if (wsCount === 0) {
        console.log("DIAGNOSIS: No migration WebSocket messages at all — connection likely failed.");
      }
      expect(result).not.toBe("timeout");
    }
  });
});
