import { describe, expect, it } from "vitest";
import { needsHomeScreenHint } from "./device";

const IPHONE = "Mozilla/5.0 (iPhone; CPU iPhone OS 18_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.5 Mobile/15E148 Safari/604.1";
const ANDROID = "Mozilla/5.0 (Linux; Android 15; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/141.0.0.0 Mobile Safari/537.36";
const MAC = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.5 Safari/605.1.15";

describe("Home Screen hint", () => {
  it("shows on iPhone Safari and on an iPad that reports itself as a Mac", () => {
    expect(needsHomeScreenHint(IPHONE, "iPhone", 5, false)).toBe(true);
    expect(needsHomeScreenHint(MAC, "MacIntel", 5, false)).toBe(true);
  });
  it("hides once the app runs from the Home Screen, and on Android and desktop", () => {
    expect(needsHomeScreenHint(IPHONE, "iPhone", 5, true)).toBe(false);
    expect(needsHomeScreenHint(ANDROID, "Linux armv8l", 5, false)).toBe(false);
    expect(needsHomeScreenHint(MAC, "MacIntel", 0, false)).toBe(false);
  });
});
