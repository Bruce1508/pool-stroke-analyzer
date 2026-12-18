import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import Ajv2020 from "ajv/dist/2020.js";
import { describe, expect, it } from "vitest";
import { allDrills, type Drill } from "./drills";
import { addAttempt, currentLevel, currentRun, finish, isComplete, layout, newSession, score, scoreMax, scoreText, undo, type Session } from "./scoring";

const schema = JSON.parse(readFileSync(fileURLToPath(new URL("../../schemas/session.schema.json", import.meta.url)), "utf8"));
const validate = new Ajv2020({ allErrors: true }).compile(schema);
const START = new Date("2026-12-18T19:00:00.000Z");
const ID = "1b9d6bcd-bbfd-4b2d-9b5d-ab8dfbbd4bed";

function drill(mode: Drill["scoring"]["mode"], extra: Partial<Drill> = {}): Drill {
  return {
    schema_version: 1, id: "t", version: 1, title: "T", level: "beginner", tables: [9], zones: [], balls: [{ id: "1", x: 6, y: 2 }],
    cue_ball: "ball_in_hand", targets: [{ ball: "1", pocket: "any_pocket" }], order: "any", reset: "each_attempt", attempts: 5,
    scoring: { mode }, instructions: "x", author: "a", source: "s", licence: "CC-BY-4.0", ...extra,
  };
}

const ladder = (n: number, start = 1, up = 1, down = 1) =>
  drill("progressive", {
    levels: Array.from({ length: n }, (_, i) => ({ label: `L${i + 1}`, balls: [{ id: "1", x: 6 + i * 0.1, y: 2 }] })),
    progression: { start, up_on_make: up, down_on_miss: down },
  });

function play(d: Drill, shots: (boolean | number)[]): Session {
  let s = newSession(d, START, ID);
  shots.forEach((shot, i) => {
    s = addAttempt(d, s, typeof shot === "number" ? { points: shot } : { made: shot }, new Date(START.getTime() + 1000 * i));
  });
  return s;
}

describe("made_of_attempts", () => {
  const d = drill("made_of_attempts");
  it("scores the makes", () => expect(score(d, play(d, [true, false, true]).attempts)).toBe(2));
  it("has no score before the first attempt", () => expect(score(d, [])).toBeUndefined());
  it("is complete at the drill's attempts", () => {
    expect(isComplete(d, play(d, [true, true, true, true]).attempts)).toBe(false);
    expect(isComplete(d, play(d, [true, true, true, true, false]).attempts)).toBe(true);
  });
  it("refuses an attempt after the session is complete", () => {
    expect(() => addAttempt(d, play(d, [true, true, true, true, true]), { made: true }, START)).toThrow();
  });
  it("records t_ms from the session start", () => {
    expect(play(d, [true, false, true]).attempts.map((a) => a.t_ms)).toEqual([0, 1000, 2000]);
  });
});

describe("points", () => {
  const d = drill("points", { zones: [{ id: "A", x0: 0, y0: 0, x1: 1, y1: 1 }], cue_targets: ["A"], scoring: { mode: "points", points: { "1": 1, A: 2 } } });
  it("sums the points and marks an attempt made when it scores", () => {
    const s = play(d, [3, 0, 1]);
    expect(score(d, s.attempts)).toBe(4);
    expect(s.attempts.map((a) => a.made)).toEqual([true, false, true]);
    expect(s.attempts.map((a) => a.points)).toEqual([3, 0, 1]);
  });
  it("rejects more points than the table allows, or a negative or fractional value", () => {
    for (const bad of [4, -1, 1.5]) expect(() => play(d, [bad])).toThrow();
  });
  it("needs points, not made", () => expect(() => addAttempt(d, newSession(d, START, ID), { made: true }, START)).toThrow());
});

describe("run_until_miss", () => {
  const d = drill("run_until_miss", {
    balls: [{ id: "1", x: 1, y: 1 }, { id: "2", x: 2, y: 2 }, { id: "3", x: 3, y: 3 }],
    targets: ["1", "2", "3"].map((ball) => ({ ball, pocket: "any_pocket" as const })),
    reset: "each_run", attempts: undefined,
  });
  it("numbers the runs: a miss ends a run", () => {
    expect(play(d, [true, true, false, true, false]).attempts.map((a) => a.run)).toEqual([1, 1, 1, 2, 2]);
  });
  it("a cleared layout ends a run", () => {
    expect(play(d, [true, true, true, true]).attempts.map((a) => a.run)).toEqual([1, 1, 1, 2]);
  });
  it("scores the best run", () => expect(score(d, play(d, [true, false, true, true, false, true]).attempts)).toBe(2));
  it("a miss on the first shot is a run of zero", () => {
    const s = play(d, [false]);
    expect(score(d, s.attempts)).toBe(0);
    expect(currentRun(d, s.attempts)).toEqual({ run: 2, made: 0 });
  });
  it("ends only at the schema's limit of 1000 attempts", () => {
    expect(isComplete(d, play(d, Array(999).fill(false)).attempts)).toBe(false);
    const full = play(d, Array(1000).fill(false));
    expect(isComplete(d, full.attempts)).toBe(true);
    expect(validate(finish(d, full, START)), JSON.stringify(validate.errors)).toBe(true);
  });
});

