<script setup lang="ts">
import { computed, watchEffect } from "vue";
import DataView from "./DataView.vue";
import DrillView from "./DrillView.vue";
import ResultView from "./ResultView.vue";
import SessionView from "./SessionView.vue";
import TableDiagram from "./TableDiagram.vue";
import { bundledDrill, bundledDrills, findDrill } from "./drills";
import { route } from "./route";
import { isStandalone, needsHomeScreenHint } from "./device";
import { active, begin, busy, device, discardActive, install, load, loaded, sessions, setDevice, storageError } from "./sessions";
import { countable, MODE_NAME, summarize } from "./summary";

const hint = computed(
  () => install.value !== undefined && device.value.home_hint_dismissed !== true && needsHomeScreenHint(navigator.userAgent, navigator.platform, navigator.maxTouchPoints, isStandalone()),
);
const openTitle = computed(() => active.value && (findDrill(active.value.drill_id, active.value.drill_version)?.title ?? active.value.drill_id));
const groups = (["beginner", "intermediate", "advanced"] as const).map((level) => ({ level, drills: bundledDrills.filter((d) => d.level === level) }));

/** The latest finished session whose drill this app has and whose score replays, for "Last time". */
const last = computed(() => {
  // Newest first, then replay only until one counts: replaying every stored session would grow with the whole history.
  const s = sessions.value.filter((x) => x.ended_at !== undefined).sort((a, b) => Date.parse(b.ended_at!) - Date.parse(a.ended_at!)).find(countable);
  if (!s) return undefined;
  const drill = findDrill(s.drill_id, s.drill_version)!;
  return { session: s, drill, current: bundledDrill(s.drill_id), summary: summarize(drill, s) };
});
const SCREEN: Record<string, string> = { session: "Session", result: "Result", data: "Your data" };
watchEffect(() => {
  const drill = route.value.name === "drill" ? bundledDrill(route.value.id)?.title : undefined;
  const screen = drill ?? SCREEN[route.value.name];
  document.title = screen ? `${screen} · strokelab drills` : "strokelab drills";
});
/** A first visit starts with the simplest made-or-missed drill. */
const first = bundledDrills.find((d) => d.level === "beginner" && d.scoring.mode === "made_of_attempts");
const when = (iso: string) => new Date(iso).toLocaleDateString(undefined, { dateStyle: "medium" });
</script>

