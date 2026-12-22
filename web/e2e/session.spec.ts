import { expect, test, type BrowserContext, type Page } from "@playwright/test";
import { dump, endAndOpenHistory, openDrill, type Row, seed, validateSession as validate } from "./helpers";

async function stored(page: Page): Promise<Row[]> {
  return (await dump(page)).sessions;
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
  await expect(page.getByTestId("result-title")).toBeFocused();
  await expect(page.getByTestId("result-score")).toHaveText("2 of 3");
  await expect(page.getByTestId("result-detail")).toHaveText("67% made · 3 of 20 attempts");
  await page.screenshot({ path: "test-results/journey-3-result.png" });
  await page.reload();
  await expect(page.getByTestId("result-score")).toHaveText("2 of 3");
  await page.goBack();
  await expect(page).not.toHaveURL(/#\/session$/);
  await page.getByRole("link", { name: /Straight back to the tip/ }).click();
  await expect(page.getByTestId("drill-view")).toBeVisible();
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
  await endAndOpenHistory(page);
  await expect(page.getByTestId("best")).toHaveText("level 1");

  await page.goto("/#/");
  await openDrill(page, "Stop, follow, draw on one line");
  await page.getByTestId("start").click();
  await page.getByRole("button", { name: "ball 1 +1" }).click();
  await page.getByRole("button", { name: "stop +1" }).click();
  await page.getByTestId("save-attempt").click();
  await page.getByTestId("save-attempt").click();
  await expect(page.getByTestId("score")).toHaveText("2 points");
  await endAndOpenHistory(page);
  await expect(page.getByTestId("best")).toHaveText("2 points");

  await page.goto("/#/");
  await openDrill(page, "Six-ball runout");
  await page.getByTestId("start").click();
  for (const tap of ["made", "made", "missed", "made"]) await page.getByTestId(tap).click();
  await expect(page.getByTestId("status")).toContainText("Run 2: 1 made");
  await endAndOpenHistory(page);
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
      if (this.name === "sessions") r.addEventListener("success", () => this.transaction.abort());
      return r;
    };
  });
  await page.goto("/");
  await openDrill(page, "Straight back to the tip");
  await page.getByTestId("start").click();
  await page.getByTestId("made").click();
  await expect(page.getByRole("alert")).toContainText("Attempt not saved. Try again.");
  await expect(page.getByTestId("score")).toHaveText("no attempts");
  expect(await stored(page)).toEqual([]);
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
  await seed(page, "sessions", { schema_version: 1, id: "1b9d6bcd-bbfd-4b2d-9b5d-ab8dfbbd4bed", drill_id: "straight-back", drill_version: 99, started_at: "2026-12-18T19:00:00.000Z", attempts: [{ t_ms: 0, made: true }] });
  await page.goto("/#/session");
  await page.reload();
  await expect(page.getByText("not in this version of the app")).toBeVisible();
  page.once("dialog", (d) => d.accept());
  await page.getByTestId("discard").click();
  await page.goto("/#/");
  await expect(page.getByTestId("open-session")).toHaveCount(0);
  expect(await stored(page)).toEqual([]);
});

// Handoff P0-03: storage that cannot be opened must not let a session start, and Retry recovers once it opens.
test("storage that cannot be opened blocks scoring until Retry succeeds", async ({ page }) => {
  await page.addInitScript(() => {
    const open = indexedDB.open.bind(indexedDB);
    (window as { deny?: boolean }).deny = true;
    indexedDB.open = (...a: Parameters<IDBFactory["open"]>) => {
      if ((window as { deny?: boolean }).deny) throw new DOMException("denied by the test", "SecurityError");
      return open(...a);
    };
  });
  await page.goto("/");
  await expect(page.getByRole("alert")).toContainText("denied by the test");
  await openDrill(page, "Straight back to the tip");
  await expect(page.getByTestId("start")).toBeDisabled();
  await expect(page.getByTestId("storage-hint")).toBeVisible();

  await page.evaluate(() => ((window as { deny?: boolean }).deny = false));
  await page.getByTestId("retry").click();
  await expect(page.getByRole("alert")).toHaveCount(0);
  await page.getByTestId("start").click();
  await page.getByTestId("made").click();
  await expect(page.getByTestId("score")).toHaveText("1 of 1");
  expect(await stored(page)).toHaveLength(1);
});

// Handoff P0-03: a failed attempt write says so, keeps the choices and counts once when retried.
test("a points attempt that fails to save keeps its choices and saves once on retry", async ({ page }) => {
  await page.addInitScript(() => {
    const put = IDBObjectStore.prototype.put;
    (window as { failPut?: boolean }).failPut = true;
    IDBObjectStore.prototype.put = function (this: IDBObjectStore, ...a: Parameters<IDBObjectStore["put"]>) {
      const r = put.apply(this, a);
      if (this.name === "sessions" && (window as { failPut?: boolean }).failPut) r.addEventListener("success", () => this.transaction.abort());
      return r;
    };
  });
  await page.goto("/");
  await openDrill(page, "Stop, follow, draw on one line");
  await page.getByTestId("start").click();
  await page.getByRole("button", { name: "ball 1 +1" }).click();
  await page.getByTestId("save-attempt").click();
  await expect(page.getByRole("alert")).toContainText("Attempt not saved. Try again.");
  await expect(page.getByRole("button", { name: "ball 1 +1" })).toHaveAttribute("aria-pressed", "true");
  await expect(page.getByTestId("score")).toHaveText("no attempts");

  await page.evaluate(() => ((window as { failPut?: boolean }).failPut = false));
  await page.getByTestId("save-attempt").click();
  await expect(page.getByTestId("score")).toHaveText("1 point");
  await expect(page.getByRole("alert")).toHaveCount(0);
  expect(((await stored(page)) as { attempts: unknown[] }[])[0]!.attempts).toHaveLength(1);
});