describe("progressive", () => {
  it("starts at start and moves up on a make, down on a miss", () => {
    const d = ladder(5, 2);
    const s = play(d, [true, true, false, true]);
    expect(s.attempts.map((a) => a.level)).toEqual([2, 3, 4, 3]);
    expect(currentLevel(d, s.attempts)).toBe(4);
    expect(score(d, s.attempts)).toBe(4);
  });
  it("stays between the first and the last level", () => {
    const d = ladder(3, 1, 2, 3);
    expect(play(d, [false, true, true, true]).attempts.map((a) => a.level)).toEqual([1, 1, 3, 3]);
    expect(currentLevel(d, play(d, [true, true, false]).attempts)).toBe(1);
  });
  it("undo returns to the level of the removed attempt", () => {
    const d = ladder(5);
    const s = play(d, [true, true]);
    expect(currentLevel(d, undo(s).attempts)).toBe(2);
  });
  it("plays the layout of the current level over the base", () => {
    const d = ladder(3);
    expect(layout(d, 3).balls).toEqual([{ id: "1", x: 6.2, y: 2 }]);
    expect(layout(drill("points"), undefined).balls).toEqual([{ id: "1", x: 6, y: 2 }]);
  });
});

describe("session lifecycle", () => {
  const d = drill("made_of_attempts");
  it("undo before the first attempt changes nothing", () => {
    const s = newSession(d, START, ID);
    expect(undo(s)).toEqual(s);
  });
  it("finishing with no attempts gives no session to keep", () => expect(finish(d, newSession(d, START, ID), START)).toBeNull());
  it("finishing sets the score and the end time", () => {
    const s = finish(d, play(d, [true, false]), new Date("2026-12-18T19:05:00.000Z"));
    expect(s).toMatchObject({ score: 1, ended_at: "2026-12-18T19:05:00.000Z" });
  });
  it("an end time before the start becomes the start", () => {
    expect(finish(d, play(d, [true]), new Date("2026-12-18T18:00:00.000Z"))?.ended_at).toBe(START.toISOString());
  });
  it("refuses a session of another drill version", () => {
    expect(() => addAttempt({ ...d, version: 2 }, play(d, [true]), { made: true }, START)).toThrow();
  });
});

describe("score text and the trend scale", () => {
  it("names the score in each mode and scales it to the best possible session", () => {
    const made = drill("made_of_attempts");
    const pts = drill("points", { scoring: { mode: "points", points: { "1": 1 } } });
    const run = drill("run_until_miss", { attempts: undefined, reset: "each_run" });
    expect([scoreText(made, play(made, [true, false])), scoreMax(made)]).toEqual(["1 of 2", 5]);
    expect([scoreText(pts, play(pts, [1, 1])), scoreMax(pts)]).toEqual(["2 points", 5]);
    expect([scoreText(run, play(run, [true])), scoreMax(run)]).toEqual(["best run 1", 1]);
    expect([scoreText(ladder(4), play(ladder(4), [true])), scoreMax(ladder(4))]).toEqual(["level 2", 4]);
    expect(scoreText(made, newSession(made, START, ID))).toBe("no attempts");
  });
});

describe("sessions match schemas/session.schema.json", () => {
  for (const d of allDrills) {
    it(`${d.id}@v${d.version}, unfinished and finished`, () => {
      const shots = Array.from({ length: d.attempts ?? 8 }, (_, i) => (d.scoring.mode === "points" ? i % 2 : i % 3 !== 2));
      const s = play(d, shots);
      expect(validate(s), JSON.stringify(validate.errors)).toBe(true);
      const done = finish(d, s, new Date(START.getTime() + 600_000));
      expect(validate(done), JSON.stringify(validate.errors)).toBe(true);
    });
  }
  it("a fresh session id is a UUID version 4", () => {
    expect(validate(newSession(drill("made_of_attempts"), START, crypto.randomUUID()))).toBe(true);
  });
});
