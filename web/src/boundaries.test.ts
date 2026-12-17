import { readFileSync, readdirSync, statSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

// D35: web/ never imports api/ or strokelab/ source; the contracts are the OpenAPI document and schemas/.
function sources(dir: string): string[] {
  return readdirSync(dir).flatMap((name) => {
    const path = join(dir, name);
    return statSync(path).isDirectory() ? sources(path) : /\.(ts|vue)$/.test(name) ? [path] : [];
  });
}

describe("boundaries", () => {
  it("no source file imports from api/ or strokelab/", () => {
    const offenders = sources(new URL(".", import.meta.url).pathname).filter((file) =>
      /from\s+["'][^"']*\/(api|strokelab)\//.test(readFileSync(file, "utf8")),
    );
    expect(offenders).toEqual([]);
  });
});
