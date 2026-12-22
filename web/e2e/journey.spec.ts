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
  await page.getByTestId("start-here").getByRole("link", { name: "Set up this drill" }).click();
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
  expect(bg).toBe("rgb(15, 29, 23)");
  await page.emulateMedia({ colorScheme: "light" });
  expect(await page.evaluate(() => getComputedStyle(document.body).backgroundColor)).toBe("rgb(245, 247, 245)");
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
  const call = (await page.getByText(/^Call /).boundingBox())!;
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
  await expect(page.getByRole("link", { name: "Set up this drill" })).toBeFocused();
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
  await expect(page.getByText(/^Call /)).toBeInViewport();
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
  await expect(page.getByTestId("announce")).toHaveText("Attempt 1 saved: made. Next attempt at level 2.");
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
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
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
