import { readdirSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import { existsSync } from "node:fs";
import { allDrills, bundledDrills, findDrill, sortDrills, type DrillSummary } from "./drills";

const d = (id: string, level: DrillSummary["level"], title: string): DrillSummary => ({ id, version: 1, title, level });
const drillFiles = readdirSync(fileURLToPath(new URL("../../drills", import.meta.url))).filter((f) => f.endsWith(".json"));
const archiveDir = fileURLToPath(new URL("../../drills/archive", import.meta.url));
const archiveFiles = existsSync(archiveDir) ? readdirSync(archiveDir).filter((f) => f.endsWith(".json")) : [];

describe("drills", () => {
  it("sorts by level, then by title", () => {
    const sorted = sortDrills([d("c", "advanced", "A"), d("b", "beginner", "Z"), d("a", "beginner", "B"), d("e", "intermediate", "M")]);
    expect(sorted.map((x) => x.id)).toEqual(["a", "b", "e", "c"]);
  });

  it("does not change the input order", () => {
    const input = [d("c", "advanced", "A"), d("a", "beginner", "B")];
    sortDrills(input);
    expect(input.map((x) => x.id)).toEqual(["c", "a"]);
  });

  it("bundles exactly the drill files in drills/", () => {
    expect(bundledDrills.map((x) => `${x.id}.json`).sort()).toEqual([...drillFiles].sort());
  });

  it("also bundles every archived version, and finds a drill by id and version", () => {
    const archived = allDrills.filter((x) => !bundledDrills.includes(x));
    expect(archived.map((x) => `${x.id}@v${x.version}.json`).sort()).toEqual([...archiveFiles].sort());
    for (const x of allDrills) expect(findDrill(x.id, x.version)).toBe(x);
    expect(findDrill("straight-back", 99)).toBeUndefined();
  });
});
