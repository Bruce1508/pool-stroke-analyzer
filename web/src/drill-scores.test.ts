import { expect, it } from "vitest";
import { bundledDrills, findDrill } from "./drills";
import { addAttempt, finish, maxPoints, newSession, scoreMax } from "./scoring";
import { buildExport, mergeSessions, parseImport } from "./transfer";

const now = new Date("2026-12-20T12:00:00Z");
const id = "1b9d6bcd-bbfd-4b2d-9b5d-ab8dfbbd4bed";
const drill = (name: string) => bundledDrills.find((d) => d.id === name)!;
const meta = { install_id: id, install_ids: [id], stats_enabled: false };

it.each([
  ["three-speeds-one-line", 2, [3, 4]],
  ["rail-cut-and-out", 3, [4]],
  ["lag-to-the-head-rail", 3, [2, 4]],
  ["side-cut-to-the-spot", 3, [4]],
] as const)("%s rejects impossible totals even in a self-consistent export", async (name, maximum, invalid) => {
  const d = drill(name);
  const session = newSession(d, now, id);
  expect.soft(maxPoints(d)).toBe(maximum);
  for (const points of invalid) {
    expect.soft(() => addAttempt(d, session, { points }, now)).toThrow();
    const saved = { ...session, attempts: [{ t_ms: 0, made: true, points }], ended_at: now.toISOString(), score: points };
    expect.soft((await parseImport(JSON.stringify(buildExport(meta, [saved], now)))).ok).toBe(false);
  }
});

it.each([
  ["corner-cut-ladder", 15, true, 7],
  ["diagonal-stop-ladder", 15, true, 6],
  ["side-draw-ladder", 15, true, 7],
  ["straight-back", 20, true, 20],
  ["three-ball-pattern", 10, true, 10],
  ["six-ball-runout", 12, true, 6],
  ["three-speeds-one-line", 15, 2, 30],
  ["lag-to-the-head-rail", 10, 3, 30],
  ["rail-cut-and-out", 10, 3, 30],
  ["side-cut-to-the-spot", 10, 3, 30],
] as const)("%s can attain its documented maximum", (name, count, best, maximum) => {
  const d = drill(name);
  let s = newSession(d, now, id);
  const shot = typeof best === "boolean" ? { made: best } : { points: best };
  for (let i = 0; i < count; i++) s = addAttempt(d, s, shot, now);
  expect(finish(d, s, now)!.score).toBe(maximum);
  expect(scoreMax(d)).toBe(maximum);
});

it.each([
  ["three-speeds-one-line", { "1": 1, "1+stop": 2 }],
  ["rail-cut-and-out", { "1": 1, "1+middle": 2, "1+head": 3 }],
  ["lag-to-the-head-rail", { close: 3, near: 1 }],
  ["side-cut-to-the-spot", { "1": 1, shape: 1, "1+shape": 2, "1+2": 2, "1+2+shape": 3 }],
] as const)("%s accepts exactly the legal subsets on attempt one", (name, expected) => {
  const d = drill(name);
  const keys = Object.keys(d.scoring.points!).sort();
  const totals = new Map(Object.entries(expected));
  for (let mask = 0; mask < 2 ** keys.length; mask++) {
    const picks = keys.filter((_, i) => mask & (1 << i));
    const points = mask ? totals.get(picks.join("+")) : 0;
    const add = () => addAttempt(d, newSession(d, now, id), { picks }, now);
    if (points !== undefined) expect(add().attempts[0]).toEqual({ t_ms: 0, points, made: points > 0 });
    else expect(add).toThrow();
  }
});

it("rotates the call after every shot including misses and rejects duplicates or unknown keys", () => {
  const d = drill("three-speeds-one-line");
  let s = newSession(d, now, id);
  for (const call of ["stop", "follow", "draw", "stop"]) {
    for (const zone of ["stop", "follow", "draw"]) {
      const add = () => addAttempt(d, s, { picks: [zone, "1"] }, now);
      if (zone === call) expect(add().attempts.at(-1)?.points).toBe(2);
      else expect(add).toThrow();
    }
    for (const picks of [["1", "1"], ["1", "other"], [call]]) expect(() => addAttempt(d, s, { picks }, now)).toThrow();
    s = addAttempt(d, s, { picks: [] }, now);
  }
  expect(finish(d, s, now)?.score).toBe(0);
});

it("keeps the original four-point record on v1 and rejects it on v2", async () => {
  const saved = { ...newSession(drill("three-speeds-one-line"), now, id), drill_version: 1,
    attempts: [{ t_ms: 0, made: true, points: 4 }], ended_at: now.toISOString(), score: 4 };
  const file = buildExport(meta, [saved], now);
  expect(await parseImport(JSON.stringify(file))).toEqual({ ok: true, file });
  saved.drill_version = 2;
  expect((await parseImport(JSON.stringify(file))).ok).toBe(false);
});

it("does not replace a local result with the same id from a different scoring version", () => {
  const d = drill("three-speeds-one-line");
  const open = newSession(d, now, id);
  const local = { ...open, drill_version: 1, attempts: [{ t_ms: 0, made: true, points: 4 }] };
  const incoming = finish(d, addAttempt(d, open, { points: 2 }, now), now)!;
  expect(mergeSessions([local], [incoming])).toMatchObject({ put: [], unchanged: 0, conflicts: 1 });
});

it("uses the called zone's weight for both replay and the attainable session score", () => {
  const d = structuredClone(drill("three-speeds-one-line"));
  d.scoring.points!.follow = 2;
  expect(scoreMax(d)).toBe(35);
  const s = newSession(d, now, id);
  expect(() => addAttempt(d, s, { points: 3 }, now)).toThrow();
  const second = addAttempt(d, s, { points: 0 }, now);
  expect(() => addAttempt(d, second, { points: 2 }, now)).toThrow();
  expect(addAttempt(d, second, { points: 3 }, now).attempts[1]?.points).toBe(3);
});

it("rejects ambiguous shots instead of silently choosing one input", () => {
  for (const name of ["straight-back", "three-speeds-one-line"]) {
    const d = drill(name);
    for (const shot of [{ made: false, points: 2 }, { picks: ["1"], points: 0 }]) {
      expect(() => addAttempt(d, newSession(d, now, id), shot, now)).toThrow();
    }
  }
});

it.each(["three-speeds-one-line", "side-cut-to-the-spot", "rail-cut-and-out", "lag-to-the-head-rail"])(
  "%s preserves all v1 totals and checks new taps with the corrected table", async (name) => {
    const old = findDrill(name, 1)!;
    const current = findDrill(name, 2)!;
    expect(old.schema_version).toBe(1);
    expect(current.schema_version).toBe(2);
    expect(old.scoring.points).toEqual(current.scoring.points);
    expect(old.attempts).toBe(current.attempts);
    const maximum = name === "side-cut-to-the-spot" ? 3 : 4;
    const s = newSession(old, now, id);
    for (let points = 0; points <= maximum; points++) s.attempts.push({ t_ms: points, points, made: points > 0 });
    const file = buildExport(meta, [finish(old, s, now)!], now);
    expect(await parseImport(JSON.stringify(file))).toEqual({ ok: true, file });
    const picks = name === "side-cut-to-the-spot" ? ["2"] : Object.keys(old.scoring.points!);
    expect(() => addAttempt(old, s, { picks }, now)).toThrow("invalid scoring combination");
  },
);
