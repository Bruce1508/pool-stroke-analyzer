import { readFileSync } from "node:fs";
import { expect, test, type BrowserContext, type Page } from "@playwright/test";
import { dump, endAndOpenHistory, openDrill, type Row, validateExport } from "./helpers";

// Two pages of one context share the origin's IndexedDB, as two tabs of one browser do (handoff P0-02).
async function tabs(context: BrowserContext): Promise<[Page, Page]> {
  return [await context.newPage(), await context.newPage()];
}

async function startDrill(page: Page, title: string) {
  await page.goto("/#/");
  await openDrill(page, title);
  await page.getByTestId("start").click();
}

const attempts = async (page: Page) => ((await dump(page)).sessions as { attempts: Row[] }[]).map((s) => s.attempts);
const STALE = "Another tab changed your sessions";

test("a stale tab cannot overwrite attempts another tab saved", async ({ context }) => {
  const [a, b] = await tabs(context);
  await startDrill(a, "Six-ball runout");
  await a.getByTestId("made").click();
  await expect(a.getByTestId("status")).toContainText("Run 1: 1 made");

  await b.goto("/#/session");
  await expect(b.getByTestId("status")).toContainText("Run 1: 1 made");

  await a.getByTestId("made").click();
  await a.getByTestId("made").click();
  await expect(a.getByTestId("status")).toContainText("Run 1: 3 made");

  await b.getByTestId("missed").click();
  await expect(b.getByRole("alert")).toContainText(STALE);
  await expect(b.getByTestId("status")).toContainText("Run 1: 3 made");

  await a.reload();
  await expect(a.getByTestId("status")).toContainText("Run 1: 3 made");
  expect(await attempts(a)).toEqual([[expect.objectContaining({ made: true, run: 1 }), expect.objectContaining({ made: true, run: 1 }), expect.objectContaining({ made: true, run: 1 })]]);

  await b.getByTestId("missed").click();
  await expect(b.getByTestId("status")).toContainText("Run 2: 0 made");
  await expect(b.getByRole("alert")).toHaveCount(0);
  expect((await attempts(a))[0]).toHaveLength(4);
});

test("two tabs starting different drills keep one open session", async ({ context }) => {
  const [a, b] = await tabs(context);
  await startDrill(a, "Straight back to the tip");
  await startDrill(b, "Three-ball pattern");
  await a.getByTestId("made").click();
  await expect(a.getByTestId("score")).toHaveText("1 of 1");

  await b.getByTestId("made").click();
  await expect(b.getByRole("alert")).toContainText(STALE);
  await expect(b.getByRole("heading", { name: "Straight back to the tip" })).toBeVisible();
  await expect(b.getByTestId("score")).toHaveText("1 of 1");
  expect(await attempts(a)).toEqual([[expect.objectContaining({ made: true })]]);
  expect((await dump(a)).sessions[0]).toMatchObject({ drill_id: "straight-back" });
});

test("two tabs saving their first attempts at once keep exactly one open session", async ({ context }) => {
  for (let round = 0; round < 5; round++) {
    const [a, b] = await tabs(context);
    await startDrill(a, "Straight back to the tip");
    await startDrill(b, round % 2 ? "Straight back to the tip" : "Three-ball pattern");
    await Promise.all([a.getByTestId("made").click(), b.getByTestId("made").click()]);
    await expect.poll(async () => (await a.getByRole("alert").count()) + (await b.getByRole("alert").count())).toBe(1);

    const rows = (await dump(a)).sessions as { drill_id: string; attempts: Row[] }[];
    expect(rows).toHaveLength(1);
    expect(rows[0]!.attempts).toHaveLength(1);
    const loser = (await a.getByRole("alert").count()) ? a : b;
    await expect(loser.getByTestId("score")).toHaveText("1 of 1");
    await loser.reload();
    await expect(loser.getByTestId("score")).toHaveText("1 of 1");

    await a.close();
    await b.close();
    const wipe = await context.newPage();
    await wipe.goto("/icon.svg");
    await wipe.evaluate(() => new Promise((done, fail) => Object.assign(indexedDB.deleteDatabase("strokelab"), { onsuccess: done, onerror: fail })));
    await wipe.close();
  }
});

