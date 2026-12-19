import { describe, expect, it } from "vitest";
import { validatorSource } from "./export-validator";

describe("build-time export validator", () => {
  it("is plain JavaScript: no require, eval or Function constructor, so the CSP needs no unsafe-eval", () => {
    const code = validatorSource();
    expect(code).toContain("export const validate");
    expect(code).not.toMatch(/require\(|\beval\(|new Function|Function\(/);
  });
});
