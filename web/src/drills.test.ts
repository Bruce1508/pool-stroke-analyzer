import { readdirSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import { bundledDrills, sortDrills, type DrillSummary } from "./drills";

const d = (id: string, level: DrillSummary["level"], title: string): DrillSummary => ({ id, version: 1, title, level });
const drillFiles = readdirSync(fileURLToPath(new URL("../../drills", import.meta.url))).filter((f) => f.endsWith(".json"));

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
});
