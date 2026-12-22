<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import LadderMap from "./LadderMap.vue";
import PracticeTable from "./PracticeTable.vue";
import { bundledDrill, findDrill } from "./drills";
import { scoreMax, type Session } from "./scoring";
import { active, begin, loaded, sessions, storageError } from "./sessions";
import { bestOf, MODE_NAME, summarize, trendShares, when } from "./summary";
import { invalidStored } from "./transfer";

const props = defineProps<{ id: string }>();
const heading = ref<HTMLElement>();
onMounted(() => heading.value?.focus());

const drill = computed(() => bundledDrill(props.id));
const blocked = computed(() => !loaded.value || (active.value !== undefined && active.value.drill_id !== props.id));

/** Finished sessions of this drill, one group per version, newest version first. Best is the raw score (D38); each row says how long the session ran. */
const progress = computed(() => {
  const finished = sessions.value.filter((s) => s.drill_id === props.id && s.ended_at !== undefined);
  const done = finished.filter((s) => !invalidStored(s));
  const numbers = [...new Set(done.map((s) => s.drill_version))].sort((a, b) => b - a);
  const versions = numbers.map((version) => {
    const d = findDrill(props.id, version);
    const list = done.filter((s) => s.drill_version === version).sort((a, b) => Date.parse(a.started_at) - Date.parse(b.started_at));
    const best = d && bestOf(d, list);
    return { version, drill: d, list, best: d && best && summarize(d, best), recent: list.slice(-5).reverse().map((s) => ({ s, sum: d && summarize(d, s) })) };
  });
  return { versions, excluded: finished.length - done.length };
});

function trend(d: NonNullable<typeof drill.value>, list: Session[]): string {
  const step = list.length > 1 ? 100 / (list.length - 1) : 0;
  return trendShares(d, list).map((v, i) => `${(i * step).toFixed(1)},${(30 - 30 * v).toFixed(1)}`).join(" ");
}
const trendName = (d: NonNullable<typeof drill.value>) =>
  d.scoring.mode === "made_of_attempts" ? "Share made in each finished session, oldest to newest" : d.scoring.mode === "points" ? "Share of possible points in each finished session, oldest to newest" : `Score of each finished session out of ${scoreMax(d)}, oldest to newest`;

</script>

<template>
  <section v-if="drill" class="drill" data-testid="drill-view">
    <p class="crumb"><a href="#/">All drills</a></p>
    <h2 ref="heading" tabindex="-1" class="display">{{ drill.title }}</h2>
    <p class="meta">
      <span class="cap">{{ drill.level }}</span> · {{ MODE_NAME[drill.scoring.mode] }}<span v-if="drill.attempts"> · {{ drill.attempts }} attempts</span>
    </p>
    <PracticeTable :drill="drill" :level="drill.progression?.start" />
    <p class="instructions">{{ drill.instructions }}</p>
    <button type="button" class="primary big" data-testid="start" :disabled="blocked" @click="begin(drill)">
      {{ active?.drill_id === drill.id ? "Resume session" : "Start session" }}
    </button>
    <p v-if="blocked && loaded" class="hint">Another session is open. Finish or discard it first.</p>
    <p v-else-if="!loaded && storageError" class="hint" data-testid="storage-hint">Sessions cannot start until this device's storage opens. Use Retry above.</p>
    <p class="meta credit">By {{ drill.author }}, {{ drill.licence }}</p>

    <h3>Your progress</h3>
    <p v-if="progress.excluded" role="alert">Scores excluded from progress because they do not match the drill: {{ progress.excluded }}. The original records are still on this device.</p>
    <p v-else-if="!progress.versions.length" data-testid="no-progress">No finished sessions yet.</p>
    <div v-for="v in progress.versions" :key="v.version" data-testid="progress">
      <h4 v-if="progress.versions.length > 1 || v.version !== drill.version">Version {{ v.version }}<span v-if="v.version < drill.version"> (previous rules)</span></h4>
      <template v-if="v.drill">
        <p class="best">Best: <strong data-testid="best">{{ v.best!.headline }}</strong> <span class="detail">{{ v.best!.detail }}</span> · {{ v.list.length }} {{ v.list.length === 1 ? "session" : "sessions" }}</p>
        <figure v-if="v.list.length > 1" class="trend-box">
          <svg class="trend" viewBox="-2 -2 104 34" role="img" :aria-label="trendName(v.drill)" data-testid="trend">
            <polyline :points="trend(v.drill, v.list)" />
          </svg>
          <figcaption class="hint">{{ trendName(v.drill) }}.</figcaption>
        </figure>
        <LadderMap v-if="v.drill.levels" :key="`${v.drill.id} ${v.version}`" :drill="v.drill" :list="v.list" />
        <ol class="recent">
          <li v-for="r in v.recent" :key="r.s.id" data-testid="recent">
            <a :href="`#/result/${r.s.id}`">{{ when(r.s.started_at) }}</a>: {{ r.sum!.headline }} <span class="detail">{{ r.sum!.detail }}</span><span v-if="r.sum!.short" class="tag">short</span>
          </li>
        </ol>
      </template>
      <p v-else>{{ v.list.length }} sessions of a version this app does not have.</p>
    </div>
  </section>
  <p v-else>Drill not found. <a href="#/">All drills</a></p>
</template>

<style scoped>
.drill { display: flex; flex-direction: column; gap: 0.5rem; }
.crumb { margin: 0; }
h2 { margin: 0; }
@media (min-width: 64rem) { .crumb { display: none; } }
.cap { text-transform: capitalize; }
.meta { margin: 0; }
.instructions { line-height: 1.5; margin: 0.25rem 0; font-size: 1.0625rem; }
.credit { font-size: 0.8125rem; }
.tag { display: inline-block; margin-left: 0.4rem; padding: 0 0.5rem; border: 1px solid var(--muted); border-radius: 32px; font-size: 0.75rem; color: var(--muted); }
.trend-box { margin: 0; }
.best, .recent { font-variant-numeric: tabular-nums; }
.best { margin: 0.25rem 0; }
.detail { color: var(--muted); }
.trend { width: 100%; height: 4rem; }
.trend polyline { fill: none; stroke: var(--action); stroke-width: 2; vector-effect: non-scaling-stroke; }
.recent { padding-left: 1.25rem; line-height: 1.6; }
</style>
