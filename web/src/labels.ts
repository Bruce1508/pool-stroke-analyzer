/**
 * Where the 12 px names of balls and zones sit on the flat table, in table units (diamonds). Each label tries a few corners around its point and
 * takes the first that stays inside the frame, clear of labels already placed, covering at most a quarter of any zone it does not name (a ball's label
 * may cover the zone the ball is in; a strip narrower than a label cannot be labelled without touching its neighbour), and clear of the balls, other balls with a margin so a label never reads as theirs, at the narrowest phone; a label with no room is left
 * out (the layout in words still lists it). Labels have a fixed pixel size, so on a wider table they only get relatively smaller and stay clear.
 */
import type { Ball, Zone } from "./drills";

export interface Label { text: string; x: number; y: number; right: boolean; down: boolean }

/** Pixels per diamond on a 320 px phone: the 288 px frame across 8.7 diamonds (table and rails). */
export const NARROW = 288 / 8.7;
/** The most a 12 px bold label takes on screen, in pixels: a bold digit is about 8 px wide, wider than most letters, plus 3 px padding each side. The e2e table test measures every bundled label against it. */
export const labelPx = (text: string) => ({ w: text.length * 8.5 + 6, h: 14 });
const FRAME = { x0: -0.35, x1: 8.35, y0: -0.35, y1: 4.35 };
const R = 0.1;
/** Extra clearance around a ball that is not the label's own: about 4 px on the narrowest phone. */
const OTHER_BALL = 0.12;

type Box = { x0: number; x1: number; y0: number; y1: number };

/** The space a label takes at `pxPerDiamond`. */
export function box(l: Label, pxPerDiamond: number): Box {
  const px = labelPx(l.text);
  const w = px.w / pxPerDiamond;
  const h = px.h / pxPerDiamond;
  return { x0: l.right ? l.x : l.x - w, x1: l.right ? l.x + w : l.x, y0: l.down ? l.y : l.y - h, y1: l.down ? l.y + h : l.y };
}

const meet = (a: Box, b: Box) => a.x0 < b.x1 && b.x0 < a.x1 && a.y0 < b.y1 && b.y0 < a.y1;
const inside = (a: Box) => a.x0 >= FRAME.x0 && a.x1 <= FRAME.x1 && a.y0 >= FRAME.y0 && a.y1 <= FRAME.y1;

const around = (b: Ball, r: number): Box => ({ x0: b.x - r, x1: b.x + r, y0: b.y - r, y1: b.y + r });
const rect = (z: Zone): Box => ({ x0: Math.min(z.x0, z.x1), x1: Math.max(z.x0, z.x1), y0: Math.min(z.y0, z.y1), y1: Math.max(z.y0, z.y1) });
const holds = (z: Box, b: Ball) => b.x >= z.x0 && b.x <= z.x1 && b.y >= z.y0 && b.y <= z.y1;
/** The share of zone `z` that box `b` covers. */
const covers = (b: Box, z: Box) =>
  (Math.max(0, Math.min(b.x1, z.x1) - Math.max(b.x0, z.x0)) * Math.max(0, Math.min(b.y1, z.y1) - Math.max(b.y0, z.y0))) / ((z.x1 - z.x0) * (z.y1 - z.y0));
const MAX_ZONE_COVER = 0.25;

export function placeLabels(balls: Ball[], zones: Zone[]): Label[] {
  const labels: Box[] = [];
  const out: Label[] = [];
  const place = (text: string, own: Ball | undefined, tries: Omit<Label, "text">[]) => {
    const blocked = [...labels, ...balls.map((b) => around(b, own && b !== own ? R + OTHER_BALL : R))];
    const others = zones.filter((z) => z.id !== text).map(rect).filter((z) => !(own && holds(z, own)));
    for (const t of tries) {
      const l = { text, ...t };
      const b = box(l, NARROW);
      if (inside(b) && !blocked.some((o) => meet(o, b)) && others.every((z) => covers(b, z) <= MAX_ZONE_COVER)) {
        labels.push(b);
        out.push(l);
        return;
      }
    }
  };
  const g = R + 0.02;
  for (const b of balls.filter((x) => x.id !== "cue"))
    place(b.id, b, [
      { x: b.x + g, y: b.y - R, right: true, down: false },
      { x: b.x - g, y: b.y - R, right: false, down: false },
      { x: b.x + g, y: b.y + R, right: true, down: true },
      { x: b.x - g, y: b.y + R, right: false, down: true },
    ]);
  for (const z of zones) {
    const [x0, x1, y0, y1] = [Math.min(z.x0, z.x1), Math.max(z.x0, z.x1), Math.min(z.y0, z.y1), Math.max(z.y0, z.y1)];
    place(z.id, undefined, [
      { x: x0, y: y0 - 0.05, right: true, down: false },
      { x: x0, y: y1 + 0.05, right: true, down: true },
      { x: x1, y: y0 - 0.05, right: false, down: false },
      { x: x1, y: y1 + 0.05, right: false, down: true },
      { x: x0 + 0.05, y: y0 + 0.05, right: true, down: true },
      { x: x0 + 0.05, y: (y0 + y1) / 2, right: true, down: true },
      { x: x0 + 0.05, y: y1 - 0.05, right: true, down: false },
    ]);
  }
  return out;
}
