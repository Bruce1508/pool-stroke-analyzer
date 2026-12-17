import { describe, expect, it } from "vitest";
import { isBanned } from "./licence-policy.mjs";

describe("licence policy", () => {
  it.each(["GPL-3.0-only", "GPL-2.0-or-later", "AGPL-3.0", "(MIT OR GPL-2.0)", "agpl-3.0"])("bans %s", (l) => {
    expect(isBanned(l)).toBe(true);
  });
  it.each(["MIT", "Apache-2.0", "ISC", "BSD-3-Clause", "MPL-2.0", "LGPL-3.0", "BlueOak-1.0.0", "(MIT OR CC0-1.0)"])("allows %s", (l) => {
    expect(isBanned(l)).toBe(false);
  });
});
