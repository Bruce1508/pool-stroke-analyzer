import { readFileSync, readdirSync, statSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

// D35: web/ never reads api/ or strokelab/ source. Any quoted relative path into them counts, whatever the import syntax
// (import, side-effect import, import(), import.meta.glob, new URL, require). The shared contracts are schemas/ and, from A2, api/openapi.json.
const FORBIDDEN = /["'`](?:\.{1,2}\/)+(?:[^"'`]*\/)?(?:api|strokelab)(?=[/"'`])/;

function sources(dir: string): string[] {
  return readdirSync(dir).flatMap((name) => {
    const path = join(dir, name);
    return statSync(path).isDirectory() ? sources(path) : /\.(ts|tsx|js|mjs|cjs|vue)$/.test(name) ? [path] : [];
  });
}

describe("boundaries", () => {
  it.each([
    'import x from "../../strokelab/config";',
    'import "../../api/app";',
    'const m = await import("../../api/x");',
    'import.meta.glob("../../strokelab/**/*.py");',
    'new URL("../../strokelab/x.py", import.meta.url);',
    'const c = require("../strokelab");',
    "import y from '../../api';",
  ])("the rule catches %s", (line) => {
    expect(FORBIDDEN.test(line)).toBe(true);
  });

  it.each(['import { sortDrills } from "./drills";', 'import.meta.glob("../../drills/*.json");', 'import x from "../apiary/y";'])(
    "the rule allows %s",
    (line) => {
      expect(FORBIDDEN.test(line)).toBe(false);
    },
  );

  it("no source file reaches into api/ or strokelab/", () => {
    const root = fileURLToPath(new URL(".", import.meta.url));
    const self = fileURLToPath(import.meta.url); // holds the examples above on purpose
    const offenders = sources(root).filter((file) => file !== self && FORBIDDEN.test(readFileSync(file, "utf8")));
    expect(offenders).toEqual([]);
  });
});