// Handoff P0-03: a refused request to keep the data is not a storage failure.
test("a refused persistence request leaves the app usable and the answer unknown", async ({ page }) => {
  await page.addInitScript(() => {
    navigator.storage.persist = () => Promise.reject(new Error("refused by the test"));
  });
  await page.goto("/#/data");
  await expect(page.getByTestId("export")).toBeEnabled();
  await expect(page.getByRole("alert")).toHaveCount(0);
  await expect(page.getByTestId("persisted")).toContainText("does not say");
});

test("an undo whose delete the device aborts keeps the stored attempt", async ({ page }) => {
  await page.addInitScript(() => {
    const del = IDBObjectStore.prototype.delete;
    IDBObjectStore.prototype.delete = function (this: IDBObjectStore, ...a: Parameters<IDBObjectStore["delete"]>) {
      const r = del.apply(this, a);
      r.addEventListener("success", () => this.transaction.abort());
      return r;
    };
  });
  await page.goto("/");
  await openDrill(page, "Straight back to the tip");
  await page.getByTestId("start").click();
  await page.getByTestId("made").click();
  await expect(page.getByTestId("score")).toHaveText("1 of 1");
  await page.getByTestId("undo").click();
  await expect(page.getByRole("alert")).toContainText("Could not use this device's storage.");
  await expect(page.getByTestId("score")).toHaveText("1 of 1");
  expect(((await stored(page)) as { attempts: unknown[] }[])[0]!.attempts).toHaveLength(1);
  await page.reload();
  await expect(page.getByTestId("score")).toHaveText("1 of 1");
});

test("a load that fails after reading the sessions offers no session to play until Retry", async ({ page }) => {
  await page.addInitScript(() => {
    const get = IDBObjectStore.prototype.get;
    IDBObjectStore.prototype.get = function (this: IDBObjectStore, ...a: Parameters<IDBObjectStore["get"]>) {
      if (this.name === "meta" && localStorage.getItem("failMeta")) throw new DOMException("meta read denied by the test", "UnknownError");
      return get.apply(this, a);
    };
  });
  await page.goto("/");
  await openDrill(page, "Straight back to the tip");
  await page.getByTestId("start").click();
  await page.getByTestId("made").click();
  await expect(page.getByTestId("score")).toHaveText("1 of 1");

  await page.evaluate(() => localStorage.setItem("failMeta", "1"));
  await page.goto("/#/");
  await page.reload();
  await expect(page.getByRole("alert")).toContainText("meta read denied by the test");
  await expect(page.getByTestId("open-session")).toHaveCount(0);

  await page.evaluate(() => localStorage.removeItem("failMeta"));
  await page.getByTestId("retry").click();
  await expect(page.getByTestId("open-session")).toBeVisible();
  await expect(page.getByRole("alert")).toHaveCount(0);
});

test("an import whose identity read throws stores nothing and says so", async ({ page }) => {
  await page.addInitScript(() => {
    const get = IDBObjectStore.prototype.get;
    IDBObjectStore.prototype.get = function (this: IDBObjectStore, ...a: Parameters<IDBObjectStore["get"]>) {
      if (this.name === "meta" && (window as { failGet?: boolean }).failGet) throw new DOMException("meta read denied by the test", "UnknownError");
      return get.apply(this, a);
    };
  });
  await page.goto("/#/data");
  await expect(page.getByTestId("export")).toBeEnabled();
  const { install } = await dump(page);
  await page.evaluate(() => ((window as { failGet?: boolean }).failGet = true));
  const s = { schema_version: 1, id: "6f1c2d4e-8a9b-4c3d-9e2f-1a2b3c4d5e6f", drill_id: "three-ball-pattern", drill_version: 1, started_at: "2026-12-18T19:00:00.000Z", ended_at: "2026-12-18T19:05:00.000Z", score: 1, attempts: [{ t_ms: 0, made: true }] };
  const text = JSON.stringify({ schema_version: 1, exported_at: "2026-12-19T19:00:00.000Z", ...install, sessions: [s] });
  await page.getByTestId("import").setInputFiles({ name: "backup.json", mimeType: "application/json", buffer: Buffer.from(text) });
  await expect(page.getByTestId("import-result")).toContainText("Nothing was changed");
  await page.evaluate(() => ((window as { failGet?: boolean }).failGet = false));
  expect(await stored(page)).toEqual([]);
});