<template>
  <main :class="{ wide: route.name === 'list' || route.name === 'drill' }">
    <header>
      <h1><a href="#/">strokelab drills</a></h1>
      <a href="#/data" data-testid="data-link">Your data</a>
    </header>
    <p v-if="storageError && route.name !== 'session'" class="error" role="alert">
      {{ storageError }}
      <button v-if="!loaded" type="button" data-testid="retry" :disabled="busy" @click="load">Retry</button>
    </p>
    <p v-if="active && route.name !== 'session'" class="open" data-testid="open-session">
      Session open: {{ openTitle }}.
      <a href="#/session" class="button">Resume</a>
      <button type="button" data-testid="discard" @click="discardActive">Discard</button>
    </p>

    <SessionView v-if="route.name === 'session'" :key="active?.id" />
    <ResultView v-else-if="route.name === 'result'" :id="route.id" />
    <DataView v-else-if="route.name === 'data'" />
    <div v-else class="columns" :class="{ home: route.name === 'list' }">
    <DrillView v-if="route.name === 'drill'" :id="route.id" class="content" />
    <div v-else class="content">
      <h2 class="pitch">Practice pool drills and track your progress</h2>
      <ol v-if="loaded && !sessions.length" class="steps" data-testid="steps">
        <li>Pick a drill.</li>
        <li>Set up the balls as the table shows.</li>
        <li>Shoot, then tap Made or Missed, or tick what you scored.</li>
      </ol>
      <p class="lead">Scores stay on this phone. No account. Works offline after the first visit.</p>
      <div v-if="hint" class="open" data-testid="home-hint">
        <span>iPhone Safari can clear this app's sessions after a week without a visit. Add it to your Home Screen to keep them: tap Share, then Add to Home Screen.</span>
        <button type="button" data-testid="hint-dismiss" @click="setDevice({ home_hint_dismissed: true })">Got it</button>
      </div>
      <section v-if="loaded && !active && last" class="card" data-testid="last-time">
        <h2>{{ last.drill.title }}</h2>
        <p class="meta">Your last session, {{ when(last.session.ended_at!) }}.</p>
        <p class="score"><strong>{{ last.summary.headline }}</strong> <span>{{ last.summary.detail }}</span></p>
        <button v-if="last.current" type="button" class="primary big" data-testid="repeat" @click="begin(last.current)">Repeat</button>
        <a :href="`#/result/${last.session.id}`">See this result</a>
      </section>
      <section v-else-if="loaded && !active && !sessions.length && first" class="card" data-testid="start-here">
        <h2>Try this first: {{ first.title }}</h2>
        <TableDiagram :drill="first" />
        <p class="meta">A beginner drill of {{ first.attempts }} attempts. Tap Made or Missed after each shot.</p>
        <a class="button primary big" :href="`#/drill/${first.id}`">Open this drill</a>
      </section>
    </div>
    <nav class="drills" aria-label="Drills">
      <h2 v-if="bundledDrills.length">All {{ bundledDrills.length }} drills</h2>
      <p v-else class="empty" data-testid="empty">No drills yet. The first drills are being written.</p>
      <div v-for="g in groups" :key="g.level">
        <h3>{{ g.level }}</h3>
        <ul>
          <li v-for="drill in g.drills" :key="drill.id" data-testid="drill">
            <a :href="`#/drill/${drill.id}`" :aria-current="route.name === 'drill' && route.id === drill.id ? 'page' : undefined">
              <span class="title">{{ drill.title }}</span>
              <span class="mode">{{ MODE_NAME[drill.scoring.mode] }}</span>
            </a>
          </li>
        </ul>
      </div>
    </nav>
    </div>
  </main>
</template>

