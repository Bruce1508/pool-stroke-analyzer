import { describe, expect, it } from "vitest";
import { allDrills, bundledDrills, findDrill, type Drill } from "./drills";
import { legend, moved } from "./legend";
import { layout } from "./scoring";

describe("layout in words", () => {
  it("names the cue ball, each ball with its target, each zone and the order", () => {
    expect(legend(findDrill("side-cut-to-the-spot", 2)!)).toEqual([
      "Cue ball: 3 diamonds from the head rail, 2.25 from the left rail.",
      "1 ball: 4 diamonds from the head rail, 0.5 from the left rail, into the left side pocket.",
      "2 ball: 7.25 diamonds from the head rail, 3.25 from the left rail, into the foot right corner.",
      expect.stringMatching(/^shape zone: .+ diamonds from the head rail, .+ from the left rail\.$/),
      "Shoot in order: 1, 2.",
    ]);
  });

  it("says frozen balls touch their rail and placements without a fixed cue ball", () => {
    expect(legend(findDrill("rail-cut-and-out", 2)!)[1]).toBe("1 ball: 6 diamonds from the head rail, frozen to the right rail, into the foot right corner.");
    expect(legend(findDrill("six-ball-runout", 1)!)[0]).toBe("Cue ball: ball in hand.");
    expect(legend(findDrill("lag-to-the-head-rail", 2)!)[0]).toBe("Cue ball: behind the head string.");
  });

  it("follows a ladder level's layout", () => {
    const drill = findDrill("corner-cut-ladder", 1)!;
    const last = drill.levels!.length;
    const ball = layout(drill, last).balls.find((b) => b.id === "1")!;
    expect(legend(drill, last)[1]).toContain(`${Math.round(ball.x * 4) / 4} diamonds from the head rail`);
  });

  it("covers every ball and zone of every drill", () => {
    for (const drill of bundledDrills) {
      const { balls, zones } = layout(drill, drill.progression?.start);
      expect(legend(drill, drill.progression?.start)).toHaveLength(1 + balls.filter((b) => b.id !== "cue").length + zones.length + (Array.isArray(drill.order) ? 1 : 0));
    }
  });
});

describe("frozen balls in words", () => {
  const base = findDrill("side-cut-to-the-spot", 2)!;
  const withBall = (frozen_to: string) => ({ ...base, balls: base.balls.map((b) => (b.id === "2" ? { ...b, frozen_to } : b)) });
  it("gives the distance from the left rail for a ball on the head or foot rail", () => {
    expect(legend(withBall("foot"))[2]).toBe("2 ball: frozen to the foot rail, 3.25 diamonds from the left rail, into the foot right corner.");
  });
  it("keeps both distances for a ball frozen to another ball", () => {
    expect(legend(withBall("1"))[2]).toBe("2 ball: 7.25 diamonds from the head rail, 3.25 from the left rail, frozen to the 1 ball, into the foot right corner.");
  });
});

describe("what moved between ladder levels", () => {
  it("names the balls and zones whose place changed, in words", () => {
    expect(moved(findDrill("corner-cut-ladder", 1)!, 3, 4)).toEqual(["Cue ball: 5 diamonds from the head rail, 1.75 from the left rail."]);
    expect(moved(findDrill("side-draw-ladder", 1)!, 1, 2)).toEqual(["Back zone: 3.5 to 4.5 diamonds from the head rail, 1.5 to 2 from the left rail."]);
  });

  it("still names a move that the quarter-diamond rounding hides", () => {
    // Level 1 to 2 moves the cue ball 0.13 along and 0.23 across: both places round to 5.25 and 2.25.
    expect(moved(findDrill("corner-cut-ladder", 1)!, 1, 2)).toEqual(["Cue ball: a small move, under a quarter diamond each way."]);
  });

  it("judges a ball frozen to a rail by the distance the words give, as the table draws it", () => {
    const base = findDrill("corner-cut-ladder", 1)!;
    const frozen = (y: number, x = 6) => ({ id: "1", x, y, frozen_to: "right" });
    const drill = { ...base, balls: [base.balls[0]!, frozen(3.9)], levels: [{ label: "a" }, { label: "b", balls: [frozen(3.0)] }, { label: "c", balls: [frozen(3.0, 7)] }] } as Drill;
    expect(moved(drill, 1, 2)).toEqual([]);
    expect(moved(drill, 2, 3)).toEqual(["1 ball: 7 diamonds from the head rail, frozen to the right rail, into the foot left corner."]);
  });

  it("says nothing when the level stays or there is no earlier level", () => {
    const drill = findDrill("side-draw-ladder", 1)!;
    expect(moved(drill, 1, 1)).toEqual([]);
    expect(moved(drill, undefined, 1)).toEqual([]);
  });

  it("never stays silent when a level step moves a ball or zone", () => {
    const where = (drill: Drill, level: number) => JSON.stringify(layout(drill, level));
    for (const drill of allDrills.filter((d) => d.levels)) {
      for (let a = 1; a <= drill.levels!.length; a++) {
        for (const b of [a - 1, a + 1].filter((l) => l >= 1 && l <= drill.levels!.length)) {
          expect(moved(drill, a, b).length > 0, `${drill.id} v${drill.version} ${a} to ${b}`).toBe(where(drill, a) !== where(drill, b));
        }
      }
    }
  });
});
