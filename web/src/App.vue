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
      <h2 class="pitch display">Practice pool drills and track your progress</h2>
      <ol v-if="loaded && !sessions.length" class="steps" role="list" data-testid="steps">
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
        <a class="button" :href="`#/result/${last.session.id}`">See this result</a>
      </section>
      <section v-else-if="loaded && !active && !sessions.length && first" class="card" data-testid="start-here">
        <h2>Try this first: {{ first.title }}</h2>
        <div class="board"><TableDiagram :drill="first" /></div>
        <p class="meta">A beginner drill of {{ first.attempts }} attempts. Tap Made or Missed after each shot.</p>
        <a class="button primary big" :href="`#/drill/${first.id}`">Open this drill</a>
      </section>
    </div>
    <nav class="drills" aria-label="Drills">
      <h2 v-if="bundledDrills.length">All {{ bundledDrills.length }} drills</h2>
      <p v-else class="empty" data-testid="empty">No drills yet. The first drills are being written.</p>
      <div v-for="g in groups" :key="g.level" class="chapter" :class="g.level">
        <h3>{{ g.level }}</h3>
        <ul>
          <li v-for="drill in g.drills" :key="drill.id" data-testid="drill">
            <a :href="`#/drill/${drill.id}`" :aria-current="route.name === 'drill' && route.id === drill.id ? 'page' : undefined">
              <span class="title">{{ drill.title }}</span>
              <span class="mode" :class="drill.scoring.mode">{{ MODE_NAME[drill.scoring.mode] }}</span>
            </a>
          </li>
        </ul>
      </div>
    </nav>
    </div>
  </main>
</template>

