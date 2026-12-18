import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import Ajv2020 from "ajv/dist/2020.js";
import { expect, test, type Page } from "@playwright/test";

const schema = JSON.parse(readFileSync(fileURLToPath(new URL("../../schemas/session.schema.json", import.meta.url)), "utf8"));
const validate = new Ajv2020({ allErrors: true }).compile(schema);

async function stored(page: Page): Promise<Record<string, unknown>[]> {
  return page.evaluate(
    () =>
      new Promise((resolve, reject) => {
        const r = indexedDB.open("strokelab");
        r.onsuccess = () => {
          const get = r.result.transaction("sessions").objectStore("sessions").getAll();
          get.onsuccess = () => resolve(get.result);
          get.onerror = () => reject(get.error);
        };
        r.onerror = () => reject(r.error);
      }),
  );
}

async function openDrill(page: Page, title: string) {
  await page.getByRole("link", { name: new RegExp(title) }).click();
  await expect(page.getByTestId("diagram")).toBeVisible();
}

async function startOffline(page: Page, context: import("@playwright/test").BrowserContext) {
  await page.goto("/");
  await page.waitForFunction(() => navigator.serviceWorker.controller !== null, undefined, { timeout: 15_000 });
  await context.setOffline(true);
  await page.reload();
}

// PRD R13 and R14, A1 exit check: a session of 3 attempts saved offline, surviving a reload, then shown as progress.
test("made or missed: tap, undo, reload, resume, save, see progress, all offline", async ({ page, context }) => {
  await startOffline(page, context);
  await openDrill(page, "Straight back to the tip");
  await page.screenshot({ path: "test-results/journey-1-drill.png", fullPage: true });
  await page.getByTestId("start").click();
  for (const tap of ["made", "missed", "made"]) await page.getByTestId(tap).click();
  await page.getByTestId("undo").click();
  await page.getByTestId("made").click();
  await expect(page.getByTestId("score")).toHaveText("2 of 3");
  await page.screenshot({ path: "test-results/journey-2-session.png", fullPage: true });

  await page.reload();
  await expect(page.getByTestId("score")).toHaveText("2 of 3");
  await page.goto("/#/");
  await expect(page.getByTestId("open-session")).toContainText("Straight back to the tip");
  await page.getByRole("link", { name: "Resume" }).click();

  await page.getByTestId("end").click();
  await expect(page.getByTestId("best")).toHaveText("2 of 3");
  await expect(page.getByTestId("recent")).toHaveCount(1);
  await page.screenshot({ path: "test-results/journey-3-progress.png", fullPage: true });

  const rows = await stored(page);
  expect(rows).toHaveLength(1);
  expect(validate(rows[0]), JSON.stringify(validate.errors)).toBe(true);
  expect(rows[0]).toMatchObject({ drill_id: "straight-back", drill_version: 1, score: 2 });
});

test("progressive, points and run until miss record their own fields", async ({ page }) => {
  await page.goto("/");

  await openDrill(page, "Diagonal stop shot ladder");
  await page.getByTestId("start").click();
  await page.getByTestId("made").click();
  await expect(page.getByTestId("status")).toContainText("Level 2");
  await page.getByTestId("missed").click();
  await expect(page.getByTestId("status")).toContainText("Level 1");
  await page.screenshot({ path: "test-results/journey-4-progressive.png", fullPage: true });
  await page.getByTestId("end").click();
  await expect(page.getByTestId("best")).toHaveText("level 1");

  await page.goto("/#/");
  await openDrill(page, "Stop, follow, draw on one line");
  await page.getByTestId("start").click();
  await page.getByRole("button", { name: "ball 1 +1" }).click();
  await page.getByRole("button", { name: "stop +1" }).click();
  await page.getByTestId("save-attempt").click();
  await page.getByTestId("save-attempt").click();
  await expect(page.getByTestId("score")).toHaveText("2 points");
  await page.getByTestId("end").click();
  await expect(page.getByTestId("best")).toHaveText("2 points");

  await page.goto("/#/");
  await openDrill(page, "Six-ball runout");
  await page.getByTestId("start").click();
  for (const tap of ["made", "made", "missed", "made"]) await page.getByTestId(tap).click();
  await expect(page.getByTestId("status")).toContainText("Run 2: 1 made");
  await page.getByTestId("end").click();
  await expect(page.getByTestId("best")).toHaveText("best run 2");

  const rows = await stored(page);
  expect(rows).toHaveLength(3);
  for (const row of rows) expect(validate(row), JSON.stringify(validate.errors)).toBe(true);
  const by = (id: string) => rows.find((r) => r.drill_id === id) as { attempts: Record<string, unknown>[] };
  expect(by("diagonal-stop-ladder").attempts.map((a) => a.level)).toEqual([1, 2]);
  expect(by("three-speeds-one-line").attempts.map((a) => [a.points, a.made])).toEqual([[2, true], [0, false]]);
  expect(by("six-ball-runout").attempts.map((a) => a.run)).toEqual([1, 1, 1, 2]);
});

test("a discarded session and a session ended with no attempts leave nothing stored", async ({ page }) => {
  await page.goto("/");
  await openDrill(page, "Lag to the head rail");
  await page.getByTestId("start").click();
  await page.getByTestId("end").click();
  await expect(page.getByTestId("no-progress")).toBeVisible();

  await page.getByTestId("start").click();
  await page.getByTestId("save-attempt").click();
  await page.goto("/#/");
  await openDrill(page, "Corner cut ladder");
  await expect(page.getByTestId("start")).toBeDisabled();
  await page.getByTestId("discard").click();
  await expect(page.getByTestId("open-session")).toHaveCount(0);
  await expect(page.getByTestId("start")).toBeEnabled();
  expect(await stored(page)).toEqual([]);
});
