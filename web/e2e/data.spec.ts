import { readFileSync } from "node:fs";
import { devices, expect, test, type Page } from "@playwright/test";
import { dump, endAndOpenHistory, type Row, seed, validateExport, waitLoaded } from "./helpers";

async function play(page: Page, title: string, taps: string[]) {
  await page.goto("/#/");
  await page.getByRole("link", { name: new RegExp(title) }).click();
  await page.getByTestId("start").click();
  for (const t of taps) await page.getByTestId(t).click();
  await endAndOpenHistory(page);
  await expect(page.getByTestId("best")).toBeVisible();
}

async function exportFile(page: Page): Promise<string> {
  await page.goto("/#/data");
  const [download] = await Promise.all([page.waitForEvent("download"), page.getByTestId("export").click()]);
  expect(download.suggestedFilename()).toMatch(/^strokelab-sessions-\d{4}-\d{2}-\d{2}\.json$/);
  return readFileSync(await download.path(), "utf8");
}

async function importFile(page: Page, text: string, name = "backup.json") {
  await page.goto("/#/data");
  await page.getByTestId("import").setInputFiles({ name, mimeType: "application/json", buffer: Buffer.from(text) });
}

// PRD R15, A1 exit check: an export imported on another device is equal field by field, and importing it twice adds nothing.
test("export, import on a fresh device, equal field by field, twice adds nothing", async ({ page, browser }) => {
  await page.goto("/");
  await play(page, "Straight back to the tip", ["made", "missed", "made"]);
  await play(page, "Diagonal stop shot ladder", ["made", "made", "missed"]);
  const text = await exportFile(page);
  const file = JSON.parse(text);
  expect(validateExport(file), JSON.stringify(validateExport.errors)).toBe(true);
  const here = await dump(page);
  expect(file.sessions).toHaveLength(2);
  expect(file.install_id).toBe(here.install!.install_id);

  const other = await browser.newContext({ ...devices["Pixel 7"], baseURL: "http://localhost:4173" });
  const phone = await other.newPage();
  await waitLoaded(phone);
  const before = await dump(phone);
  await importFile(phone, text);
  await expect(phone.getByTestId("import-result")).toHaveText("Imported: 2 new, 0 updated, 0 already here.");
  const after = await dump(phone);
  const byId = (rows: Row[]) => [...rows].sort((a, b) => String(a.id).localeCompare(String(b.id)));
  expect(byId(after.sessions)).toEqual(byId(file.sessions));
  expect(after.install).toEqual({ install_id: file.install_id, install_ids: [before.install!.install_id, file.install_id], stats_enabled: false });

  await importFile(phone, text);
  await expect(phone.getByTestId("import-result")).toHaveText("Imported: 0 new, 0 updated, 2 already here.");
  expect(byId((await dump(phone)).sessions)).toEqual(byId(after.sessions));
  await phone.goto("/#/drill/straight-back");
  await expect(phone.getByTestId("best")).toHaveText("2 of 3");
  await phone.screenshot({ path: "test-results/data-1-imported-progress.png", fullPage: true });
  await other.close();
});

test("a broken, newer or oversized file is refused and changes nothing", async ({ page }) => {
  await page.goto("/");
  await play(page, "Three-ball pattern", ["made"]);
  const text = await exportFile(page);
  const before = await dump(page);

  await importFile(page, text.slice(0, -30));
  await expect(page.getByTestId("import-result")).toContainText("cut short");
  await page.screenshot({ path: "test-results/data-2-refused.png", fullPage: true });
  await importFile(page, JSON.stringify({ ...JSON.parse(text), schema_version: 2 }));
  await expect(page.getByTestId("import-result")).toContainText("newer version of strokelab");
  await importFile(page, " ".repeat(10 * 1024 * 1024 + 1));
  await expect(page.getByTestId("import-result")).toContainText("too large");
  const changed = JSON.parse(text);
  changed.sessions[0].score = 0;
  await importFile(page, JSON.stringify(changed));
  await expect(page.getByTestId("import-result")).toContainText("does not match its drill");

  expect(await dump(page)).toEqual(before);
});

test("sessions stored by the A1-4 app survive the database upgrade", async ({ page }) => {
  await page.goto("/icon.svg");
  await page.evaluate(
    () =>
      new Promise<void>((resolve, reject) => {
        const r = indexedDB.open("strokelab", 1);
        r.onupgradeneeded = () => r.result.createObjectStore("sessions", { keyPath: "id" });
        r.onsuccess = () => {
          const tx = r.result.transaction("sessions", "readwrite");
          tx.objectStore("sessions").put({
            schema_version: 1, id: "1b9d6bcd-bbfd-4b2d-9b5d-ab8dfbbd4bed", drill_id: "straight-back", drill_version: 1,
            started_at: "2026-12-18T19:00:00.000Z", ended_at: "2026-12-18T19:05:00.000Z", score: 1, attempts: [{ t_ms: 0, made: true }],
          });
          tx.oncomplete = () => {
            r.result.close();
            resolve();
          };
          tx.onerror = () => reject(tx.error);
        };
        r.onerror = () => reject(r.error);
      }),
  );
  await page.goto("/#/drill/straight-back");
  await expect(page.getByTestId("best")).toHaveText("1 of 1");
  await waitLoaded(page);
  const { sessions, install } = await dump(page);
  expect(sessions).toHaveLength(1);
  expect(install!.install_ids).toEqual([install!.install_id]);
});