<style>
/* Tokens: DESIGN.md (D44). Light from Precision Lab, dark from The Modern Pool Hall. */
:root {
  --canvas: #f5f7f5; --surface: #ffffff; --ink: #14251f; --muted: #52635b; --line: #d5ddd8;
  --action: #0f5132; --on-action: #ffffff; --made: #14251f; --on-made: #f2c54b;
  --miss: #852c30; --miss-bg: #f6e9e9; --miss-ink: #5e1d20; --focus: #135eac;
  color-scheme: light dark;
  font-family: system-ui, -apple-system, "Segoe UI", Roboto, sans-serif;
  font-variant-numeric: tabular-nums;
  color: var(--ink);
  background: var(--canvas);
}
@media (prefers-color-scheme: dark) {
  :root {
    --canvas: #0f1d17; --surface: #16362a; --ink: #f1eee4; --muted: #b9c4b9; --line: #2f5a48;
    --action: #8cc3ee; --on-action: #0b1a24; --made: #f2c54b; --on-made: #111111;
    --miss: #f0a29a; --miss-bg: #3b1d1c; --miss-ink: #ffd9d4; --focus: #ffd36b;
  }
}
*, *::before, *::after { box-sizing: border-box; }
body { margin: 0; background: var(--canvas); }
main { max-width: 40rem; margin: 0 auto; padding: 1rem 1rem calc(1rem + env(safe-area-inset-bottom)); }
/* Phone: the content, then the drill list on home only. Wide screens: the list on the left beside the content (DESIGN.md Layout). The DOM keeps the content first, so focus and reading order match the phone. */
.columns { display: flex; flex-direction: column; }
.columns:not(.home) > .drills { display: none; }
@media (min-width: 64rem) {
  main.wide { max-width: 66rem; }
  .columns { display: grid; grid-template-columns: 17rem minmax(0, 46rem); column-gap: 3rem; align-items: start; }
  .columns > .drills, .columns:not(.home) > .drills { display: block; grid-column: 1; grid-row: 1; }
  .columns > .content { grid-column: 2; grid-row: 1; }
}
header { display: flex; justify-content: space-between; align-items: center; gap: 1rem; }
/* DESIGN.md: touch targets at least 44 px; the link keeps its text look. */
header a, .crumb a, .card > a { display: inline-flex; align-items: center; min-height: 2.75rem; }
h1 { font-size: 1.125rem; margin: 0.5rem 0; }
h1 a { color: var(--ink); text-decoration: none; }
h2 { font-size: 1.5rem; line-height: 1.15; margin: 0.25rem 0 0.5rem; font-weight: 750; letter-spacing: -0.01em; }
h3 { font-size: 0.875rem; color: var(--muted); margin: 1rem 0 0.25rem; }
.drills h3 { text-transform: capitalize; }
a { color: var(--action); }
button, .button, select { font: inherit; padding: 0.5rem 0.9rem; min-height: 2.75rem; border: 1px solid var(--muted); border-radius: 6px; background: var(--surface); color: var(--ink); }
button:disabled, button[aria-disabled="true"] { color: var(--muted); border-style: dashed; cursor: not-allowed; }
:focus-visible { outline: 3px solid var(--focus); outline-offset: 2px; }
/* A screen's title takes focus only to place screen readers on the new screen; it is not a control, so it shows no ring. */
h2[tabindex="-1"]:focus { outline: none; }
.button { display: inline-flex; align-items: center; justify-content: center; text-decoration: none; }
.primary { background: var(--action); color: var(--on-action); border-color: var(--action); font-weight: 700; }
.primary:disabled, .primary[aria-disabled="true"] { background: var(--surface); color: var(--muted); border-color: var(--muted); }
.big { min-height: 3.5rem; font-size: 1.125rem; width: 100%; }
.pitch { margin: 0 0 0.5rem; font-size: 1.5rem; line-height: 1.2; }
.steps { margin: 0 0 0.5rem; padding-left: 1.4rem; font-size: 1.0625rem; line-height: 1.6; }
.lead { color: var(--muted); margin-top: 0; }
.meta { color: var(--muted); font-size: 0.9375rem; }
.score { margin: 0.25rem 0 0.5rem; }
.score strong { font-size: 2rem; font-weight: 750; margin-right: 0.4rem; }
.score span { color: var(--muted); }
.card { display: flex; flex-direction: column; gap: 0.5rem; padding: 1rem; margin: 0.75rem 0; border: 1px solid var(--line); border-radius: 6px; background: var(--surface); }
.card h2 { margin: 0; }
.drills ul { list-style: none; padding: 0; margin: 0; }
.drills a { display: flex; justify-content: space-between; gap: 1rem; padding: 0.75rem 0; border-bottom: 1px solid var(--line); color: inherit; text-decoration: none; font-size: 1.0625rem; }
.drills a[aria-current] { font-weight: 700; color: var(--action); }
.mode { color: var(--muted); font-size: 0.875rem; }
.empty, .open, .panel { padding: 0.75rem; background: var(--surface); border: 1px solid var(--line); border-radius: 6px; }
summary { min-height: 2.75rem; display: flex; align-items: center; gap: 0.4rem; cursor: pointer; color: var(--action); }
/* display: flex drops the native disclosure triangle, so draw it: a collapsed section must look openable. */
summary::before { content: "▸"; content: "▸" / ""; }
details[open] > summary::before { content: "▾"; content: "▾" / ""; }
.sr-only { position: absolute; width: 1px; height: 1px; padding: 0; margin: -1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; border: 0; }
.open { display: flex; flex-wrap: wrap; gap: 0.5rem; align-items: center; }
.hint { color: var(--muted); font-size: 0.9375rem; }
.error { margin: 0.5rem 0; padding: 0.75rem 1rem; background: var(--miss-bg); color: var(--miss-ink); border-left: 4px solid var(--miss); border-radius: 6px; font-weight: 600; }
.marks { list-style: none; margin: 0.5rem 0; padding: 0; display: flex; flex-wrap: wrap; gap: 0.25rem; }
.marks li { min-width: 2.25rem; padding: 0 0.4rem; height: 2rem; display: grid; place-items: center; border-radius: 3px; font-size: 0.8125rem; font-weight: 700; }
.marks .on { background: var(--made); color: var(--on-made); }
.marks .off { border: 1.5px solid var(--miss); color: var(--miss); }
</style>
