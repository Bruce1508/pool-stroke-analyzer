<script setup lang="ts">
import { computed, onMounted, ref, shallowRef, toRaw } from "vue";
import PracticeTable from "./PracticeTable.vue";
import { findDrill } from "./drills";
import { moved } from "./legend";
import { go, swap } from "./route";
import { addAttempt, calledZone, currentLevel, currentRun, entryRules, finish, isComplete, MAX_ATTEMPTS, maxPoints, scoreText, selectionPoints, undo, type Session, type Shot } from "./scoring";
import { active, busy, discardActive, fresh, put, remove, storageError } from "./sessions";
import { MARKS_NAME, summarize } from "./summary";
import { invalidStored } from "./transfer";

const session = computed(() => active.value!);
const found = computed(() => active.value && findDrill(active.value.drill_id, active.value.drill_version));
const invalid = computed(() => active.value && active.value !== fresh.value && invalidStored(active.value));
const drill = computed(() => found.value!);
const mode = computed(() => drill.value.scoring.mode);
const attempts = computed(() => session.value.attempts);
const level = computed(() => (mode.value === "progressive" ? currentLevel(drill.value, attempts.value) : undefined));
/** The level an Undo stepped back from, with the session it left; any later session (a save, a reread after another tab's change) no longer matches it. */
const undone = shallowRef<{ level: number; session: Session }>();
/** The level the table showed before the last change, so it can mark where a ladder step moved the setup from: after an Undo, the level shown before it; otherwise the level the last attempt was shot at. A finished session has no next setup to show. */
const from = computed(() => {
  if (mode.value !== "progressive" || complete.value) return undefined;
  const u = undone.value;
  return u && toRaw(session.value) === u.session ? u.level : attempts.value.at(-1)?.level;
});
const movedLines = computed(() => (level.value === undefined ? [] : moved(drill.value, from.value, level.value)));
const complete = computed(() => isComplete(drill.value, attempts.value));
const picked = ref<string[]>([]);
const rules = computed(() => entryRules(drill.value));
const call = computed(() => calledZone(rules.value, attempts.value.length));
const points = (keys: string[]) => selectionPoints(rules.value, attempts.value.length, keys);
const summary = computed(() => summarize(drill.value, session.value));
/** The balls a points drill can pocket, named as its picks are ("ball 1"). */
const ballNames = computed(() => Object.keys(rules.value.scoring.points ?? {}).filter((k) => /^\d+$/.test(k)).map((k) => `ball ${k}`).join(" and "));
const steps = (n: number) => (n === 1 ? "a level" : `${n} levels`);
/** How the ladder moves, from the drill's own progression. */
const ladderRule = computed(() => {
  const p = drill.value.progression;
  return p ? `A make moves you up ${steps(p.up_on_make)}, a miss down ${steps(p.down_on_miss)}, between level 1 and level ${drill.value.levels!.length}.` : "";
});
/** Points the saved attempts could have earned, so the running score has its denominator. */
const possible = computed(() => attempts.value.reduce((sum, _, i) => sum + maxPoints(drill.value, i), 0));
/** Spoken once a change is stored, so a screen reader hears the result of each tap. */
const announced = ref("");
const heading = ref<HTMLElement>();
onMounted(() => heading.value?.focus());

const plural = (n: number, one: string) => `${n} ${one}${n === 1 ? "" : "s"}`;
/** The saved attempt in words, then where the session stands. */
function announce(what: string) {
  const s = summarize(drill.value, session.value).headline;
  const done = complete.value ? " All attempts are in." : "";
  const ladder = complete.value ? `All attempts are in. Final ${s}.` : [`Next attempt at ${s}.`, ...movedLines.value].join(" ");
  announced.value = mode.value === "points" ? `${what} Total ${s} of ${possible.value} possible.${done}` : mode.value === "progressive" ? `${what} ${ladder}` : `${what} ${s}.${done}`;
}

async function shoot(shot: Shot, tap?: Event) {
  if (busy.value) return;
  const tapped = tap?.currentTarget as HTMLElement | null | undefined;
  if (await put(addAttempt(drill.value, session.value, shot, new Date()), "Attempt not saved. Try again.")) {
    fresh.value = undefined;
    picked.value = [];
    // Safari does not focus a clicked button, and a button that the save removes takes focus with it; return focus to the tapped button, or to the title once it is gone.
    if (document.activeElement === document.body) (tapped?.isConnected ? tapped : heading.value)?.focus({ preventScroll: true });
    const last = attempts.value.at(-1)!;
    announce(`Attempt ${attempts.value.length} saved: ${mode.value === "points" ? plural(last.points!, "point") : last.made ? "made" : "missed"}.`);
  }
}