test("the data page reports whether the browser keeps the data", async ({ page }) => {
  await waitLoaded(page);
  await expect.poll(async () => typeof (await dump(page)).device?.persisted).toBe("boolean");
  const persisted = (await dump(page)).device!.persisted;
  await expect(page.getByTestId("persisted")).toHaveText(persisted ? "This browser has agreed to keep the app's data." : /may clear the app's data/);
});

// Review A1-5 F1: a damaged install record is replaced on start, so export stays valid and the hint cannot write a record without an id.
test("a stored install record without an id is replaced, and export stays valid", async ({ page }) => {
  await waitLoaded(page);
  await seed(page, "meta", { home_hint_dismissed: true }, "install");
  await page.reload();
  await waitLoaded(page);
  const { install } = await dump(page);
  expect(install!.install_ids).toEqual([install!.install_id]);
  const file = JSON.parse(await exportFile(page));
  expect(validateExport(file), JSON.stringify(validateExport.errors)).toBe(true);
});

test.describe("on iPhone Safari", () => {
  test.use({ userAgent: "Mozilla/5.0 (iPhone; CPU iPhone OS 18_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.5 Mobile/15E148 Safari/604.1" });

  test("the app explains how to add it to the Home Screen until dismissed", async ({ page }) => {
    await page.goto("/");
    await expect(page.getByTestId("home-hint")).toContainText("Add to Home Screen");
    await page.screenshot({ path: "test-results/data-3-home-hint.png", fullPage: true });
    await page.getByTestId("hint-dismiss").click();
    await expect(page.getByTestId("home-hint")).toHaveCount(0);
    await expect.poll(async () => (await dump(page)).device?.home_hint_dismissed).toBe(true);
    await page.reload();
    await waitLoaded(page);
    await page.goto("/#/");
    await expect(page.getByTestId("drill").first()).toBeVisible();
    await expect(page.getByTestId("home-hint")).toHaveCount(0);
  });
});

// Review A1-5 F3: a flag written in one tab after another tab imported must not drop the imported install ids.
test("a hint dismissed in a tab loaded before an import keeps the imported install ids", async ({ browser }) => {
  const iphone = "Mozilla/5.0 (iPhone; CPU iPhone OS 18_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.5 Mobile/15E148 Safari/604.1";
  const ctx = await browser.newContext({ ...devices["Pixel 7"], userAgent: iphone, baseURL: "http://localhost:4173" });
  const a = await ctx.newPage();
  const b = await ctx.newPage();
  await waitLoaded(a);
  await waitLoaded(b);
  const other = "00000000-0000-4000-8000-000000000777";
  await importFile(a, JSON.stringify({ schema_version: 1, exported_at: "2026-12-18T19:00:00.000Z", install_id: other, install_ids: [other], stats_enabled: false, sessions: [] }));
  await expect(a.getByTestId("import-result")).toHaveText("Imported: 0 new, 0 updated, 0 already here.");
  await b.goto("/#/");
  await b.getByTestId("hint-dismiss").click();
  await expect.poll(async () => (await dump(b)).device?.home_hint_dismissed).toBe(true);
  expect((await dump(b)).install!.install_ids).toContain(other);
  await ctx.close();
});

test("Android Chrome gets no Home Screen hint", async ({ page }) => {
  test.skip(/iPhone|iPad/.test(await page.evaluate(() => navigator.userAgent)), "this case is about Android; on an iPhone the hint is expected");
  await waitLoaded(page);
  await page.goto("/#/");
  await expect(page.getByTestId("drill").first()).toBeVisible();
  await expect(page.getByTestId("home-hint")).toHaveCount(0);
});

test("the manifest lists PNG icons, one maskable, and the page links an apple-touch-icon", async ({ page }) => {
  await page.goto("/");
  const manifest = await (await page.request.get((await page.locator('link[rel="manifest"]').getAttribute("href"))!)).json();
  const pngs = manifest.icons.filter((i: { type: string }) => i.type === "image/png");
  expect(pngs.map((i: { sizes: string }) => i.sizes)).toEqual(expect.arrayContaining(["192x192", "512x512"]));
  expect(pngs.some((i: { purpose?: string }) => i.purpose === "maskable")).toBe(true);
  for (const i of pngs) expect((await page.request.get(`/${i.src}`)).headers()["content-type"]).toBe("image/png");
  const touch = await page.locator('link[rel="apple-touch-icon"]').getAttribute("href");
  expect((await page.request.get(touch!)).headers()["content-type"]).toBe("image/png");
});

// D40: the app works under the CSP Vercel sends (vite preview sends the same headers from vercel.json).
test("a session, an export and an import run under the deployed CSP with no violation", async ({ page }) => {
  const violations: string[] = [];
  page.on("console", (m) => {
    if (/Content Security Policy|Refused to/.test(m.text())) violations.push(m.text());
  });
  const res = await page.goto("/");
  expect(res!.headers()["content-security-policy"]).toContain("script-src 'self'");
  expect(res!.headers()["content-security-policy"]).not.toContain("unsafe-eval");
  await play(page, "Straight back to the tip", ["made", "missed"]);
  const text = await exportFile(page);
  await importFile(page, text);
  await expect(page.getByTestId("import-result")).toHaveText("Imported: 0 new, 0 updated, 1 already here.");
  await importFile(page, text.slice(0, -10));
  await expect(page.getByTestId("import-result")).toContainText("cut short");
  expect(violations).toEqual([]);
});

test("points backups preserve v1 exactly and reject impossible v2 attempts atomically", async ({ page, browser }) => {
  await waitLoaded(page);
  const old = {
    schema_version: 1, id: "1b9d6bcd-bbfd-4b2d-9b5d-ab8dfbbd4bed", drill_id: "lag-to-the-head-rail", drill_version: 1,
    started_at: "2026-12-18T19:00:00.000Z", ended_at: "2026-12-18T19:05:00.000Z", score: 4,
    attempts: [{ t_ms: 0, made: true, points: 4 }],
  };
  await seed(page, "sessions", old);
  await page.reload();
  await page.goto("/#/drill/lag-to-the-head-rail");
  await page.getByTestId("start").click();
  await page.getByTestId("save-attempt").click();
  await endAndOpenHistory(page);
  await expect(page.getByTestId("best")).toHaveCount(2);
  const text = await exportFile(page);
  const file = JSON.parse(text);
  expect(file.sessions).toContainEqual(old);
  const current = file.sessions.find((s: Row) => s.drill_version === 2);
  expect(current.score).toBe(0);
  const other = await browser.newPage({ baseURL: "http://localhost:4173" });
  await waitLoaded(other);
  const before = await dump(other);
  current.score = 2;
  current.attempts[0] = { t_ms: 0, made: true, points: 2 };
  await importFile(other, JSON.stringify(file));
  await expect(other.getByTestId("import-result")).toContainText("points cannot be earned");
  expect(await dump(other)).toEqual(before);
  await importFile(other, text);
  await expect(other.getByTestId("import-result")).toContainText("2 new");
  expect(JSON.parse(await exportFile(other)).sessions).toEqual(JSON.parse(text).sessions);
  await other.close();
});

test("an upgrade preserves previously unknown invalid scores without ranking or resuming them", async ({ page }) => {
  await waitLoaded(page);
  const finished = {
    schema_version: 1, id: "1b9d6bcd-bbfd-4b2d-9b5d-ab8dfbbd4bed", drill_id: "lag-to-the-head-rail", drill_version: 2,
    started_at: "2026-12-18T19:00:00.000Z", ended_at: "2026-12-18T19:05:00.000Z", score: 2,
    attempts: [{ t_ms: 0, made: true, points: 2 }],
  };
  const open = {
    schema_version: 1, id: "1b9d6bcd-bbfd-4b2d-9b5d-ab8dfbbd4bee", drill_id: finished.drill_id, drill_version: 2,
    started_at: "2026-12-18T20:00:00.000Z", attempts: [{ t_ms: 0, made: true }],
  };
  await seed(page, "sessions", finished);
  await seed(page, "sessions", open);
  await page.reload();
  await page.goto("/#/drill/lag-to-the-head-rail");
  await expect(page.getByTestId("drill-view")).toContainText("excluded from progress");
  await expect(page.getByTestId("best")).toHaveCount(0);
  await page.goto("/#/session");
  await expect(page.getByRole("alert")).toContainText("cannot be resumed");
  await expect(page.getByTestId("save-attempt")).toHaveCount(0);
  expect(JSON.parse(await exportFile(page)).sessions).toEqual([finished, open]);
  await expect(page.getByTestId("import-result")).toContainText("cannot import it back");
});

test("a shared session id with a different drill version reports a conflict", async ({ page }) => {
  await waitLoaded(page);
  await page.goto("/#/drill/lag-to-the-head-rail");
  await page.getByTestId("start").click();
  await page.getByTestId("save-attempt").click();
  const backup = JSON.parse(await exportFile(page));
  const before = await dump(page);
  Object.assign(backup.sessions[0], { drill_version: 1, score: 0, ended_at: backup.exported_at });
  await importFile(page, JSON.stringify(backup));
  await expect(page.getByTestId("import-result")).toContainText("different drill or version");
  expect(await dump(page)).toEqual(before);
});
