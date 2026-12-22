import { describe, expect, it } from "vitest";
import { bundledDrills, findDrill } from "./drills";
import { legend } from "./legend";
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
