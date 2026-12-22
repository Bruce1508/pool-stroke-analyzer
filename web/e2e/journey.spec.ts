import { readdirSync, readFileSync } from "node:fs";
import { expect, test } from "@playwright/test";
import { labelPx } from "../src/labels";
import { dump, endAndOpenHistory, openDrill } from "./helpers";

const DRILLS = new URL("../../drills/", import.meta.url);
const drillFiles: { id: string; title: string }[] = readdirSync(DRILLS).filter((f) => f.endsWith(".json")).map((f) => JSON.parse(readFileSync(new URL(f, DRILLS), "utf8")));

test("a first visit offers one drill to start, and a return visit offers the last result and Repeat", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByTestId("start-here")).toContainText("Straight back to the tip");
  await expect(page.getByTestId("last-time")).toHaveCount(0);
  await page.getByTestId("start-here").getByRole("link", { name: "Open this drill" }).click();
  await page.getByTestId("start").click();
  await page.getByTestId("made").click();
  await expect(page.getByTestId("announce")).toHaveText("Attempt 1 saved: made. 1 of 1.");
  await page.getByTestId("missed").click();
  await expect(page.getByTestId("announce")).toHaveText("Attempt 2 saved: missed. 1 of 2.");
  await expect(page.getByTestId("announce")).toHaveAttribute("aria-live", "polite");
  await page.getByTestId("undo").click();
  await expect(page.getByTestId("announce")).toHaveText("Last attempt removed. 1 of 1.");
  await page.getByTestId("missed").click();
  await endAndOpenHistory(page);

  await page.goto("/#/");
  await expect(page.getByTestId("start-here")).toHaveCount(0);
  await expect(page.getByTestId("last-time")).toContainText("1 of 2");
  await expect(page.getByTestId("last-time")).toContainText("50% made · 2 of 20 attempts");
  await page.screenshot({ path: "test-results/journey-5-home-return.png" });
  await page.getByTestId("repeat").click();
  await expect(page.getByTestId("session")).toContainText("Straight back to the tip");
  await expect(page.getByTestId("score")).toHaveText("no attempts");
  await expect(page.getByTestId("announce")).toHaveText("");
});

test("a result link says what it can show when the record is missing or still open", async ({ page }) => {
  await page.goto("/#/result/1b9d6bcd-bbfd-4b2d-9b5d-ab8dfbbd4bed");
  await expect(page.getByText("This result is not on this device.")).toBeVisible();

  await page.goto("/#/");
  await openDrill(page, "Three-ball pattern");
  await page.getByTestId("start").click();
  await page.getByTestId("made").click();
  await expect(page.getByTestId("score")).toHaveText("1 of 1");
  const id = String((await dump(page)).sessions[0]!.id);
  await page.goto(`/#/result/${id}`);
  await expect(page.getByText("This session is still open.")).toBeVisible();
  await page.getByRole("link", { name: "Resume" }).last().click();
  await expect(page.getByTestId("score")).toHaveText("1 of 1");
});

test("the larger table opens upright, closes with Escape and returns focus; positions are also in words", async ({ page }) => {
  await page.goto("/");
  await openDrill(page, "Side cut to the foot spot");
  await page.getByText("Positions in words").click();
  await expect(page.getByTestId("legend")).toContainText("1 ball: 4 diamonds from the head rail, 0.5 from the left rail, into the left side pocket.");
  await page.getByTestId("zoom").click();
  const dialog = page.getByRole("dialog", { name: "Side cut to the foot spot" });
  await expect(dialog).toBeVisible();
  const box = (await dialog.getByTestId("diagram").boundingBox())!;
  expect(box.height).toBeGreaterThan(box.width);
  // Head rail at the bottom, left rail on the left: ball 1 (4 from the head, 0.5 from the left) sits mid-left, ball 2 (7.25, 3.25) top-right.
  const centre = async (id: string) => {
    const b = (await dialog.locator("text.ball-label", { hasText: new RegExp(`^${id}$`) }).boundingBox())!;
    return { x: (b.x + b.width / 2 - box.x) / box.width, y: (b.y + b.height / 2 - box.y) / box.height };
  };
  const one = await centre("1");
  const two = await centre("2");
  expect(one.x).toBeLessThan(0.3);
  expect(one.y).toBeGreaterThan(0.4);
  expect(one.y).toBeLessThan(0.6);
  expect(two.x).toBeGreaterThan(0.7);
  expect(two.y).toBeLessThan(0.2);
  await page.screenshot({ path: "test-results/journey-6-zoom.png" });
  await page.keyboard.press("Escape");
  await expect(dialog).toBeHidden();
  await expect(page.getByTestId("zoom")).toBeFocused();
  await page.getByTestId("zoom").click();
  await page.getByTestId("zoom-close").click();
  await expect(page.getByTestId("zoom")).toBeFocused();
});

