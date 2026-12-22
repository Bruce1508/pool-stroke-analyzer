import { expect, test, type Page } from "@playwright/test";
import { dump, endAndOpenHistory, seed, waitLoaded } from "./helpers";

const button = (page: Page, name: string) => page.getByRole("button", { name, exact: true });

test("only the called zone after ball 1 scores, including offline, Resume and Undo", async ({ page, context }) => {
  await page.goto("/#/drill/three-speeds-one-line");
  await page.waitForFunction(() => navigator.serviceWorker.controller !== null);
  await context.setOffline(true);
  await page.getByTestId("start").click();
  const save = page.getByTestId("save-attempt");
  await expect(save).toHaveText("Save attempt: 0 of 2 points");
  const ball = button(page, "ball 1 +1");
  const stop = button(page, "stop +1");
  const follow = button(page, "follow +1");
  await expect(stop).toBeDisabled();
  await ball.click();
  await expect(follow).toBeDisabled();
  await expect(button(page, "draw +1")).toBeDisabled();
  await stop.click();
  await expect(save).toHaveText("Save attempt: 2 of 2 points");
  await page.screenshot({ path: "test-results/points-stop.png", fullPage: true });
  await save.click();
  await expect(page.getByTestId("score")).toHaveText("2 points");
  await page.goto("/#/");
  await page.reload();
  await page.getByRole("link", { name: "Resume" }).click();
  await ball.click();
  await expect(stop).toBeDisabled();
  await follow.click();
  await expect(page.getByTestId("undo")).toBeDisabled();
  await button(page, "Clear choices").click();
  await expect(save).toHaveText("Save attempt: 0 of 2 points");
  await expect(follow).toBeDisabled();
  await ball.click();
  await follow.click();
  await save.click();
  await expect(page.getByTestId("score")).toHaveText("4 points");
  await page.getByTestId("undo").click();
  await expect(page.getByTestId("score")).toHaveText("2 points");
  await ball.click();
  await expect(follow).toBeEnabled();
  await expect(stop).toBeDisabled();
  await save.click();
  await save.click();
  await endAndOpenHistory(page);
  await expect(page.getByTestId("best")).toHaveText("3 points");
  expect((await dump(page)).sessions).toMatchObject([{ drill_version: 2, score: 3, attempts: [{ points: 2 }, { points: 1 }, { points: 0 }] }]);
});

test("Resume keeps v1 points separate and scores only legal new taps", async ({ page }) => {
  await waitLoaded(page);
  const original = { t_ms: 0, made: true, points: 4 };
  await seed(page, "sessions", {
    schema_version: 1, id: "1b9d6bcd-bbfd-4b2d-9b5d-ab8dfbbd4bed", drill_id: "three-speeds-one-line",
    drill_version: 1, started_at: "2026-12-18T19:00:00.000Z", attempts: [original],
  });
  await page.reload();
  await page.goto("/#/session");
  await expect(page.getByTestId("session")).toContainText("Version 1");
  await expect(page.getByTestId("score")).toHaveText("4 points");
  await button(page, "ball 1 +1").click();
  await expect(button(page, "stop +1")).toBeDisabled();
  await button(page, "follow +1").click();
  await page.getByTestId("save-attempt").click();
  await endAndOpenHistory(page);
  await expect(page.getByTestId("progress")).toContainText("Version 1");
  await expect(page.getByTestId("best")).toHaveText("6 points");
  expect((await dump(page)).sessions).toMatchObject([{ drill_version: 1, score: 6, attempts: [original, { points: 2 }] }]);
  await page.getByTestId("start").click();
  await page.getByTestId("save-attempt").click();
  await endAndOpenHistory(page);
  await expect(page.getByTestId("best")).toHaveText(["0 points", "6 points"]);
});

test.describe("desktop", () => {
  test.use({ viewport: { width: 1280, height: 800 }, isMobile: false, hasTouch: false, deviceScaleFactor: 1 });
  test("exclusive zones and ordered balls", async ({ page }) => {
    for (const [name, first, locked, last, points] of [
      ["rail-cut-and-out", "ball 1 +1", "middle +1", "head +2", 3],
      ["lag-to-the-head-rail", "", "near +1", "close +3", 3],
      ["side-cut-to-the-spot", "ball 1 +1", "ball 2 +1", "shape +1", 3],
    ] as const) {
      await page.goto("/#/drill/" + name);
      await page.getByTestId("start").click();
      if (first) {
        await expect(button(page, locked)).toBeDisabled();
        await button(page, first).click();
      }
      await expect(button(page, locked)).toBeEnabled();
      await button(page, last).click();
      if (name === "side-cut-to-the-spot") await button(page, locked).click();
      else await expect(button(page, locked)).toBeDisabled();
      const save = page.getByTestId("save-attempt");
      await expect(save).toHaveText(`Save attempt: ${points} of 3 points`);
      await page.screenshot({ path: `test-results/${name}.png`, fullPage: true });
      await save.click();
      await endAndOpenHistory(page);
      await expect(page.getByTestId("best")).toHaveText(`${points} points`);
    }
  });
});
