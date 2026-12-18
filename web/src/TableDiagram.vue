<script setup lang="ts">
import { computed } from "vue";
import type { Ball, Drill } from "./drills";
import { layout } from "./scoring";

const props = defineProps<{ drill: Drill; level?: number }>();

const POCKETS: Record<string, [number, number]> = {
  head_left: [0, 0], head_right: [0, 4], side_left: [4, 0], side_right: [4, 4], foot_left: [8, 0], foot_right: [8, 4],
};
const R = 0.1;

const RAIL: Record<string, (b: Ball) => Ball> = {
  head: (b) => ({ ...b, x: R }), foot: (b) => ({ ...b, x: 8 - R }), left: (b) => ({ ...b, y: R }), right: (b) => ({ ...b, y: 4 - R }),
};

/** A ball frozen to a rail is drawn touching it (ARCHITECTURE.md Coordinates); one frozen to a ball keeps its coordinates. */
const shown = computed(() => {
  const l = layout(props.drill, props.level);
  return { zones: l.zones, balls: l.balls.map((b) => (b.frozen_to && RAIL[b.frozen_to] ? RAIL[b.frozen_to]!(b) : b)) };
});
const LONG_RAIL_DIAMONDS = [1, 2, 3, 5, 6, 7];
const aims = computed(() =>
  props.drill.targets.flatMap((t) => {
    const ball = shown.value.balls.find((b) => b.id === t.ball);
    const pocket = t.pocket && POCKETS[t.pocket];
    return ball && pocket ? [{ id: t.ball, x1: ball.x, y1: ball.y, x2: pocket[0], y2: pocket[1] }] : [];
  }),
);
</script>

<template>
  <svg class="table" viewBox="-0.35 -0.35 8.7 4.7" role="img" :aria-label="`Layout of ${drill.title}`" data-testid="diagram">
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
    <g v-for="z in shown.zones" :key="z.id">
      <rect :x="Math.min(z.x0, z.x1)" :y="Math.min(z.y0, z.y1)" :width="Math.abs(z.x1 - z.x0)" :height="Math.abs(z.y1 - z.y0)" class="zone" />
      <text :x="Math.min(z.x0, z.x1) + 0.03" :y="Math.min(z.y0, z.y1) - 0.04" class="zone-label">{{ z.id }}</text>
    </g>
    <line v-for="a in aims" :key="`a${a.id}`" :x1="a.x1" :y1="a.y1" :x2="a.x2" :y2="a.y2" class="aim" />
    <g v-for="b in shown.balls" :key="b.id">
      <circle :cx="b.x" :cy="b.y" :r="R" :class="b.id === 'cue' ? 'cue' : 'ball'" />
      <text v-if="b.id !== 'cue'" :x="b.x" :y="b.y" class="ball-label">{{ b.id }}</text>
    </g>
  </svg>
</template>

<style scoped>
.table { width: 100%; height: auto; display: block; }
.rail { fill: #5b3a1e; }
.cloth { fill: #1d6b45; }
.pocket { fill: #111; }
.diamond { fill: #e8dcc0; }
.string { stroke: #ffffff55; stroke-width: 0.02; stroke-dasharray: 0.08 0.08; }
.zone { fill: #ffd54f44; stroke: #ffd54f; stroke-width: 0.025; }
.zone-label { fill: #fff6d0; font-size: 0.14px; }
.aim { stroke: #ffffffaa; stroke-width: 0.02; stroke-dasharray: 0.06 0.05; }
.cue { fill: #fafafa; stroke: #333; stroke-width: 0.015; }
.ball { fill: #f2b705; stroke: #333; stroke-width: 0.015; }
.ball-label { fill: #111; font-size: 0.12px; font-weight: 700; text-anchor: middle; dominant-baseline: central; }
</style>