test("the dark scheme follows the device setting", async ({ page }) => {
  await page.emulateMedia({ colorScheme: "dark" });
  await page.goto("/");
  const bg = await page.evaluate(() => getComputedStyle(document.body).backgroundColor);
  expect(bg).toBe("rgb(24, 29, 38)");
  await page.emulateMedia({ colorScheme: "light" });
  expect(await page.evaluate(() => getComputedStyle(document.body).backgroundColor)).toBe("rgb(250, 245, 232)");
});

for (const [width, height] of [[375, 667], [320, 568]] as const) test(`on a points drill the call, every choice and Save fit the first ${width} × ${height} screen`, async ({ page }) => {
  await page.setViewportSize({ width, height });
  await page.goto("/");
  await openDrill(page, "Stop, follow, draw on one line");
  await page.getByTestId("start").click();
  const viewport = page.viewportSize()!.height;
  const dock = (await page.locator(".dock").boundingBox())!;
  for (const name of ["ball 1 +1", "stop +1", "follow +1", "draw +1"]) {
    const b = (await page.getByRole("button", { name }).boundingBox())!;
    expect(b.y + b.height, name).toBeLessThanOrEqual(dock.y);
  }
  const call = (await page.locator(".call").boundingBox())!;
  expect(call.y).toBeGreaterThanOrEqual(0);
  expect(dock.y + dock.height).toBeLessThanOrEqual(viewport + 1);
  await expect(page.getByTestId("save-attempt")).toBeInViewport();
});

test("on a wide screen the drill list stays beside the drill", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/#/drill/six-ball-runout");
  const list = (await page.getByRole("navigation", { name: "Drills" }).boundingBox())!;
  const view = (await page.getByTestId("drill-view").boundingBox())!;
  expect(list.x + list.width).toBeLessThanOrEqual(view.x);
  expect(Math.abs(list.y - view.y)).toBeLessThan(40);
  await expect(page.getByRole("navigation", { name: "Drills" }).getByRole("link", { name: /Six-ball runout/ })).toHaveAttribute("aria-current", "page");
  await page.setViewportSize({ width: 375, height: 667 });
  await expect(page.getByRole("navigation", { name: "Drills" })).toBeHidden();
});

test("on a phone home the Tab order reaches the first drill before the list", async ({ page, browserName }) => {
  test.skip(browserName === "webkit", "Safari moves Tab between links only when the user turns that on");
  await page.setViewportSize({ width: 375, height: 667 });
  await page.goto("/");
  await expect(page.getByTestId("start-here")).toBeVisible();
  await page.keyboard.press("Tab");
  await page.keyboard.press("Tab");
  await page.keyboard.press("Tab");
  await expect(page.getByRole("link", { name: "Open this drill" })).toBeFocused();
});