<style>
/* Inter (OFL-1.1, self-hosted, Latin subset with the optical-size axis): the free stand-in for the reference's Haas faces (D49). */
@font-face {
  font-family: "Inter";
  font-style: normal;
  font-display: swap;
  font-weight: 100 900;
  src: url("@fontsource-variable/inter/files/inter-latin-opsz-normal.woff2") format("woff2-variations");
}
/* Tokens: DESIGN.md (D49). Light is the warm workshop; dark is the same palette on onyx for a dim pool room. */
:root {
  --canvas: #faf5e8; --surface: #ffffff; --ink: #181d26; --display: #040e20; --muted: #525965; --line: #e0e2e6;
  --action: #181d26; --on-action: #ffffff; --link: #1b61c9; --made: #fcb42a; --on-made: #181d26;
  --miss: #aa2d00; --miss-bg: #fbe4d8; --miss-ink: #6e2210; --focus: #1b61c9; --frame: #181d26;
  --beginner: #0a2e0e; --intermediate: #254fad; --advanced: #aa2d00;
  color-scheme: light dark;
  font-family: "Inter", system-ui, -apple-system, "Segoe UI", Roboto, sans-serif;
  font-optical-sizing: auto;
  letter-spacing: 0.006em;
  color: var(--ink);
  background: var(--canvas);
}
@media (prefers-color-scheme: dark) {
  :root {
    --canvas: #181d26; --surface: #232a35; --ink: #faf5e8; --display: #faf5e8; --muted: #b8bdc6; --line: #3a4250;
    --action: #faf5e8; --on-action: #181d26; --link: #9cc3f5; --made: #fcb42a; --on-made: #181d26;
    --miss: #fcab79; --miss-bg: #3a2119; --miss-ink: #ffdcc8; --focus: #fcb42a; --frame: #0e1117;
    --beginner: #1a4a22; --intermediate: #1c3a80; --advanced: #7a2100;
  }
}
*, *::before, *::after { box-sizing: border-box; }
body { margin: 0; background: var(--canvas); }
main { max-width: 40rem; margin: 0 auto; padding: 1rem 1rem calc(1rem + env(safe-area-inset-bottom)); }
/* Phone: the content, then the drill list on home only. Wide screens: the list on the left beside the content (DESIGN.md Layout). The DOM keeps the content first, so focus and reading order match the phone. */
.columns { display: flex; flex-direction: column; }
.columns:not(.home) > .drills { display: none; }
@media (min-width: 64rem) {
  main.wide { max-width: 75rem; padding-inline: 1.5rem; }
  .columns { display: grid; grid-template-columns: 21rem minmax(0, 48rem); column-gap: 3rem; align-items: start; }
  .columns > .drills, .columns:not(.home) > .drills { display: block; grid-column: 1; grid-row: 1; }
  .columns > .content { grid-column: 2; grid-row: 1; }
}
header { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 1rem; margin-bottom: 1.5rem; padding: 0.25rem 1rem; background: var(--surface); border-radius: 16px; }
/* DESIGN.md: touch targets at least 44 px; the link keeps its text look. */
header a, .crumb a, .card > a:not(.button) { display: inline-flex; align-items: center; min-height: 2.75rem; }
h1 { font-size: 1.125rem; font-weight: 800; margin: 0; letter-spacing: 0; }
h1 a { color: var(--display); text-decoration: none; }
header > a { color: var(--ink); font-weight: 600; text-decoration: none; }
/* Large text on a narrow phone: long words break, with a hyphen where the browser knows the word. */
h2, h3 { overflow-wrap: break-word; hyphens: auto; }
h2 { font-size: 1.5rem; line-height: 1.2; margin: 0.25rem 0 0.5rem; font-weight: 800; letter-spacing: 0; color: var(--display); }
h3 { font-size: 1.25rem; font-weight: 800; color: var(--display); margin: 2rem 0 0.5rem; }
/* Display headlines: heavy, untracked, at 40 px and up on wide screens. */
.display { font-size: clamp(1.75rem, 1rem + 3.6vw, 3rem); line-height: 1.1; font-weight: 900; letter-spacing: 0; }
a { color: var(--link); }
button, .button, select { font: inherit; font-weight: 600; padding: 0.5rem 1rem; min-height: 2.75rem; border: 1px solid var(--ink); border-radius: 12px; background: var(--surface); color: var(--ink); }
button:disabled, button[aria-disabled="true"] { color: var(--muted); border-color: var(--muted); border-style: dashed; cursor: not-allowed; }
:focus-visible { outline: 3px solid var(--focus); outline-offset: 2px; }
/* A screen's title takes focus only to place screen readers on the new screen; it is not a control, so it shows no ring. */
h2[tabindex="-1"]:focus { outline: none; }
.button { display: inline-flex; align-items: center; justify-content: center; text-align: center; text-decoration: none; }
.primary { background: var(--action); color: var(--on-action); border-color: var(--action); }
.primary:disabled, .primary[aria-disabled="true"] { background: var(--surface); color: var(--muted); border-color: var(--muted); }
.big { min-height: 3.5rem; font-size: 1.125rem; width: 100%; }
.pitch { margin: 0.5rem 0 1rem; color: var(--display); }
/* How it works: a real ordered list, the number in bold ink. */
.steps { list-style: none; counter-reset: step; margin: 0 0 1rem; padding: 0.75rem 1rem; display: grid; gap: 0.5rem; font-size: 1.0625rem; background: var(--surface); border-radius: 16px; }
.steps li { counter-increment: step; display: grid; grid-template-columns: 1.75rem 1fr; align-items: baseline; }
.steps li::before { content: counter(step) "."; content: counter(step) "." / ""; font-weight: 700; }
.lead { color: var(--muted); margin-top: 0; font-size: 1.0625rem; line-height: 1.45; }
.meta { color: var(--muted); font-size: 0.9375rem; }
/* Tabular figures only where numbers line up: Inter's tabular set also widens the hyphen in titles. */
.score, .marks, .steps li::before { font-variant-numeric: tabular-nums; }
.score { margin: 0.25rem 0 0.5rem; }
.score strong { overflow-wrap: break-word; font-size: 2.5rem; font-weight: 900; margin-right: 0.4rem; color: var(--display); }
.score span { display: block; color: var(--muted); }
.card { display: flex; flex-direction: column; gap: 0.75rem; padding: 1.25rem; margin: 1rem 0; border-radius: 16px; background: var(--surface); }
.card h2, .card > p { margin: 0; }
/* The table sits in a dark frame, like a product screenshot. On the drill and session pages the frame bleeds into the gutter, so the table keeps the width its labels were placed for (labels.ts NARROW). */
.board { margin-inline: -0.5rem; padding: 0.5rem; border-radius: 16px; background: var(--frame); }
/* The drill catalogue: one colour per level, a white panel of drills inside each. */
.drills > h2 { margin-top: 1.5rem; }
.chapter { margin: 0 0 1rem; padding: 1rem; border-radius: 24px; background: var(--chapter); }
.chapter.beginner { --chapter: var(--beginner); }
.chapter.intermediate { --chapter: var(--intermediate); }
.chapter.advanced { --chapter: var(--advanced); }
/* Beside a drill the list is navigation, so it drops the colour fields and the drill keeps the colour. */
.columns:not(.home) .chapter { padding: 0; background: none; }
.columns:not(.home) .drills .chapter h3 { margin: 1rem 0 0.5rem; font-size: 1rem; color: var(--muted); }
.drills .chapter h3 { margin: 0.25rem 0.25rem 0.75rem; font-size: 1.25rem; font-weight: 800; color: #ffffff; text-transform: capitalize; }
.drills ul { list-style: none; padding: 0 1rem; margin: 0; background: var(--surface); border-radius: 16px; }
.drills li + li a { border-top: 1px solid var(--line); }
.drills a { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: baseline; align-content: center; gap: 1rem; min-height: 3.25rem; padding: 0.5rem 0; color: var(--ink); text-decoration: none; font-size: 1.0625rem; font-weight: 500; }
/* The small basis keeps the tag beside the name at normal size; at large text the tag wraps under it. */
.drills .title { flex: 1 1 5rem; min-width: 0; overflow-wrap: break-word; hyphens: auto; }
.drills a[aria-current] { font-weight: 700; }
.drills a[aria-current] .title { text-decoration: underline; text-underline-offset: 0.2em; }
/* Mode tags: pale pills with onyx text, one tint per way of scoring. */
.mode { padding: 0.15rem 0.6rem; border-radius: 32px; font-size: 0.8125rem; font-weight: 500; color: #181d26; background: #e0e2e6; }
.mode.made_of_attempts { background: #c7e5f2; }
.mode.points { background: #fcb42a; }
.mode.progressive { background: #fa91e0; }
.mode.run_until_miss { background: #fcab79; }
.empty, .open, .panel { padding: 0.75rem 1rem; background: var(--surface); border-radius: 12px; }
summary { min-height: 2.75rem; display: flex; align-items: center; gap: 0.4rem; cursor: pointer; color: var(--link); font-weight: 500; }
/* display: flex drops the native disclosure triangle, so draw it: a collapsed section must look openable. */
summary::before { content: "▸"; content: "▸" / ""; }
details[open] > summary::before { content: "▾"; content: "▾" / ""; }
.sr-only { position: absolute; width: 1px; height: 1px; padding: 0; margin: -1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; border: 0; }
.open { display: flex; flex-wrap: wrap; gap: 0.5rem; align-items: center; margin-bottom: 1rem; }
.hint { color: var(--muted); font-size: 0.9375rem; }
.error { margin: 0.5rem 0; padding: 0.75rem 1rem; background: var(--miss-bg); color: var(--miss-ink); border-left: 4px solid var(--miss); border-radius: 12px; font-weight: 600; }
.marks { list-style: none; margin: 0.5rem 0; padding: 0; display: flex; flex-wrap: wrap; gap: 0.25rem; }
.marks li { min-width: 2.25rem; padding: 0 0.4rem; height: 2rem; display: grid; place-items: center; border-radius: 8px; font-size: 0.8125rem; font-weight: 700; }
.marks .on { background: var(--made); color: var(--on-made); border: 1.5px solid var(--on-made); }
.marks .off { border: 1.5px solid var(--miss); color: var(--miss); }
</style>