async function undoLast() {
  if (busy.value || !attempts.value.length) return;
  const next = undo(session.value);
  if (level.value !== undefined) undone.value = { level: level.value, session: next };
  if (next.attempts.length) {
    if (await put(next)) announce("Last attempt removed.");
    return;
  }
  // The fresh copy takes over before the stored row goes, so the screen keeps its session (and its live region) throughout.
  fresh.value = next;
  if (await remove(next.id)) {
    const ladder = level.value === undefined ? [] : [`Next attempt at level ${level.value}.`, ...movedLines.value];
    announced.value = ["Last attempt removed. No attempts saved.", ...ladder].join(" ");
  } else fresh.value = undefined;
}

/** A saved session opens its result in place of this screen, so Back leads to the drill, not to a closed session. */
async function end() {
  if (busy.value) return;
  const s = session.value;
  const done = finish(drill.value, s, new Date());
  if (done && !(await put(done))) return;
  fresh.value = undefined;
  if (done) swap(`#/result/${done.id}`);
  else go(`#/drill/${s.drill_id}`);
}

async function discard() {
  if (await discardActive()) go("#/");
}

/** M and X record made and missed from a keyboard, while focus is anywhere in the session. A held key records once: a repeated Enter would click again, so it is cancelled; other repeats (Tab, arrows) keep their default. */
function key(e: KeyboardEvent) {
  if (e.repeat) {
    if (e.key === "Enter") e.preventDefault();
    return;
  }
  if (e.altKey || e.ctrlKey || e.metaKey || mode.value === "points" || complete.value || (e.target as Element).closest("dialog")) return;
  const made = { m: true, x: false }[e.key.toLowerCase()];
  if (made === undefined) return;
  e.preventDefault();
  void shoot({ made });
}

function toggled(key: string) {
  return picked.value.includes(key) ? picked.value.filter((k) => k !== key) : [...picked.value, key];
}
</script>

<template>
  <p v-if="storageError && !(found && !invalid)" class="error" role="alert">{{ storageError }}</p>
  <p v-if="invalid" role="alert">
    This session cannot be resumed because its attempts do not match the drill.
    <a href="#/data">Save a backup file</a> before discarding it.
    <button type="button" data-testid="discard" @click="discard">Discard</button>
  </p>
  <section v-else-if="found" class="session" :class="{ scoring: mode === 'points' && !complete }" data-testid="session" @keydown="key">
    <h2 ref="heading" tabindex="-1">{{ drill.title }}</h2>
    <p v-if="rules !== drill" class="hint">Version {{ drill.version }}. Saved points stay unchanged. New attempts use corrected choices.</p>
    <p class="status" data-testid="status">
      <strong data-testid="score" :class="{ unscored: !attempts.length }">{{ scoreText(drill, session) }}</strong>
      <span v-if="mode === 'points' && attempts.length"> of {{ possible }} possible</span>
      <span v-if="mode === 'made_of_attempts' && attempts.length"> made</span>
      <span v-if="mode === 'run_until_miss'"> · Run {{ currentRun(drill, attempts).run }}: {{ currentRun(drill, attempts).made }} made.</span>
      <span v-else> · Attempt {{ Math.min(attempts.length + 1, drill.attempts!) }} of {{ drill.attempts }}.</span>
      <span v-if="level !== undefined"> Level {{ level }}: {{ drill.levels![level - 1]!.label }}.</span>
    </p>
    <p v-if="from !== undefined && from !== level" class="moved" data-testid="moved">{{ level! > from ? "Up" : "Down" }} from level {{ from }}. {{ movedLines.join(" ") }}<template v-if="movedLines.length"> Dashed outline: where it was.</template></p>
    <p class="sr-only" aria-live="polite" data-testid="announce">{{ announced }}</p>

    <div v-if="complete" class="panel">All {{ drill.attempts ?? MAX_ATTEMPTS }} attempts are in. Save the session, or undo the last attempt.</div>
    <div v-else-if="mode === 'points'" class="points">
      <div v-if="call" role="status" class="call">This shot: <strong>{{ call }}</strong>. Tick {{ ballNames }} first.</div>
      <button v-for="(value, key) in rules.scoring.points" :key="key" type="button" class="pick" :aria-pressed="picked.includes(key)"
        :disabled="busy || points(toggled(key)) === undefined" @click="picked = toggled(key)">
        <span class="tick" aria-hidden="true"></span>
        {{ /^\d+$/.test(key) ? `ball ${key}` : key }} +{{ value }}
      </button>
    </div>

    <ol v-if="summary.marks.length" class="marks" :aria-label="MARKS_NAME[mode]">
      <li v-for="(m, i) in summary.marks.slice(-15)" :key="i" :class="m.made ? 'on' : 'off'">{{ m.label }}<span v-if="mode === 'progressive'" class="sr-only">{{ m.made ? " made" : " missed" }}</span></li>
    </ol>
    <PracticeTable :drill="drill" :level="level" :from="from" />
    <details class="rules" :open="!attempts.length || undefined">
      <summary>How to play</summary>
      <p>{{ drill.instructions }}</p>
    </details>
    <p v-if="mode === 'progressive'" class="hint">{{ ladderRule }}</p>
    <p class="hint">{{ mode === "points" ? "Save with no choices for zero points." : "Each tap is saved on this device." }}<span v-if="mode !== 'points'" class="keys"> On a keyboard, M is made and X is missed.</span> Ending with no attempts keeps nothing.</p>

    <div class="dock">
      <p v-if="storageError" class="error" role="alert">{{ storageError }}</p>
      <button v-if="!complete && mode === 'points'" type="button" class="primary save" data-testid="save-attempt" :disabled="busy || points(picked) === undefined" @click="shoot({ picks: picked })">
        Save attempt: {{ points(picked) }} of {{ maxPoints(rules, attempts.length) }} points
      </button>
      <div v-else-if="!complete" class="taps">
        <!-- aria-disabled, not disabled, while a tap is saved: a disabled button drops focus and the M and X keys with it. shoot() ignores taps while busy. -->
        <button type="button" class="primary" data-testid="made" aria-keyshortcuts="M" :aria-disabled="busy" @click="shoot({ made: true }, $event)">Made</button>
        <button type="button" class="miss" data-testid="missed" aria-keyshortcuts="X" :aria-disabled="busy" @click="shoot({ made: false }, $event)">Missed</button>
      </div>
      <div class="actions">
        <button v-if="picked.length" type="button" :disabled="busy" @click="picked = []">Clear choices</button>
        <button type="button" data-testid="undo" :disabled="busy || !attempts.length || picked.length > 0" :title="picked.length ? 'Save or clear your choices first' : undefined" @click="undoLast">Undo</button>
        <button type="button" data-testid="end" :class="{ primary: complete }" :disabled="busy || picked.length > 0" @click="end">{{ complete ? "Save session" : "End session" }}</button>
      </div>
      <p v-if="picked.length" class="hint">Save or clear your choices to undo or end.</p>
    </div>
  </section>
  <p v-else-if="active">
    This session's drill is not in this version of the app.
    <button type="button" data-testid="discard" @click="discard">Discard</button>
  </p>
  <p v-else>No session is open. <a href="#/">Pick a drill.</a></p>