test("a stale tab cannot end a session without the attempts another tab added", async ({ context }) => {
  const [a, b] = await tabs(context);
  await startDrill(a, "Straight back to the tip");
  await a.getByTestId("made").click();
  await expect(a.getByTestId("score")).toHaveText("1 of 1");
  await b.goto("/#/session");
  await expect(b.getByTestId("score")).toHaveText("1 of 1");

  await a.getByTestId("missed").click();
  await expect(a.getByTestId("score")).toHaveText("1 of 2");
  await b.getByTestId("end").click();
  await expect(b.getByRole("alert")).toContainText(STALE);
  await expect(b.getByTestId("score")).toHaveText("1 of 2");
  const rows = (await dump(a)).sessions;
  expect(rows).toHaveLength(1);
  expect(rows[0]!.ended_at).toBeUndefined();
  expect(rows[0]!.attempts).toEqual([expect.objectContaining({ made: true }), expect.objectContaining({ made: false })]);
});

test("a stale tab cannot discard attempts another tab added", async ({ context }) => {
  const [a, b] = await tabs(context);
  await startDrill(a, "Straight back to the tip");
  await a.getByTestId("made").click();
  await expect(a.getByTestId("score")).toHaveText("1 of 1");
  await b.goto("/#/session");
  await expect(b.getByTestId("score")).toHaveText("1 of 1");

  await b.goto("/#/");
  await expect(b.getByTestId("open-session")).toBeVisible();
  await a.getByTestId("made").click();
  await expect(a.getByTestId("score")).toHaveText("2 of 2");
  b.once("dialog", (d) => d.accept());
  await b.getByTestId("discard").click();
  await expect(b.getByRole("alert")).toContainText(STALE);
  await expect(b.getByTestId("open-session")).toBeVisible();
  expect((await attempts(a))[0]).toHaveLength(2);
});

test("a stale tab does not bring back a session another tab discarded", async ({ context }) => {
  const [a, b] = await tabs(context);
  await startDrill(a, "Straight back to the tip");
  await a.getByTestId("made").click();
  await expect(a.getByTestId("score")).toHaveText("1 of 1");
  await b.goto("/#/session");
  await expect(b.getByTestId("score")).toHaveText("1 of 1");

  await a.goto("/#/");
  a.once("dialog", (d) => d.accept());
  await a.getByTestId("discard").click();
  await expect(a.getByTestId("open-session")).toHaveCount(0);
  await b.getByTestId("made").click();
  await expect(b.getByRole("alert")).toContainText(STALE);
  await expect(b.getByText("No session is open.")).toBeVisible();
  expect(await attempts(a)).toEqual([]);
});

test("a tab whose database another tab deleted does not write from its old copy", async ({ context }) => {
  const [a, b] = await tabs(context);
  await startDrill(a, "Straight back to the tip");
  await a.getByTestId("made").click();
  await expect(a.getByTestId("score")).toHaveText("1 of 1");

  await b.goto("/icon.svg");
  await b.evaluate(() => new Promise((done, fail) => Object.assign(indexedDB.deleteDatabase("strokelab"), { onsuccess: done, onerror: fail })));
  await a.getByTestId("made").click();
  await expect(a.getByRole("alert")).toContainText(STALE);
  await expect(a.getByText("No session is open.")).toBeVisible();
  expect(await attempts(a)).toEqual([]);
});

