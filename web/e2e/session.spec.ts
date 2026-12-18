import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import Ajv2020 from "ajv/dist/2020.js";
import { expect, test, type BrowserContext, type Page } from "@playwright/test";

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

async function startOffline(page: Page, context: BrowserContext) {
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
  await expect(page.getByTestId("score")).toHaveText("0 points");
  expect(await stored(page)).toHaveLength(1);
  await page.goto("/#/");
  await openDrill(page, "Corner cut ladder");
  await expect(page.getByTestId("start")).toBeDisabled();
  page.once("dialog", (d) => d.dismiss());
  await page.getByTestId("discard").click();
  await expect(page.getByTestId("open-session")).toBeVisible();
  expect(await stored(page)).toHaveLength(1);
  page.once("dialog", (d) => d.accept());
  await page.getByTestId("discard").click();
  await expect(page.getByTestId("open-session")).toHaveCount(0);
  await expect(page.getByTestId("start")).toBeEnabled();
  expect(await stored(page)).toEqual([]);
});

// Review A1-4 P2-1: a tap while the last one is still being written is ignored, never applied to a stale session.
test("taps faster than the device write keep every attempt", async ({ page }) => {
  await page.goto("/");
  await openDrill(page, "Straight back to the tip");
  await page.getByTestId("start").click();
  await page.getByTestId("made").click();
  await expect(page.getByTestId("score")).toHaveText("1 of 1");
  await page.evaluate(() => {
    const b = (id: string) => document.querySelector<HTMLButtonElement>(`[data-testid="${id}"]`)!;
    b("made").click();
    b("undo").click();
  });
  await expect(page.getByTestId("score")).toHaveText("2 of 2");
  await page.evaluate(() => {
    const b = (id: string) => document.querySelector<HTMLButtonElement>(`[data-testid="${id}"]`)!;
    b("made").click();
    b("missed").click();
  });
  await expect(page.getByTestId("score")).toHaveText("3 of 3");
  const rows = (await stored(page)) as { attempts: { made: boolean }[] }[];
  expect(rows[0]!.attempts.map((a) => a.made)).toEqual([true, true, true]);
});

// Review A1-4 P2-2: an attempt counts only once its transaction commits.
test("a write the device aborts is reported and not shown", async ({ page }) => {
  await page.addInitScript(() => {
    const put = IDBObjectStore.prototype.put;
    IDBObjectStore.prototype.put = function (this: IDBObjectStore, ...a: Parameters<IDBObjectStore["put"]>) {
      const r = put.apply(this, a);
      r.addEventListener("success", () => this.transaction.abort());
      return r;
    };
  });
  await page.goto("/");
  await openDrill(page, "Straight back to the tip");
  await page.getByTestId("start").click();
  await page.getByTestId("made").click();
  await expect(page.getByRole("alert")).toContainText("Could not save");
  await expect(page.getByTestId("score")).toHaveText("no attempts");
});

test("undo to no attempts, then reload, leaves no open session", async ({ page }) => {
  await page.goto("/");
  await openDrill(page, "Three-ball pattern");
  await page.getByTestId("start").click();
  await page.getByTestId("made").click();
  await page.getByTestId("undo").click();
  await expect(page.getByTestId("score")).toHaveText("no attempts");
  await page.reload();
  await page.goto("/#/");
  await expect(page.getByTestId("open-session")).toHaveCount(0);
  expect(await stored(page)).toEqual([]);
});

test("an open session of a drill version the app lacks can be discarded", async ({ page }) => {
  await page.goto("/");
  await page.evaluate(
    () =>
      new Promise<void>((resolve, reject) => {
        const r = indexedDB.open("strokelab", 1);
        r.onupgradeneeded = () => r.result.createObjectStore("sessions", { keyPath: "id" });
        r.onsuccess = () => {
          const tx = r.result.transaction("sessions", "readwrite");
          tx.objectStore("sessions").put({ schema_version: 1, id: "1b9d6bcd-bbfd-4b2d-9b5d-ab8dfbbd4bed", drill_id: "straight-back", drill_version: 99, started_at: "2026-12-18T19:00:00.000Z", attempts: [{ t_ms: 0, made: true }] });
          tx.oncomplete = () => resolve();
          tx.onerror = () => reject(tx.error);
        };
      }),
  );
  await page.goto("/#/session");
  await page.reload();
  await expect(page.getByText("not in this version of the app")).toBeVisible();
  page.once("dialog", (d) => d.accept());
  await page.getByTestId("discard").click();
  await page.goto("/#/");
  await expect(page.getByTestId("open-session")).toHaveCount(0);
  expect(await stored(page)).toEqual([]);
});
