<script setup lang="ts">
import { computed } from "vue";
import type { Ball, Drill, Zone } from "./drills";
import { placeLabels } from "./labels";
import { layout } from "./scoring";

const props = defineProps<{ drill: Drill; level?: number; from?: number; vertical?: boolean }>();
/** Vertical turns the table a quarter turn so it reads as a player at the head end sees it: head rail at the bottom, left rail on the left. Its labels stay upright. */
const turn = (x: number, y: number) => `rotate(90 ${x} ${y})`;
/** In the upright table a zone's label sits just above its top-left corner on screen. */
const zoneLabel = (z: { x0: number; x1: number; y0: number; y1: number }) => ({ x: Math.max(z.x0, z.x1) + 0.05, y: Math.min(z.y0, z.y1) + 0.03 });

const POCKETS: Record<string, [number, number]> = {
  head_left: [0, 0], head_right: [0, 4], side_left: [4, 0], side_right: [4, 4], foot_left: [8, 0], foot_right: [8, 4],
};
const R = 0.1;

const RAIL: Record<string, (b: Ball) => Ball> = {
  head: (b) => ({ ...b, x: R }), foot: (b) => ({ ...b, x: 8 - R }), left: (b) => ({ ...b, y: R }), right: (b) => ({ ...b, y: 4 - R }),
};

/** A ball frozen to a rail is drawn touching it (ARCHITECTURE.md Coordinates); one frozen to a ball keeps its coordinates. */
function place(level: number | undefined) {
  const l = layout(props.drill, level);
  return { zones: l.zones, balls: l.balls.map((b) => (b.frozen_to && RAIL[b.frozen_to] ? RAIL[b.frozen_to]!(b) : b)) };
}
const shown = computed(() => place(props.level));
const ballAt = (b: Ball) => `${b.id} ${b.x} ${b.y}`;
const zoneAt = (z: Zone) => `${z.id} ${z.x0} ${z.x1} ${z.y0} ${z.y1}`;
/** After a ladder step, the balls and zones of the earlier level that are no longer where they were. */
const was = computed(() => {
  if (props.from === undefined || props.from === props.level) return { balls: [], zones: [] };
  const before = place(props.from);
  const balls = new Set(shown.value.balls.map(ballAt));
  const zones = new Set(shown.value.zones.map(zoneAt));
  return { balls: before.balls.filter((b) => !balls.has(ballAt(b))), zones: before.zones.filter((z) => !zones.has(zoneAt(z))) };
});
const movedIds = computed(() => new Set([...was.value.balls, ...was.value.zones].map((x) => x.id)));
const LONG_RAIL_DIAMONDS = [1, 2, 3, 5, 6, 7];
/** Labels of the flat table, drawn in HTML at a table point given as a share of the frame, so they keep 12 px however small the table is drawn. */
const tags = computed(() =>
  placeLabels(shown.value.balls, shown.value.zones).map((l) => ({
    text: l.text,
    style: { left: `${((l.x + 0.35) / 8.7) * 100}%`, top: `${((l.y + 0.35) / 4.7) * 100}%`, transform: `translate(${l.right ? 0 : -100}%, ${l.down ? 0 : -100}%)` },
  })),
);
const aims = computed(() =>
  props.drill.targets.flatMap((t) => {
    const ball = shown.value.balls.find((b) => b.id === t.ball);
    const pocket = t.pocket && POCKETS[t.pocket];
    return ball && pocket ? [{ id: t.ball, x1: ball.x, y1: ball.y, x2: pocket[0], y2: pocket[1] }] : [];
  }),
);
</script>