test("a stale tab does not reopen a session another tab ended", async ({ context }) => {
  const [a, b] = await tabs(context);
  await startDrill(a, "Straight back to the tip");
  await a.getByTestId("made").click();
  await expect(a.getByTestId("score")).toHaveText("1 of 1");
  await b.goto("/#/session");
  await expect(b.getByTestId("score")).toHaveText("1 of 1");

  await endAndOpenHistory(a);
  await expect(a.getByTestId("best")).toHaveText("1 of 1");
  await b.getByTestId("made").click();
  await expect(b.getByRole("alert")).toContainText(STALE);
  await expect(b.getByText("No session is open.")).toBeVisible();
  const rows = (await dump(a)).sessions;
  expect(rows).toHaveLength(1);
  expect(rows[0]).toMatchObject({ score: 1, ended_at: expect.any(String) });
  expect(rows[0]!.attempts).toHaveLength(1);
});

test("a stale tab does not bring back a session another tab undid to nothing", async ({ context }) => {
  const [a, b] = await tabs(context);
  await startDrill(a, "Straight back to the tip");
  await a.getByTestId("made").click();
  await expect(a.getByTestId("score")).toHaveText("1 of 1");
  await b.goto("/#/session");
  await expect(b.getByTestId("score")).toHaveText("1 of 1");

  await a.getByTestId("undo").click();
  await expect(a.getByTestId("score")).toHaveText("no attempts");
  await b.getByTestId("made").click();
  await expect(b.getByRole("alert")).toContainText(STALE);
  await expect(b.getByText("No session is open.")).toBeVisible();
  expect(await attempts(a)).toEqual([]);

  await a.getByTestId("missed").click();
  await expect(a.getByTestId("score")).toHaveText("0 of 1");
  expect(await attempts(a)).toEqual([[expect.objectContaining({ made: false })]]);
});

test("an undo from a stale tab does not delete a different attempt", async ({ context }) => {
  const [a, b] = await tabs(context);
  await startDrill(a, "Straight back to the tip");
  await a.getByTestId("made").click();
  await expect(a.getByTestId("score")).toHaveText("1 of 1");
  await b.goto("/#/session");
  await expect(b.getByTestId("score")).toHaveText("1 of 1");

  await a.getByTestId("undo").click();
  await a.getByTestId("missed").click();
  await expect(a.getByTestId("score")).toHaveText("0 of 1");
  await b.getByTestId("undo").click();
  await expect(b.getByRole("alert")).toContainText(STALE);
  await expect(b.getByTestId("score")).toHaveText("0 of 1");
  expect(await attempts(a)).toEqual([[expect.objectContaining({ made: false })]]);
});

test("an export from a stale tab holds what the other tab saved", async ({ context }) => {
  const [a, b] = await tabs(context);
  await startDrill(a, "Straight back to the tip");
  await a.getByTestId("made").click();
  await expect(a.getByTestId("score")).toHaveText("1 of 1");
  await b.goto("/#/data");
  await b.getByTestId("export").and(b.locator(":enabled")).waitFor();
  await a.getByTestId("made").click();
  await expect(a.getByTestId("score")).toHaveText("2 of 2");

  const [download] = await Promise.all([b.waitForEvent("download"), b.getByTestId("export").click()]);
  const file = JSON.parse(readFileSync(await download.path(), "utf8"));
  expect(validateExport(file), JSON.stringify(validateExport.errors)).toBe(true);
  expect(file.sessions).toEqual((await dump(a)).sessions);
  expect(file.sessions[0].attempts).toHaveLength(2);
});

