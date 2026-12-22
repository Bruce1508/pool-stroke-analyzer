import { describe, expect, it } from "vitest";
import { allDrills } from "./drills";
import { box, NARROW, placeLabels } from "./labels";
import { layout } from "./scoring";

const levels = (d: (typeof allDrills)[number]) => (d.levels ? d.levels.map((_, i) => i + 1) : [undefined]);
const inZone = (b: { x: number; y: number }, z: { x0: number; x1: number; y0: number; y1: number }) =>
  b.x >= Math.min(z.x0, z.x1) && b.x <= Math.max(z.x0, z.x1) && b.y >= Math.min(z.y0, z.y1) && b.y <= Math.max(z.y0, z.y1);
/** The share of a zone's area under a label. */
function shareCovered(b: { x0: number; x1: number; y0: number; y1: number }, z: { x0: number; x1: number; y0: number; y1: number }) {
  const [zx0, zx1, zy0, zy1] = [Math.min(z.x0, z.x1), Math.max(z.x0, z.x1), Math.min(z.y0, z.y1), Math.max(z.y0, z.y1)];
  const w = Math.min(b.x1, zx1) - Math.max(b.x0, zx0);
  const h = Math.min(b.y1, zy1) - Math.max(b.y0, zy0);
  return w > 0 && h > 0 ? (w * h) / ((zx1 - zx0) * (zy1 - zy0)) : 0;
}
const meet = (a: ReturnType<typeof box>, b: ReturnType<typeof box>) => a.x0 < b.x1 && b.x0 < a.x1 && a.y0 < b.y1 && b.y0 < a.y1;

describe("table labels", () => {
  it("never overlap each other, a ball or the frame edge on the narrowest phone, for every drill and level", () => {
    for (const drill of allDrills)
      for (const level of levels(drill)) {
        const { balls, zones } = layout(drill, level);
        const placed = placeLabels(balls, zones);
        const boxes = placed.map((l) => box(l, NARROW));
        for (const [i, a] of boxes.entries()) {
          expect(a.x0, `${drill.id} ${level} ${placed[i]!.text}`).toBeGreaterThanOrEqual(-0.35);
          expect(a.x1).toBeLessThanOrEqual(8.35);
          expect(a.y0).toBeGreaterThanOrEqual(-0.35);
          expect(a.y1).toBeLessThanOrEqual(4.35);
          for (const b of boxes.slice(i + 1)) expect(meet(a, b), `${drill.id} level ${level}: ${placed[i]!.text}`).toBe(false);
          for (const ball of balls) expect(meet(a, { x0: ball.x - 0.1, x1: ball.x + 0.1, y0: ball.y - 0.1, y1: ball.y + 0.1 }), `${drill.id}: ${placed[i]!.text} on ball ${ball.id}`).toBe(false);
        }
      }
  });

  it("labels every ball and zone of every drill and level, hiding at most a quarter of another zone and never nearer another ball", () => {
    for (const drill of allDrills)
      for (const level of levels(drill)) {
        const { balls, zones } = layout(drill, level);
        const placed = placeLabels(balls, zones);
        const where = `${drill.id} level ${level}`;
        expect(placed.map((l) => l.text).sort(), where).toEqual([...balls.filter((b) => b.id !== "cue").map((b) => b.id), ...zones.map((z) => z.id)].sort());
        for (const l of placed) {
          const b = box(l, NARROW);
          const own = balls.find((x) => x.id === l.text);
          for (const z of zones.filter((z) => z.id !== l.text && !(own && inZone(own, z))))
            expect(shareCovered(b, z), `${where}: ${l.text} on zone ${z.id}`).toBeLessThanOrEqual(0.25);
          if (!own) continue;
          const [cx, cy] = [(b.x0 + b.x1) / 2, (b.y0 + b.y1) / 2];
          const nearest = [...balls].sort((p, q) => Math.hypot(p.x - cx, p.y - cy) - Math.hypot(q.x - cx, q.y - cy))[0]!;
          expect(nearest.id, `${where}: label ${l.text} reads as ball ${nearest.id}`).toBe(own.id);
        }
      }
  });
});