</template>

<style scoped>
.session { display: flex; flex-direction: column; gap: 0.6rem; }
h2 { margin-bottom: 0; }
.status { margin: 0; color: var(--muted); font-variant-numeric: tabular-nums; }
.status strong { font-size: 2rem; color: var(--display); font-weight: 800; }
.status strong.unscored { font-size: 1rem; font-weight: 400; color: var(--muted); }
.marks { margin: 0; }
.moved { margin: 0; }
.rules p { margin: 0 0 0.5rem; line-height: 1.45; }
.points { display: grid; gap: 0.5rem; }
.call { font-size: 1.125rem; }
.pick { display: flex; align-items: center; gap: 0.6rem; min-height: 3rem; text-align: left; font-size: 1.0625rem; font-weight: 500; border-color: var(--muted); }
.pick .tick { width: 1.4rem; height: 1.4rem; display: grid; place-items: center; border: 1.5px solid var(--muted); border-radius: 6px; }
.pick[aria-pressed="true"] { border: 2px solid var(--action); }
.pick[aria-pressed="true"] .tick { background: var(--action); border-color: var(--action); }
.pick[aria-pressed="true"] .tick::after { content: ""; width: 0.35rem; height: 0.7rem; margin-top: -0.15rem; border: solid var(--on-action); border-width: 0 2px 2px 0; transform: rotate(45deg); }
.hint { margin: 0; }
/* M and X need a keyboard; a touch screen has none to press. */
@media (pointer: coarse) { .keys { display: none; } }
.dock { position: sticky; bottom: 0; display: grid; gap: 0.5rem; margin: 0 -1rem calc(-1rem - env(safe-area-inset-bottom)); padding: 0.6rem 1rem calc(0.6rem + env(safe-area-inset-bottom)); background: var(--surface); }
.dock .error { margin: 0; }
.dock .hint { font-size: 0.8125rem; }
.save { min-height: 3.5rem; font-size: 1.125rem; font-variant-numeric: tabular-nums; }
.taps, .actions { display: flex; flex-wrap: wrap; gap: 0.5rem; }
.taps button { flex: 1 1 8rem; min-height: 4rem; font-size: 1.25rem; }
.miss { background: var(--surface); color: var(--miss); border: 2px solid var(--miss); }
.actions button { flex: 1 1 6rem; }
/* Short phones: the call, every pick and Save still share the first screen; targets stay at 44 px. */
@media (max-height: 640px) {
  .session { gap: 0.4rem; }
  h2 { font-size: 1.25rem; }
  .status strong { font-size: 1.375rem; }
  .points { gap: 0.35rem; }
  .pick { min-height: 2.75rem; }
  .save { min-height: 3rem; }
  .taps button { min-height: 3.25rem; }
  .dock { gap: 0.35rem; padding-top: 0.4rem; padding-bottom: calc(0.4rem + env(safe-area-inset-bottom)); }
}
/* A phone on its side: a pinned dock would cover a third of the screen, so it scrolls with the page. */
@media (max-height: 480px) {
  .dock { position: static; }
}
</style>
