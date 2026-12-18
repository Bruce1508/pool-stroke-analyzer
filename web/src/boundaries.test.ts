import { readFileSync, readdirSync, statSync } from "node:fs";
import { dirname, join, relative, resolve, sep } from "node:path";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

// D35: web/ never reads api/ or strokelab/ source; the shared contracts are schemas/ and api/openapi.json.
// Every quoted relative path is resolved from its file, whatever the import syntax (import, import(), import.meta.glob, new URL, require).
const REPO = fileURLToPath(new URL("../..", import.meta.url));
const SHARED = new Set([join(REPO, "api", "openapi.json")]);
const RELATIVE = /["'`](\.{1,2}\/[^"'`]*)["'`]/g;

function crossings(text: string, file: string): string[] {
  return [...text.matchAll(RELATIVE)]
    .map((m) => resolve(dirname(file), m[1]!))
    .filter((target) => {
      if (SHARED.has(target)) return false;
      const top = relative(REPO, target).split(sep)[0];
      return top === "api" || top === "strokelab";
    });
}

function sources(dir: string): string[] {
  return readdirSync(dir).flatMap((name) => {
    const path = join(dir, name);
    return statSync(path).isDirectory() ? sources(path) : /\.(ts|tsx|js|mjs|cjs|vue)$/.test(name) ? [path] : [];
  });
}

const FILE = join(REPO, "web", "src", "example.ts");

describe("boundaries", () => {
  it.each([
    'import x from "../../strokelab/config";',
    'import "../../api/app";',
    'const m = await import("../../api/x");',
    'import.meta.glob("../../strokelab/**/*.py");',
    'new URL("../../strokelab/x.py", import.meta.url);',
    "const c = require(`../../strokelab/${name}`);",
    "import y from '../../api';",
  ])("the rule catches %s", (line) => {
    expect(crossings(line, FILE)).not.toEqual([]);
  });

  it.each([
    'import { sortDrills } from "./drills";',
    'import { getStatus } from "./api";',
    'import client from "./api/client";',
    'import.meta.glob("../../drills/*.json");',
    'import spec from "../../api/openapi.json";',
    'import x from "../apiary/y";',
  ])("the rule allows %s", (line) => {
    expect(crossings(line, FILE)).toEqual([]);
  });

  it("no source file reaches into api/ or strokelab/", () => {
    const self = fileURLToPath(import.meta.url); // holds the examples above on purpose
    const offenders = sources(join(REPO, "web", "src"))
      .filter((file) => file !== self)
      .flatMap((file) => crossings(readFileSync(file, "utf8"), file).map((t) => `${file} -> ${t}`));
    expect(offenders).toEqual([]);
  });
});