test("a session opens at its top with focus on its title, even from a scrolled drill page", async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 667 });
  await page.goto("/");
  await openDrill(page, "Stop, follow, draw on one line");
  await page.evaluate(() => scrollTo(0, 400));
  expect(await page.evaluate(() => scrollY)).toBeGreaterThan(0);
  await page.getByTestId("start").click();
  await expect(page.getByRole("heading", { name: "Stop, follow, draw on one line" })).toBeFocused();
  expect(await page.evaluate(() => scrollY)).toBe(0);
  await expect(page.locator(".call")).toBeInViewport();
  await expect(page.getByRole("button", { name: "ball 1 +1" })).toBeInViewport();
  await expect(page).toHaveTitle("Session · strokelab drills");
});

test("a screen reader hears each points attempt with its unit and the total, and an undo to nothing", async ({ page }) => {
  await page.goto("/");
  await openDrill(page, "Stop, follow, draw on one line");
  await page.getByTestId("start").click();
  await page.getByRole("button", { name: "ball 1 +1" }).click();
  await page.getByTestId("save-attempt").click();
  await expect(page.getByTestId("announce")).toHaveText("Attempt 1 saved: 1 point. Total 1 point of 2 possible.");
  await page.getByTestId("undo").click();
  await expect(page.getByTestId("announce")).toHaveText("Last attempt removed. No attempts saved.");
});

test("a ladder attempt says made or missed and the next level", async ({ page }) => {
  await page.goto("/");
  await openDrill(page, "Diagonal stop shot ladder");
  await page.getByTestId("start").click();
  await page.getByTestId("made").click();
  await expect(page.getByTestId("announce")).toHaveText("Attempt 1 saved: made. Next attempt at level 2. Cue ball: 6 diamonds from the head rail, 2 from the left rail.");
  await page.getByTestId("undo").click();
  await expect(page.getByTestId("announce")).toHaveText("Last attempt removed. No attempts saved. Next attempt at level 1. Cue ball: 6.5 diamonds from the head rail, 1.5 from the left rail.");
});

test("a ladder step marks where the setup was and says what moved; a held level, Undo and reload agree", async ({ page }) => {
  await page.goto("/");
  await openDrill(page, "Side pocket draw ladder");
  await page.getByTestId("start").click();
  const was = page.getByTestId("diagram").locator(".was");
  await page.getByTestId("missed").click();
  await expect(page.getByTestId("announce")).toHaveText("Attempt 1 saved: missed. Next attempt at level 1.");
  await expect(page.getByTestId("moved")).toHaveCount(0);
  await expect(was).toHaveCount(0);

  await page.getByTestId("made").click();
  const line = "Back zone: 3.5 to 4.5 diamonds from the head rail, 1.5 to 2 from the left rail.";
  await expect(page.getByTestId("moved")).toHaveText(`Up from level 1. ${line} Dashed outline: where it was.`);
  await expect(page.getByTestId("announce")).toHaveText(`Attempt 2 saved: made. Next attempt at level 2. ${line}`);
  await expect(was).toHaveCount(1);
  expect(await was.evaluate((r) => ["x", "y", "width", "height"].map((a) => Number(r.getAttribute(a))))).toEqual([3.5, 2, 1, 0.5]);

  await page.reload();
  await expect(page.getByTestId("moved")).toHaveText(`Up from level 1. ${line} Dashed outline: where it was.`);
  await expect(was).toHaveCount(1);
  await page.getByTestId("zoom").click();
  await expect(page.getByRole("dialog").getByTestId("diagram").locator(".was")).toHaveCount(1);
  await expect(page.getByRole("dialog")).toContainText("Dashed outline: where it was.");
  await page.getByTestId("zoom-close").click();

  await page.getByTestId("made").click();
  await expect(page.getByTestId("score")).toHaveText("level 3");
  await page.getByTestId("undo").click();
  await expect(page.getByTestId("score")).toHaveText("level 2");
  await expect(page.getByTestId("moved")).toHaveText(`Down from level 3. ${line} Dashed outline: where it was.`);
  await expect(page.getByTestId("announce")).toHaveText(`Last attempt removed. Next attempt at level 2. ${line}`);
  expect(await was.evaluate((r) => ["x", "y", "width", "height"].map((a) => Number(r.getAttribute(a))))).toEqual([3.5, 1, 1, 0.5]);

  await page.getByTestId("undo").click();
  await expect(page.getByTestId("score")).toHaveText("level 1");
  await expect(page.getByTestId("moved")).toHaveText("Down from level 2. Back zone: 3.5 to 4.5 diamonds from the head rail, 2 to 2.5 from the left rail. Dashed outline: where it was.");
  await page.getByTestId("missed").click();
  await expect(page.getByTestId("moved")).toHaveCount(0);
  await expect(was).toHaveCount(0);
});

