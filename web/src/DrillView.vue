<script setup lang="ts">
import { computed } from "vue";
import TableDiagram from "./TableDiagram.vue";
import { bundledDrills, findDrill } from "./drills";
import { go } from "./route";
import { newSession, score, scoreMax, scoreText, type Session } from "./scoring";
import { active, fresh, loaded, sessions, storageError } from "./sessions";
import { invalidStoredPoints } from "./transfer";

const props = defineProps<{ id: string }>();

const drill = computed(() => bundledDrills.find((d) => d.id === props.id));
const blocked = computed(() => !loaded.value || (active.value !== undefined && active.value.drill_id !== props.id));

/** Finished sessions of this drill, one group per version, newest version first. */
const progress = computed(() => {
  const finished = sessions.value.filter((s) => s.drill_id === props.id && s.ended_at !== undefined);
  const done = finished.filter((s) => !invalidStoredPoints(s));
  const numbers = [...new Set(done.map((s) => s.drill_version))].sort((a, b) => b - a);
  const versions = numbers.map((version) => {
    const d = findDrill(props.id, version);
    const list = done.filter((s) => s.drill_version === version).sort((a, b) => a.started_at.localeCompare(b.started_at));
    const best = d && list.reduce<Session | undefined>((top, s) => (top && score(d, top.attempts)! >= score(d, s.attempts)! ? top : s), undefined);
    return { version, drill: d, list, best, recent: list.slice(-5).reverse() };
  });
  return { versions, excluded: finished.length - done.length };
});

function trend(d: NonNullable<typeof drill.value>, list: Session[]): string {
  // ponytail: a drill whose best is unbounded or 0 (cue-only run, all-zero table) scales to its best session instead.
  const max = Math.max(scoreMax(d), ...list.map((s) => score(d, s.attempts)!), 1);
  const step = list.length > 1 ? 100 / (list.length - 1) : 0;
  return list.map((s, i) => `${(i * step).toFixed(1)},${(30 - (30 * score(d, s.attempts)!) / max).toFixed(1)}`).join(" ");
}

function start() {
  if (!active.value) fresh.value = newSession(drill.value!, new Date(), crypto.randomUUID());
  go("#/session");
}

const when = (iso: string) => new Date(iso).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" });
</script>

<template>
  <section v-if="drill" data-testid="drill-view">
    <p><a href="#/">All drills</a></p>
    <h2>{{ drill.title }}</h2>
    <TableDiagram :drill="drill" :level="drill.progression?.start" />
    <p class="instructions">{{ drill.instructions }}</p>
    <p class="meta">
      {{ drill.level }} · {{ drill.scoring.mode.replaceAll("_", " ") }}<span v-if="drill.attempts"> · {{ drill.attempts }} attempts</span>
      · by {{ drill.author }}, {{ drill.licence }}
    </p>
    <button type="button" class="primary start" data-testid="start" :disabled="blocked" @click="start">
      {{ active?.drill_id === drill.id ? "Resume session" : "Start session" }}
    </button>
    <p v-if="blocked && loaded" class="hint">Another session is open. Finish or discard it first.</p>
    <p v-else-if="!loaded && storageError" class="hint" data-testid="storage-hint">Sessions cannot start until this device's storage opens. Use Retry above.</p>

    <h3>Progress</h3>
    <p v-if="progress.excluded" role="alert">Scores excluded from progress because they do not match the drill: {{ progress.excluded }}. The original records are still on this device.</p>
    <p v-else-if="!progress.versions.length" data-testid="no-progress">No finished sessions yet.</p>
    <div v-for="v in progress.versions" :key="v.version" data-testid="progress">
      <h4 v-if="progress.versions.length > 1 || v.version !== drill.version">Version {{ v.version }}<span v-if="v.version < drill.version"> (previous rules)</span></h4>
      <template v-if="v.drill">
        <p>Best: <strong data-testid="best">{{ scoreText(v.drill, v.best!) }}</strong> · {{ v.list.length }} {{ v.list.length === 1 ? "session" : "sessions" }}</p>
        <svg v-if="v.list.length > 1" class="trend" viewBox="-2 -2 104 34" role="img" aria-label="Score trend" data-testid="trend">
          <polyline :points="trend(v.drill, v.list)" />
        </svg>
        <ol class="recent">
          <li v-for="s in v.recent" :key="s.id" data-testid="recent">{{ when(s.started_at) }}: {{ scoreText(v.drill, s) }}</li>
        </ol>
      </template>
      <p v-else>{{ v.list.length }} sessions of a version this app does not have.</p>
    </div>
  </section>
  <p v-else>Drill not found. <a href="#/">All drills</a></p>
</template>

<style scoped>
.instructions { line-height: 1.45; }
.meta { color: #555; font-size: 0.9rem; }
.start { min-height: 3rem; width: 100%; font-size: 1.1rem; }
.trend { width: 100%; height: 4rem; }
.trend polyline { fill: none; stroke: var(--green); stroke-width: 1.5; vector-effect: non-scaling-stroke; }
.recent { padding-left: 1.25rem; }
</style>
