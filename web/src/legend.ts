/** The table layout in words, for players who cannot read the small diagram and for screen readers. Distances are in diamonds: from the head rail along the table, from the left rail across it, as seen from the head end. */
import type { Ball, Drill } from "./drills";
import { layout } from "./scoring";

const POCKET: Record<string, string> = {
  head_left: "head left corner", head_right: "head right corner", side_left: "left side pocket", side_right: "right side pocket",
  foot_left: "foot left corner", foot_right: "foot right corner", any_pocket: "any pocket",
};
const PLACE: Record<string, string> = { ball_in_hand: "ball in hand", behind_head_string: "behind the head string" };
const d = (v: number) => String(Math.round(v * 4) / 4);
const span = (a: number, b: number) => `${d(Math.min(a, b))} to ${d(Math.max(a, b))}`;

/** A ball frozen to a rail touches it, so only the other distance is given; one frozen to a ball keeps both. */
function at(b: Ball): string {
  const along = `${d(b.x)} diamonds from the head rail`;
  const across = `${d(b.y)} from the left rail`;
  if (b.frozen_to === "left" || b.frozen_to === "right") return `${along}, frozen to the ${b.frozen_to} rail`;
  if (b.frozen_to === "head" || b.frozen_to === "foot") return `frozen to the ${b.frozen_to} rail, ${d(b.y)} diamonds from the left rail`;
  return b.frozen_to ? `${along}, ${across}, frozen to the ${b.frozen_to} ball` : `${along}, ${across}`;
}

/** The place the words give: a ball frozen to a rail is drawn touching it, so only its distance along that rail counts. */
function spot(b: Ball): string {
  if (b.frozen_to === "left" || b.frozen_to === "right") return `${b.x} ${b.frozen_to}`;
  if (b.frozen_to === "head" || b.frozen_to === "foot") return `${b.y} ${b.frozen_to}`;
  return `${b.x} ${b.y} ${b.frozen_to ?? ""}`;
}

/** Each line of the layout in words with the geometry it describes, so a ladder step can tell which places changed. */
function described(drill: Drill, level?: number): { place: string; line: string }[] {
  const { balls, zones } = layout(drill, level);
  const cue = balls.find((b) => b.id === "cue");
  const lines = [{ place: cue ? spot(cue) : "", line: `Cue ball: ${cue ? at(cue) : (PLACE[drill.cue_ball] ?? `in the ${drill.cue_ball} zone`)}.` }];
  for (const b of balls.filter((x) => x.id !== "cue")) {
    const t = drill.targets.find((x) => x.ball === b.id);
    const aim = t?.pocket ? `, into the ${POCKET[t.pocket]}` : t?.zone ? `, to the ${t.zone} zone` : "";
    lines.push({ place: spot(b), line: `${b.id} ball: ${at(b)}${aim}.` });
  }
  for (const z of zones) lines.push({ place: `${z.x0} ${z.x1} ${z.y0} ${z.y1}`, line: `${z.id} zone: ${span(z.x0, z.x1)} diamonds from the head rail, ${span(z.y0, z.y1)} from the left rail.` });
  if (Array.isArray(drill.order)) lines.push({ place: "", line: `Shoot in order: ${drill.order.join(", ")}.` });
  return lines;
}

export function legend(drill: Drill, level?: number): string[] {
  return described(drill, level).map((d) => d.line);
}

/** Where each ball or zone that a ladder step from one level to another moves now is. A move hidden by the quarter-diamond rounding is still named. */
export function moved(drill: Drill, from: number | undefined, to: number): string[] {
  if (from === undefined || from === to) return [];
  const before = described(drill, from);
  // Levels only override base entries, so both lists keep the same order.
  return described(drill, to).flatMap(({ place, line }, i) => {
    const was = before[i]!;
    if (place === was.place) return [];
    const said = line === was.line ? `${line.slice(0, line.indexOf(":"))}: a small move, under a quarter diamond each way.` : line;
    return [said[0]!.toUpperCase() + said.slice(1)];
  });
}