test("a moved ball settles into place, and stays still when motion is reduced", async ({ page }) => {
  await page.goto("/");
  await openDrill(page, "Corner cut ladder");
  await page.getByTestId("start").click();
  await page.getByTestId("made").click();
  await expect(page.getByTestId("moved")).toHaveText("Up from level 3. Cue ball: 5 diamonds from the head rail, 1.75 from the left rail. Dashed outline: where it was.");
  const now = page.getByTestId("diagram").locator(".now");
  await expect(now).toHaveCount(1);
  expect(await now.evaluate((e) => getComputedStyle(e).animationName)).not.toBe("none");
  await page.emulateMedia({ reducedMotion: "reduce" });
  expect(await now.evaluate((e) => getComputedStyle(e).animationName)).toBe("none");
});

test("at twice the text size the session dock stays on screen", async ({ page }) => {
  await page.goto("/");
  await openDrill(page, "Straight back to the tip");
  await page.getByTestId("start").click();
  await page.evaluate(() => (document.documentElement.style.fontSize = "200%"));
  const width = page.viewportSize()!.width;
  for (const id of ["made", "missed", "undo", "end"]) {
    const b = (await page.getByTestId(id).boundingBox())!;
    expect(b.x + b.width, id).toBeLessThanOrEqual(width + 1);
  }
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(page.viewportSize()!.width);
});

test("at twice the text size the home page and drill pages do not scroll sideways on a phone", async ({ page }) => {
  for (const width of [320, 375]) {
    await page.setViewportSize({ width, height: 700 });
    for (const path of ["/#/", "/#/drill/diagonal-stop-ladder", "/#/drill/straight-back"]) {
      await page.goto(path);
      await expect(page.getByRole("heading", { level: 2 }).first()).toBeVisible();
      await page.evaluate(() => document.fonts.ready);
      await page.evaluate(() => (document.documentElement.style.fontSize = "200%"));
      // A mobile viewport widens innerWidth to fit the content, so compare against the width the test set.
      expect(await page.evaluate(() => document.documentElement.scrollWidth), `${path} at ${width}px`).toBeLessThanOrEqual(width);
    }
  }
  await page.evaluate(() => (document.documentElement.style.fontSize = ""));
  await page.goto("/#/");
  await openDrill(page, "Stop, follow, draw on one line");
  await page.getByTestId("start").click();
  await page.getByTestId("save-attempt").click();
  await endAndOpenHistory(page);
  await page.goto("/#/");
  const card = page.getByTestId("last-time");
  await expect(card).toContainText("points");
  await page.setViewportSize({ width: 320, height: 700 });
  await page.evaluate(() => (document.documentElement.style.fontSize = "200%"));
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(320);
  const outer = (await card.boundingBox())!;
  const score = (await card.locator(".score strong").boundingBox())!;
  expect(score.x + score.width).toBeLessThanOrEqual(outer.x + outer.width);
  await card.getByRole("link", { name: "See this result" }).click();
  await expect(page.getByTestId("result-score")).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth), "result at 320px").toBeLessThanOrEqual(320);
});

