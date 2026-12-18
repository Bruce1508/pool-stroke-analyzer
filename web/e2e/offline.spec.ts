import { readdirSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { expect, test } from "@playwright/test";

const drillCount = readdirSync(fileURLToPath(new URL("../../drills", import.meta.url))).filter((f) => f.endsWith(".json")).length;

// A1 exit check and PRD R13: after the first visit the app and every bundled drill load with the network off.
test("the app and its drills load offline after the first visit", async ({ page, context }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "strokelab drills" })).toBeVisible();
  await page.waitForFunction(() => navigator.serviceWorker.controller !== null, undefined, { timeout: 15_000 });

  await context.setOffline(true);
  await page.reload();
  await expect(page.getByRole("heading", { name: "strokelab drills" })).toBeVisible();
  if (drillCount === 0) await expect(page.getByTestId("empty")).toBeVisible();
  else await expect(page.getByTestId("drill")).toHaveCount(drillCount);
  await page.screenshot({ path: "test-results/offline.png", fullPage: true });
});

test("the page links a web app manifest", async ({ page }) => {
  await page.goto("/");
  const href = await page.locator('link[rel="manifest"]').getAttribute("href");
  expect(href).toBeTruthy();
  const manifest = await (await page.request.get(href!)).json();
  expect(manifest).toMatchObject({ name: "strokelab drills", display: "standalone", start_url: "/" });
});
