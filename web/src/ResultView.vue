<script setup lang="ts">
// The result first, right after a session is saved. Reached by id, so Back, reload and a link all show the same stored record.
import { computed, nextTick, ref, watch } from "vue";
import { allDrills, bundledDrill, findDrill } from "./drills";
import { active, begin, busy, loaded, sessions } from "./sessions";
import { bestOf, countable, MARKS_NAME, summarize } from "./summary";

const props = defineProps<{ id: string }>();
const session = computed(() => sessions.value.find((s) => s.id === props.id));
const drill = computed(() => session.value && findDrill(session.value.drill_id, session.value.drill_version));
const current = computed(() => session.value && bundledDrill(session.value.drill_id));
const shown = computed(() => {
  const s = session.value;
  const d = drill.value;
  if (!s || !d || !countable(s)) return undefined;
  const same = sessions.value.filter((x) => x.drill_id === s.drill_id && x.drill_version === s.drill_version && countable(x));
  const best = bestOf(d, same);
  return { summary: summarize(d, s), best: best && summarize(d, best), isBest: best?.id === s.id, count: same.length };
});

const heading = ref<HTMLElement>();
watch(shown, async (v, old) => {
  if (v && !old) {
    await nextTick();
    heading.value?.focus();
  }
}, { immediate: true });
</script>

<template>
  <p v-if="!loaded">Reading the sessions on this device…</p>
  <p v-else-if="!session">This result is not on this device. <a href="#/">All drills</a></p>
  <p v-else-if="session.ended_at === undefined">This session is still open. <a href="#/session">Resume</a></p>
  <p v-else-if="!shown">This result cannot be shown: its drill version is not in this app, or its score does not match the drill. <a href="#/data">Your data</a></p>
  <section v-else data-testid="result">
    <h2 ref="heading" tabindex="-1" data-testid="result-title" class="display">{{ drill!.title }}</h2>
    <p class="score"><strong data-testid="result-score">{{ shown.summary.headline }}</strong> <span data-testid="result-detail">{{ shown.summary.detail }}</span></p>
    <p class="meta">Saved on this phone.</p>
    <ol class="marks" :aria-label="MARKS_NAME[drill!.scoring.mode]">
      <li v-for="(m, i) in shown.summary.marks" :key="i" :class="m.made ? 'on' : 'off'">{{ m.label }}<span v-if="drill!.scoring.mode === 'progressive'" class="sr-only">{{ m.made ? " made" : " missed" }}</span></li>
    </ol>
    <section class="history">
      <h3>Your progress<span v-if="allDrills.filter((d) => d.id === session!.drill_id).length > 1">, version {{ session.drill_version }}</span></h3>
      <p v-if="shown.summary.short" class="hint">You ended early. The session is still saved.</p>
      <dl>
        <div v-if="shown.count > 1"><dt>Best</dt><dd>{{ shown.best!.headline }} <span class="detail">{{ shown.isBest ? "(this session)" : shown.best!.detail }}</span></dd></div>
        <div><dt>Finished sessions</dt><dd>{{ shown.count }}</dd></div>
      </dl>
    </section>
    <button v-if="current" type="button" class="primary big" data-testid="repeat" :disabled="busy || active !== undefined" @click="begin(current)">Repeat this drill</button>
    <p v-if="active" class="hint">Another session is open. Finish or discard it first.</p>
    <div class="row">
      <a class="button" :href="`#/drill/${session.drill_id}`" data-testid="history">See your progress</a>
      <a class="button" href="#/">All drills</a>
    </div>
  </section>
</template>

<style scoped>
.detail { color: var(--muted); font-weight: 400; }
dl { margin: 0 0 1rem; }
dl div { display: flex; justify-content: space-between; gap: 1rem; padding: 0.5rem 0; border-bottom: 1px solid var(--line); }
dt { color: var(--muted); }
dd { margin: 0; font-weight: 600; text-align: right; font-variant-numeric: tabular-nums; }
.row { display: flex; flex-wrap: wrap; gap: 0.5rem; margin-top: 0.5rem; }
.row .button { flex: 1 1 8rem; }
</style>
