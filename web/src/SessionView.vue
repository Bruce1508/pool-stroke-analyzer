<script setup lang="ts">
import { computed, ref } from "vue";
import TableDiagram from "./TableDiagram.vue";
import { findDrill } from "./drills";
import { go } from "./route";
import { addAttempt, currentLevel, currentRun, finish, isComplete, MAX_ATTEMPTS, maxPoints, scoreText, undo, type Shot } from "./scoring";
import { active, busy, discardActive, fresh, put, remove } from "./sessions";

const session = computed(() => active.value!);
const found = computed(() => active.value && findDrill(active.value.drill_id, active.value.drill_version));
const drill = computed(() => found.value!);
const mode = computed(() => drill.value.scoring.mode);
const attempts = computed(() => session.value.attempts);
const level = computed(() => (mode.value === "progressive" ? currentLevel(drill.value, attempts.value) : undefined));
const complete = computed(() => isComplete(drill.value, attempts.value));
const picked = ref<string[]>([]);
const pickedPoints = computed(() => picked.value.reduce((sum, k) => sum + drill.value.scoring.points![k]!, 0));

async function shoot(shot: Shot) {
  if (busy.value) return;
  if (await put(addAttempt(drill.value, session.value, shot, new Date()))) {
    fresh.value = undefined;
    picked.value = [];
  }
}

async function undoLast() {
  if (busy.value || !attempts.value.length) return;
  const next = undo(session.value);
  if (next.attempts.length) return put(next);
  if (await remove(next.id)) fresh.value = next;
}

async function end() {
  if (busy.value) return;
  const s = session.value;
  const done = finish(drill.value, s, new Date());
  if (done && !(await put(done))) return;
  fresh.value = undefined;
  go(`#/drill/${s.drill_id}`);
}

async function discard() {
  if (await discardActive()) go("#/");
}

function toggle(key: string) {
  picked.value = picked.value.includes(key) ? picked.value.filter((k) => k !== key) : [...picked.value, key];
}
</script>

<template>
  <section v-if="found" data-testid="session">
    <h2>{{ drill.title }}</h2>
    <TableDiagram :drill="drill" :level="level" />
    <p class="status" data-testid="status">
      <span v-if="mode === 'run_until_miss'">Run {{ currentRun(drill, attempts).run }}: {{ currentRun(drill, attempts).made }} made.</span>
      <span v-else>Attempt {{ Math.min(attempts.length + 1, drill.attempts!) }} of {{ drill.attempts }}.</span>
      <span v-if="level !== undefined"> Level {{ level }}: {{ drill.levels![level - 1]!.label }}.</span>
      <span> Score: <strong data-testid="score">{{ scoreText(drill, session) }}</strong></span>
    </p>

    <div v-if="complete" class="done">All {{ drill.attempts ?? MAX_ATTEMPTS }} attempts are in. Save the session, or undo the last attempt.</div>
    <div v-else-if="mode === 'points'" class="points">
      <button v-for="(value, key) in drill.scoring.points" :key="key" type="button" class="pick" :aria-pressed="picked.includes(key)" @click="toggle(key)">
        {{ /^\d+$/.test(key) ? `ball ${key}` : key }} +{{ value }}
      </button>
      <button type="button" class="primary" data-testid="save-attempt" :disabled="busy" @click="shoot({ points: pickedPoints })">
        Save attempt: {{ pickedPoints }} of {{ maxPoints(drill) }}
      </button>
    </div>
    <div v-else class="taps">
      <button type="button" class="primary" data-testid="made" :disabled="busy" @click="shoot({ made: true })">Made</button>
      <button type="button" class="miss" data-testid="missed" :disabled="busy" @click="shoot({ made: false })">Missed</button>
    </div>

    <div class="actions">
      <button type="button" data-testid="undo" :disabled="busy || !attempts.length" @click="undoLast">Undo</button>
      <button type="button" data-testid="end" :disabled="busy || picked.length > 0" @click="end">{{ complete ? "Save session" : "End session" }}</button>
    </div>
    <p v-if="picked.length" class="hint">Save or clear the ticked items before ending.</p>
    <p class="hint">Each attempt is saved on this device as you tap. Ending with no attempts keeps nothing.</p>
  </section>
  <p v-else-if="active">
    This session's drill is not in this version of the app.
    <button type="button" data-testid="discard" @click="discard">Discard</button>
  </p>
  <p v-else>No session is open. <a href="#/">Pick a drill.</a></p>
</template>

<style scoped>
.status { margin: 0.75rem 0; }
.taps, .points, .actions { display: flex; flex-wrap: wrap; gap: 0.5rem; margin: 0.75rem 0; }
.taps button { flex: 1; min-height: 4rem; font-size: 1.25rem; }
.miss { background: #7a1f1f; color: #fff; }
.pick[aria-pressed="true"] { background: #ffd54f; }
.points .primary { flex-basis: 100%; min-height: 3rem; }
.done { padding: 0.75rem; background: #f3f6f4; border-radius: 0.5rem; }
</style>