<template>
  <div class="frame">
  <svg class="table" :viewBox="vertical ? '-0.35 -0.35 4.7 8.7' : '-0.35 -0.35 8.7 4.7'" role="img" :aria-label="`Layout of ${drill.title}`" data-testid="diagram">
   <g :transform="vertical ? 'matrix(0 -1 1 0 0 8)' : undefined">
    <rect x="-0.35" y="-0.35" width="8.7" height="4.7" rx="0.2" class="rail" />
    <rect x="0" y="0" width="8" height="4" class="cloth" />
    <circle v-for="(p, name) in POCKETS" :key="name" :cx="p[0]" :cy="p[1]" r="0.17" class="pocket" />
    <template v-for="i in LONG_RAIL_DIAMONDS" :key="i">
      <circle :cx="i" cy="-0.2" r="0.03" class="diamond" />
      <circle :cx="i" cy="4.2" r="0.03" class="diamond" />
    </template>
    <circle v-for="i in 3" :key="`s${i}`" cx="-0.2" :cy="i" r="0.03" class="diamond" />
    <circle v-for="i in 3" :key="`f${i}`" cx="8.2" :cy="i" r="0.03" class="diamond" />
    <line x1="2" y1="0" x2="2" y2="4" class="string" />
    <rect v-for="z in was.zones" :key="`was ${z.id}`" :x="Math.min(z.x0, z.x1)" :y="Math.min(z.y0, z.y1)" :width="Math.abs(z.x1 - z.x0)" :height="Math.abs(z.y1 - z.y0)" class="was" />
    <g v-for="z in shown.zones" :key="zoneAt(z)">
      <rect :x="Math.min(z.x0, z.x1)" :y="Math.min(z.y0, z.y1)" :width="Math.abs(z.x1 - z.x0)" :height="Math.abs(z.y1 - z.y0)" class="zone" :class="{ now: movedIds.has(z.id) }" />
      <text v-if="vertical" :x="zoneLabel(z).x" :y="zoneLabel(z).y" :transform="turn(zoneLabel(z).x, zoneLabel(z).y)" class="zone-label">{{ z.id }}</text>
    </g>
    <line v-for="a in aims" :key="`a${a.id}`" :x1="a.x1" :y1="a.y1" :x2="a.x2" :y2="a.y2" class="aim" />
    <circle v-for="b in was.balls" :key="`was ${b.id}`" :cx="b.x" :cy="b.y" :r="R" class="was" />
    <g v-for="b in shown.balls" :key="ballAt(b)">
      <circle :cx="b.x" :cy="b.y" :r="R" :class="[b.id === 'cue' ? 'cue' : 'ball', { now: movedIds.has(b.id) }]" />
      <text v-if="vertical && b.id !== 'cue'" :x="b.x" :y="b.y" :transform="turn(b.x, b.y)" class="ball-label">{{ b.id }}</text>
    </g>
   </g>
  </svg>
  <template v-if="!vertical">
    <span v-for="(t, i) in tags" :key="i" class="tag" :style="t.style" aria-hidden="true">{{ t.text }}</span>
  </template>
  </div>
</template>

<style scoped>
.frame { position: relative; }
.table { width: 100%; height: auto; display: block; }
/* Labels over the flat table stay at 12 px, while the table keeps its exact geometry (DESIGN.md Type). */
.tag { position: absolute; font-size: 12px; line-height: 1; font-weight: 700; pointer-events: none; white-space: nowrap; padding: 1px 3px; border-radius: 2px; color: #fff6d0; background: rgb(11 26 18 / 0.72); }
.rail { fill: #6b4426; }
.cloth { fill: #1d6b45; }
.pocket { fill: #111; }
.diamond { fill: #e8dcc0; }
.string { stroke: #ffffff55; stroke-width: 0.02; stroke-dasharray: 0.08 0.08; }
.zone { fill: #ffd54f44; stroke: #ffd54f; stroke-width: 0.025; }
.zone-label { fill: #fff6d0; font-size: 0.2px; }
.aim { stroke: #ffffffaa; stroke-width: 0.02; stroke-dasharray: 0.06 0.05; }
.cue { fill: #fafafa; stroke: #333; stroke-width: 0.015; }
.ball { fill: #f2b705; stroke: #333; stroke-width: 0.015; }
/* Where a ladder step moved a ball or zone from: an outline only, so it never reads as a ball to shoot. */
.was { fill: none; stroke: #fff6d0; stroke-width: 0.025; stroke-dasharray: 0.05 0.04; }
/* The moved ball or zone settles into its new place in 260 ms (DESIGN.md Motion); keyed by position, so each step plays it again. */
.now { transform-box: fill-box; transform-origin: center; animation: settle 260ms cubic-bezier(0.25, 1, 0.5, 1); }
@keyframes settle { from { opacity: 0; transform: scale(1.6); } }
@media (prefers-reduced-motion: reduce) { .now { animation: none; } }
.ball-label { fill: #111; font-size: 0.22px; font-weight: 700; text-anchor: middle; dominant-baseline: central; }
</style>