test("at normal text size each mode tag sits beside its drill name", async ({ page }) => {
  for (const [width, height] of [[320, 700], [375, 667], [1440, 900]] as const) {
    await page.setViewportSize({ width, height });
    await page.goto("/#/");
    await page.evaluate(() => document.fonts.ready);
    for (const row of await page.getByTestId("drill").all()) {
      const title = (await row.locator(".title").boundingBox())!;
      const mode = (await row.locator(".mode").boundingBox())!;
      expect(mode.y, `${await row.locator(".title").textContent()} at ${width}px`).toBeLessThan(title.y + title.height);
    }
  }
});

test("a screen without a focused title also opens at its top", async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 667 });
  await page.goto("/");
  await openDrill(page, "Six-ball runout");
  await page.evaluate(() => scrollTo(0, document.body.scrollHeight));
  expect(await page.evaluate(() => scrollY)).toBeGreaterThan(0);
  await page.getByRole("link", { name: "All drills" }).click();
  await expect(page.getByTestId("start-here")).toBeVisible();
  expect(await page.evaluate(() => scrollY)).toBe(0);
});

test("the last ladder attempt says the session is complete, not a next attempt", async ({ page }) => {
  await page.goto("/");
  await openDrill(page, "Diagonal stop shot ladder");
  await page.getByTestId("start").click();
  for (let i = 0; i < 15; i++) await page.getByTestId(i % 2 ? "missed" : "made").click();
  await expect(page.getByTestId("announce")).toContainText("Attempt 15 saved: made. All attempts are in. Final level");
  await expect(page.getByTestId("moved")).toHaveCount(0);
  await expect(page.getByTestId("diagram").locator(".was")).toHaveCount(0);
});

test("the last made-or-missed attempt says all attempts are in", async ({ page }) => {
  await page.goto("/");
  await openDrill(page, "Three-ball pattern");
  await page.getByTestId("start").click();
  for (let i = 0; i < 10; i++) await page.getByTestId("made").click();
  await expect(page.getByTestId("announce")).toHaveText("Attempt 10 saved: made. 10 of 10. All attempts are in.");
});

test("a phone on its side keeps the dock in the page flow instead of covering the choices", async ({ page }) => {
  await page.setViewportSize({ width: 667, height: 375 });
  await page.goto("/");
  await openDrill(page, "Stop, follow, draw on one line");
  await page.getByTestId("start").click();
  expect(await page.locator(".dock").evaluate((e) => getComputedStyle(e).position)).toBe("static");
  await page.getByTestId("save-attempt").scrollIntoViewIfNeeded();
  await expect(page.getByTestId("save-attempt")).toBeInViewport();
});

test("the larger table's ball numbers are at least 12 px on a 375 × 667 phone", async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 667 });
  await page.goto("/");
  await openDrill(page, "Six-ball runout");
  await page.getByTestId("zoom").click();
  const px = await page.getByRole("dialog").locator("text.ball-label").first().evaluate((el) => {
    const m = (el as SVGGraphicsElement).getScreenCTM()!;
    return parseFloat(getComputedStyle(el).fontSize) * Math.hypot(m.a, m.b);
  });
  expect(px).toBeGreaterThanOrEqual(12);
  await expect(page.getByTestId("zoom-close")).toBeInViewport({ ratio: 1 });
  expect(await page.getByRole("dialog").evaluate((d) => d.scrollHeight <= d.clientHeight)).toBe(true);
});

test("on a keyboard M records made and X records missed", async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 800 });
  await page.goto("/");
  await openDrill(page, "Straight back to the tip");
  await page.getByTestId("start").click();
  await expect(page.getByRole("heading", { name: "Straight back to the tip" })).toBeFocused();
  await page.keyboard.press("m");
  await expect(page.getByTestId("score")).toHaveText("1 of 1");
  await page.keyboard.press("x");
  await expect(page.getByTestId("score")).toHaveText("1 of 2");
  await page.keyboard.press("Control+m");
  await expect(page.getByTestId("score")).toHaveText("1 of 2");
  expect(((await dump(page)).sessions[0] as { attempts: { made: boolean }[] }).attempts.map((a) => a.made)).toEqual([true, false]);
});

