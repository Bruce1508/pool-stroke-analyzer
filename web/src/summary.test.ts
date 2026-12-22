import { describe, expect, it } from "vitest";
import { findDrill } from "./drills";
import { addAttempt, finish, newSession, scoreText, type Session, type Shot } from "./scoring";
import { bestOf, levelCounts, MODE_NAME, summarize, trendShares } from "./summary";

const T0 = new Date("2026-12-20T10:00:00Z");

function play(id: string, version: number, shots: Shot[]): Session {
  const drill = findDrill(id, version)!;
  let s = newSession(drill, T0, "00000000-0000-4000-8000-000000000001");
  for (const shot of shots) s = addAttempt(drill, s, shot, T0);
  return finish(drill, s, T0)!;
}

describe("session summary", () => {
  it("states makes, the percentage and that a session is short", () => {
    const s = play("straight-back", 1, [{ made: true }, { made: false }, { made: true }]);
    const out = summarize(findDrill("straight-back", 1)!, s);
    expect(out).toMatchObject({ headline: "2 of 3", detail: "67% made · 3 of 20 attempts", short: true, rate: 2 / 3 });
    expect(out.marks).toEqual([{ made: true, label: "made" }, { made: false, label: "missed" }, { made: true, label: "made" }]);
  });

  it("gives points against what those attempts could earn", () => {
    const s = play("three-speeds-one-line", 2, [{ picks: ["1", "stop"] }, { picks: ["1"] }, { picks: [] }]);
    const out = summarize(findDrill("three-speeds-one-line", 2)!, s);
    expect(out).toMatchObject({ headline: "3 points", detail: "of 6 possible · 3 of 15 attempts", short: true, rate: 0.5 });
    expect(out.marks.map((m) => m.label)).toEqual(["2", "1", "0"]);
  });

  it("keeps a v1 points session on its own maximum", () => {
    const s = play("three-speeds-one-line", 1, [{ points: 4 }]);
    expect(summarize(findDrill("three-speeds-one-line", 1)!, s).detail).toBe("of 4 possible · 1 of 15 attempts");
  });

  it("gives the start and end level of a ladder", () => {
    const s = play("diagonal-stop-ladder", 1, [{ made: true }, { made: true }, { made: false }]);
    const drill = findDrill("diagonal-stop-ladder", 1)!;
    const out = summarize(drill, s);
    expect(out.headline).toBe(scoreText(drill, s));
    expect(out.detail).toBe(`started at level ${drill.progression!.start} · 3 of 15 attempts`);
    expect(out.marks.map((m) => m.label)).toEqual(["L1", "L2", "L3"]);
  });

  it("counts the runs of a best-run drill and is never short", () => {
    const s = play("six-ball-runout", 1, [{ made: true }, { made: true }, { made: false }, { made: true }]);
    expect(summarize(findDrill("six-ball-runout", 1)!, s)).toMatchObject({ headline: "best run 2", detail: "2 runs · 4 attempts · 6 balls a rack", short: false });
  });

  it("is not short once every attempt is in", () => {
    const s = play("three-ball-pattern", 1, Array.from({ length: 10 }, () => ({ made: true })));
    expect(summarize(findDrill("three-ball-pattern", 1)!, s)).toMatchObject({ detail: "100% made · 10 of 10 attempts", short: false });
  });

  it("names every scoring mode in plain words", () => {
    expect(MODE_NAME).toEqual({ made_of_attempts: "made or missed", points: "score points", progressive: "climb levels", run_until_miss: "longest run" });
  });

  it("keeps the headline equal to the stored score text for every drill", () => {
    for (const id of ["straight-back", "three-speeds-one-line", "diagonal-stop-ladder", "six-ball-runout"]) {
      const drill = findDrill(id, id === "three-speeds-one-line" ? 2 : 1)!;
      const shot: Shot = drill.scoring.mode === "points" ? { picks: ["1"] } : { made: true };
      const s = play(id, drill.version, [shot]);
      expect(summarize(drill, s).headline).toBe(scoreText(drill, s));
    }
  });
});

