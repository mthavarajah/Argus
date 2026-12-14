import { expect, test } from "@playwright/test";

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8010";

test("dashboard loads against a mocked API with no console errors", async ({ page }) => {
  const consoleErrors: string[] = [];
  page.on("console", (msg) => {
    if (msg.type() === "error") consoleErrors.push(msg.text());
  });

  await page.route(`${API_URL}/stats`, (route) =>
    route.fulfill({
      json: {
        chain_id: 1,
        head_block: 20123456,
        last_indexed_block: 20123454,
        lag_blocks: 2,
        blocks_per_sec: 3.2,
        reorg_count: 0,
        transfers_24h: 4821,
        alerts_24h: 3,
      },
    }),
  );
  await page.route(`${API_URL}/transfers/latest*`, (route) => route.fulfill({ json: [] }));
  await page.route(`${API_URL}/alerts*`, (route) => route.fulfill({ json: [] }));
  await page.route(`${API_URL}/health`, (route) =>
    route.fulfill({ json: { status: "ok", db: true, rpc: true } }),
  );
  await page.route(`${API_URL}/stream/*`, (route) => route.abort());

  await page.goto("/");

  await expect(page.getByText("Live transfers")).toBeVisible();
  await expect(page.getByText("20,123,456", { exact: true })).toBeVisible();
  await expect(page.getByText("No transfers yet")).toBeVisible();
  await expect(page.getByText("No alerts")).toBeVisible();
  await expect(page.getByPlaceholder("Search address or tx hash…")).toBeVisible();

  // The SSE streams are intentionally aborted above (no backend in this test), which
  // logs a benign network error — filter that one out and assert nothing else failed.
  const unexpected = consoleErrors.filter((e) => !e.includes("net::ERR_FAILED"));
  expect(unexpected).toEqual([]);
});