test("M and X do nothing while the larger table is open", async ({ page }) => {
  await page.goto("/");
  await openDrill(page, "Straight back to the tip");
  await page.getByTestId("start").click();
  await page.getByTestId("zoom").click();
  await expect(page.getByRole("dialog")).toBeVisible();
  await page.keyboard.press("x");
  await page.keyboard.press("Escape");
  await expect(page.getByRole("dialog")).toBeHidden();
  // The click waits for any write in flight, so a stray miss would already show as "1 of 2".
  await page.getByTestId("made").click();
  await expect(page.getByTestId("score")).toHaveText("1 of 1");
});

test("after a tap on Made the keys still work", async ({ page }) => {
  await page.goto("/");
  await openDrill(page, "Straight back to the tip");
  await page.getByTestId("start").click();
  await page.getByTestId("made").click();
  await expect(page.getByTestId("score")).toHaveText("1 of 1");
  await page.keyboard.press("x");
  await expect(page.getByTestId("score")).toHaveText("1 of 2");
});

test("holding Enter on Made records one attempt", async ({ page }) => {
  await page.goto("/");
  await openDrill(page, "Straight back to the tip");
  await page.getByTestId("start").click();
  await page.getByTestId("made").focus();
  await page.keyboard.down("Enter");
  await expect(page.getByTestId("score")).toHaveText("1 of 1");
  for (let i = 0; i < 4; i++) await page.keyboard.down("Enter");
  await page.keyboard.up("Enter");
  await page.getByTestId("missed").click();
  await expect(page.getByTestId("score")).toHaveText("1 of 2");
});

test("after the last attempt and after a points save, focus stays in the session", async ({ page }) => {
  await page.goto("/");
  await openDrill(page, "Three-ball pattern");
  await page.getByTestId("start").click();
  for (let i = 0; i < 10; i++) await page.getByTestId("made").click();
  await expect(page.getByTestId("score")).toHaveText("10 of 10");
  await expect(page.getByRole("heading", { name: "Three-ball pattern" })).toBeFocused();
  await page.getByTestId("end").click();
  await expect(page.getByTestId("result-score")).toHaveText("10 of 10");

  await page.goto("/#/");
  await openDrill(page, "Stop, follow, draw on one line");
  await page.getByTestId("start").click();
  await page.getByRole("button", { name: "ball 1 +1" }).click();
  await page.getByTestId("save-attempt").click();
  await expect(page.getByTestId("score")).toHaveText("1 point");
  expect(await page.evaluate(() => document.activeElement !== document.body)).toBe(true);
});

test("ball numbers and zone names on the phone table are 12 px, beside their ball and clear of each other", async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 667 });
  await page.goto("/");
  await openDrill(page, "Stop, follow, draw on one line");
  const table = page.getByTestId("drill-view").locator(".frame").first();
  for (const name of ["1", "stop", "follow", "draw"]) {
    const tag = table.locator(".tag", { hasText: new RegExp(`^${name}$`) });
    await expect(tag).toBeVisible();
    expect(await tag.evaluate((e) => parseFloat(getComputedStyle(e).fontSize))).toBeGreaterThanOrEqual(12);
  }
  const ball = (await table.locator("circle.ball").boundingBox())!;
  const tag = (await table.locator(".tag", { hasText: /^1$/ }).boundingBox())!;
  const gap = Math.max(tag.x - (ball.x + ball.width), ball.x - (tag.x + tag.width), tag.y - (ball.y + ball.height), ball.y - (tag.y + tag.height));
  expect(gap).toBeGreaterThanOrEqual(0);
  expect(gap).toBeLessThan(4);

  for (const width of [320, 375]) {
    await page.setViewportSize({ width, height: 700 });
    for (const { id, title } of drillFiles) {
      await page.goto(`/#/drill/${id}`);
      await expect(page.getByTestId("drill-view").getByTestId("diagram").first()).toHaveAttribute("aria-label", `Layout of ${title}`);
      const boxes = await page.getByTestId("drill-view").locator(".frame").first().locator(".tag").evaluateAll((els) => els.map((e) => ({ ...e.getBoundingClientRect().toJSON(), text: e.textContent! })));
      for (const t of boxes) {
        expect(t.width, `${id}: width of "${t.text}" against the placement estimate`).toBeLessThanOrEqual(labelPx(t.text).w);
        expect(t.height).toBeLessThanOrEqual(labelPx(t.text).h);
      }
      for (const [i, a] of boxes.entries())
        for (const b of boxes.slice(i + 1))
          expect(a.left < b.right && b.left < a.right && a.top < b.bottom && b.top < a.bottom, `${id} at ${width}px`).toBe(false);
    }
  }
});