test("an import in a stale tab does not open a second session", async ({ context }) => {
  const [a, b] = await tabs(context);
  await b.goto("/#/data");
  await b.getByTestId("export").and(b.locator(":enabled")).waitFor();
  const { install } = await dump(b);
  await startDrill(a, "Straight back to the tip");
  await a.getByTestId("made").click();
  await expect(a.getByTestId("score")).toHaveText("1 of 1");

  const open = { schema_version: 1, id: "6f1c2d4e-8a9b-4c3d-9e2f-1a2b3c4d5e6f", drill_id: "three-ball-pattern", drill_version: 1, started_at: "2026-12-18T19:00:00.000Z", attempts: [{ t_ms: 0, made: true }] };
  const text = JSON.stringify({ schema_version: 1, exported_at: "2026-12-19T19:00:00.000Z", ...install, sessions: [open] });
  await b.getByTestId("import").setInputFiles({ name: "backup.json", mimeType: "application/json", buffer: Buffer.from(text) });
  await expect(b.getByTestId("import-result")).toContainText("1 open session was skipped");
  const rows = (await dump(a)).sessions;
  expect(rows).toHaveLength(1);
  expect(rows[0]).toMatchObject({ drill_id: "straight-back", attempts: [expect.objectContaining({ made: true })] });
});

test("an upgrade blocked by an old tab is reported, and Retry opens once that tab lets go", async ({ context }) => {
  const [old, a] = await tabs(context);
  await old.goto("/icon.svg");
  await old.evaluate(
    () =>
      new Promise<void>((resolve, reject) => {
        const r = indexedDB.open("strokelab", 1);
        r.onupgradeneeded = () => r.result.createObjectStore("sessions", { keyPath: "id" });
        r.onsuccess = () => ((window as { held?: IDBDatabase }).held = r.result) && resolve();
        r.onerror = () => reject(r.error);
      }),
  );
  await a.goto("/");
  await expect(a.getByRole("alert")).toContainText("older version open");
  await openDrill(a, "Straight back to the tip");
  await expect(a.getByTestId("start")).toBeDisabled();

  await old.evaluate(() => (window as { held?: IDBDatabase }).held!.close());
  await a.getByTestId("retry").click();
  await expect(a.getByRole("alert")).toHaveCount(0);
  await a.getByTestId("start").click();
  await a.getByTestId("made").click();
  await expect(a.getByTestId("score")).toHaveText("1 of 1");
  expect((await dump(a)).sessions).toHaveLength(1);
});

test("choices ticked in a stale tab do not carry over to the session it switches to", async ({ context }) => {
  const [a, b] = await tabs(context);
  await startDrill(a, "Straight back to the tip");
  await startDrill(b, "Stop, follow, draw on one line");
  await a.getByTestId("made").click();
  await expect(a.getByTestId("score")).toHaveText("1 of 1");

  await b.getByRole("button", { name: "ball 1 +1" }).click();
  await b.getByTestId("save-attempt").click();
  await expect(b.getByRole("alert")).toContainText(STALE);
  await expect(b.getByRole("heading", { name: "Straight back to the tip" })).toBeVisible();
  await expect(b.getByTestId("undo")).toBeEnabled();
  await expect(b.getByTestId("end")).toBeEnabled();
});

test("an export from a stale tab carries the install identity another tab imported", async ({ context }) => {
  const [a, b] = await tabs(context);
  await b.goto("/#/data");
  await b.getByTestId("export").and(b.locator(":enabled")).waitFor();
  await a.goto("/#/data");
  await a.getByTestId("export").and(a.locator(":enabled")).waitFor();
  const other = "0e9f3a52-7c1d-4b8e-a6f2-3d5c9b1e7a40";
  const text = JSON.stringify({ schema_version: 1, exported_at: "2026-12-19T19:00:00.000Z", install_id: other, install_ids: [other], stats_enabled: false, sessions: [] });
  await a.getByTestId("import").setInputFiles({ name: "backup.json", mimeType: "application/json", buffer: Buffer.from(text) });
  await expect(a.getByTestId("import-result")).toContainText("Restored");

  const [download] = await Promise.all([b.waitForEvent("download"), b.getByTestId("export").click()]);
  const file = JSON.parse(readFileSync(await download.path(), "utf8"));
  const { install } = await dump(a);
  expect(file.install_id).toBe(other);
  expect(file.install_ids).toEqual(install!.install_ids);
});