describe("best session", () => {
  it("is the highest score, and the earliest session on a tie whatever the list order", () => {
    const drill = findDrill("straight-back", 1)!;
    const at = (iso: string, made: boolean[], id: string): Session => ({ ...play("straight-back", 1, made.map((m) => ({ made: m }))), id, started_at: iso });
    const early = at("2026-12-01T10:00:00Z", [true, false], "00000000-0000-4000-8000-00000000000a");
    const late = at("2026-12-02T10:00:00Z", [false, true], "00000000-0000-4000-8000-00000000000b");
    const low = at("2026-11-30T10:00:00Z", [false, false], "00000000-0000-4000-8000-00000000000c");
    expect(bestOf(drill, [late, low, early])?.id).toBe(early.id);
    expect(bestOf(drill, [early, late, low])?.id).toBe(early.id);
    expect(bestOf(drill, [])).toBeUndefined();
    const offset = at("2026-12-01T12:00:00+05:00", [true, false], "00000000-0000-4000-8000-00000000000d");
    const utc = at("2026-12-01T10:00:00Z", [false, true], "00000000-0000-4000-8000-00000000000e");
    expect(bestOf(drill, [utc, offset])?.id).toBe(offset.id);
  });
});

describe("scoreText", () => {
  it("says one point, not one points", () => {
    const drill = findDrill("three-speeds-one-line", 2)!;
    expect(scoreText(drill, play("three-speeds-one-line", 2, [{ picks: ["1"] }]))).toBe("1 point");
    expect(scoreText(drill, play("three-speeds-one-line", 2, [{ picks: [] }]))).toBe("0 points");
  });
});

describe("progress line", () => {
  it("falls when accuracy falls, even if the count rises (2 of 3, then 3 of 10)", () => {
    const drill = findDrill("straight-back", 1)!;
    const first = play("straight-back", 1, [true, false, true].map((made) => ({ made })));
    const second = play("straight-back", 1, [true, true, true, ...Array(7).fill(false)].map((made) => ({ made })));
    const [a, b] = trendShares(drill, [first, second]);
    expect(a).toBeCloseTo(2 / 3);
    expect(b).toBeCloseTo(0.3);
    expect(b).toBeLessThan(a!);
  });

  it("puts ladders and best runs against the drill's maximum", () => {
    const ladder = findDrill("diagonal-stop-ladder", 1)!;
    const s = play("diagonal-stop-ladder", 1, [{ made: true }]);
    expect(trendShares(ladder, [s])).toEqual([2 / ladder.levels!.length]);
  });
});

describe("ladder map", () => {
  const drill = findDrill("diagonal-stop-ladder", 1)!;
  // Shot at levels 1, 2, 3 and at 1, 1, 2, 3: counted by hand from the progression (start 1, up 1 on a make, down 1 on a miss, never below 1).
  const a = play("diagonal-stop-ladder", 1, [{ made: true }, { made: true }, { made: false }]);
  const b = play("diagonal-stop-ladder", 1, [{ made: false }, { made: true }, { made: true }, { made: true }]);
  const row = (level: number, made: number, attempts: number) => ({ level, label: drill.levels![level - 1]!.label, made, attempts });

  it("counts makes and attempts at each level, highest level first, with untried levels at zero", () => {
    expect(levelCounts(drill, [a, b])).toEqual([row(6, 0, 0), row(5, 0, 0), row(4, 0, 0), row(3, 1, 2), row(2, 2, 2), row(1, 2, 3)]);
  });

  it("counts one session on its own and adds up to its attempts", () => {
    const one = levelCounts(drill, [b]);
    expect(one.filter((r) => r.attempts)).toEqual([row(3, 1, 1), row(2, 1, 1), row(1, 1, 2)]);
    expect(one.reduce((n, r) => n + r.attempts, 0)).toBe(b.attempts.length);
  });

  it("is empty-handed for no sessions", () => {
    expect(levelCounts(drill, []).every((r) => r.attempts === 0)).toBe(true);
  });
});