test("the ladder map counts makes at each level, for all sessions or the newest one on its own", async ({ page }) => {
  await page.goto("/");
  await openDrill(page, "Diagonal stop shot ladder");
  await expect(page.getByTestId("ladder-map")).toHaveCount(0);
  for (const taps of [["made", "made", "missed"], ["missed", "made", "made", "made"]]) {
    await page.getByTestId("start").click();
    for (const t of taps) await page.getByTestId(t).click();
    await endAndOpenHistory(page);
  }
  const map = page.getByTestId("ladder-map");
  const rows = () => map.locator("tbody tr").evaluateAll((trs) => trs.map((tr) => [...tr.children].map((c) => c.textContent!.trim())));
  // Hand-counted: levels 1, 2, 3 then 1, 1, 2, 3.
  expect(await rows()).toEqual([
    ["6: 3.5 diamonds, small zone", "not tried"],
    ["5: 3.5 diamonds", "not tried"],
    ["4: 2.8 diamonds", "not tried"],
    ["3: 2.1 diamonds", "1 of 2"],
    ["2: 1.4 diamonds", "2 of 2"],
    ["1: 0.7 diamond", "2 of 3"],
  ]);
  const pick = map.getByLabel("Made at each level in");
  await expect(pick.locator("option")).toHaveCount(3);
  await expect(pick).toHaveJSProperty("tagName", "SELECT");
  await pick.selectOption({ index: 1 });
  await expect(pick.locator("option:checked")).toContainText("level 4");
  expect((await rows()).slice(3)).toEqual([["3: 2.1 diamonds", "1 of 1"], ["2: 1.4 diamonds", "1 of 1"], ["1: 0.7 diamond", "1 of 2"]]);
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(page.viewportSize()!.width);
});

test("a session chosen in one ladder map does not carry over to another drill's map", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/");
  for (const title of ["Side pocket draw ladder", "Corner cut ladder"]) {
    await openDrill(page, title);
    await page.getByTestId("start").click();
    await page.getByTestId("made").click();
    await endAndOpenHistory(page);
  }
  const pick = page.getByTestId("ladder-map").getByLabel("Made at each level in");
  await pick.selectOption({ index: 1 });
  await page.getByRole("link", { name: /Side pocket draw ladder/ }).click();
  await expect(page.getByTestId("drill-view").getByRole("heading", { name: "Side pocket draw ladder" })).toBeVisible();
  await expect(pick.locator("option:checked")).toHaveText("all 1 session");
});

test("the header link, Resume, the All drills links and the import picker are at least 44 px tall on a phone", async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 667 });
  await page.goto("/");
  await openDrill(page, "Straight back to the tip");
  await page.getByTestId("start").click();
  await page.getByTestId("made").click();
  await page.goto("/#/");
  const targets = { "data-link": page.getByTestId("data-link"), resume: page.getByRole("link", { name: "Resume" }) };
  for (const [name, t] of Object.entries(targets)) expect((await t.boundingBox())!.height, name).toBeGreaterThanOrEqual(44);
  await page.getByTestId("data-link").click();
  const picker = (await page.getByTestId("import").boundingBox())!;
  expect(picker.height, "import").toBeGreaterThanOrEqual(44);
  expect(picker.x + picker.width, "import fits the screen").toBeLessThanOrEqual(375);
  await page.evaluate(() => document.documentElement.style.setProperty("font-size", "200%"));
  const large = (await page.getByTestId("import").boundingBox())!;
  expect(large.x + large.width, "import fits the screen at twice the text size").toBeLessThanOrEqual(375);
  await page.evaluate(() => document.documentElement.style.removeProperty("font-size"));
  expect((await page.getByRole("link", { name: "All drills" }).boundingBox())!.height, "data crumb").toBeGreaterThanOrEqual(44);
  await page.goto("/#/drill/straight-back");
  expect((await page.getByTestId("drill-view").getByRole("link", { name: "All drills" }).boundingBox())!.height, "drill crumb").toBeGreaterThanOrEqual(44);
  await page.goto("/#/session");
  await page.getByTestId("end").click();
  await expect(page.getByTestId("result-score")).toBeVisible();
  await page.goto("/#/");
  for (const name of ["strokelab drills", "See this result"]) {
    expect((await page.getByRole("link", { name }).boundingBox())!.height, name).toBeGreaterThanOrEqual(44);
  }
});

test("a session with no attempts shows its score as plain text below the title, not as a boxed card", async ({ page }) => {
  await page.goto("/");
  await openDrill(page, "Straight back to the tip");
  await page.getByTestId("start").click();
  const score = page.getByTestId("score");
  await expect(score).toHaveText("no attempts");
  const title = (await page.getByTestId("session").getByRole("heading", { level: 2 }).boundingBox())!;
  expect((await score.boundingBox())!.y, "score below the title").toBeGreaterThanOrEqual(title.y + title.height);
  expect(await score.evaluate((e) => getComputedStyle(e).borderTopWidth)).toBe("0px");
});

test("a first-time visitor reads what the app does, how to score and what a result means", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "Practice pool drills and track your progress" })).toBeVisible();
  await expect(page.getByTestId("steps").locator("li")).toHaveText(["Pick a drill.", "Set up the balls as the table shows.", "Shoot, then tap Made or Missed, or tick what you scored."]);
  await expect(page.getByTestId("start-here").getByRole("heading")).toHaveText("Try this first: Straight back to the tip");
  await expect(page.getByTestId("drill").filter({ hasText: "Diagonal stop shot ladder" })).toContainText("climb levels");

  await page.getByRole("link", { name: "Open this drill" }).click();
  await page.getByTestId("start").click();
  const howTo = page.locator("details.rules");
  await expect(howTo.locator("summary")).toHaveText("How to play");
  await expect(howTo.locator("summary")).toHaveAccessibleName("How to play");
  await expect(howTo).toHaveJSProperty("open", true);
  await page.getByTestId("made").click();
  await page.getByTestId("missed").click();
  await expect(page.getByTestId("status")).toContainText("1 of 2 made");
  await page.getByTestId("end").click();
  await expect(page.getByTestId("result")).toContainText("You ended early. The session is still saved.");
  await expect(page.getByTestId("result").getByText("Best")).toHaveCount(0);
  await expect(page.getByTestId("history")).toHaveText("See your progress");

  await page.goto("/#/");
  await expect(page.getByTestId("steps")).toHaveCount(0);
  await page.goto("/#/data");
  await expect(page.getByRole("button", { name: "Save a backup file" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Restore from a backup file" })).toBeVisible();
});

test("a ladder session says how levels move and a points session says what to tick", async ({ page }) => {
  await page.goto("/");
  await openDrill(page, "Side pocket draw ladder");
  await page.getByTestId("start").click();
  await expect(page.getByTestId("session")).toContainText("A make moves you up a level, a miss down a level, between level 1 and level 7.");
  await page.getByTestId("end").click();
  await page.goto("/#/drill/three-speeds-one-line");
  await page.getByTestId("start").click();
  await expect(page.locator(".call")).toHaveText("This shot: stop. Tick ball 1 first.");
});
