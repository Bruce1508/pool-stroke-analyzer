<script setup lang="ts">
// Makes at each level of a ladder drill version, for all finished sessions or one chosen session (Phase 3, D47).
import { computed, ref } from "vue";
import type { Drill } from "./drills";
import { scoreText, type Session } from "./scoring";
import { levelCounts, when } from "./summary";

const props = defineProps<{ drill: Drill; list: Session[] }>();
const chosen = ref("");
const one = computed(() => props.list.find((s) => s.id === chosen.value));
const rows = computed(() => levelCounts(props.drill, one.value ? [one.value] : props.list));
const newest = computed(() => [...props.list].reverse());
</script>

<template>
  <figure class="ladder-map" data-testid="ladder-map">
    <label>Made at each level in
      <select v-model="chosen">
        <option value="">all {{ list.length }} {{ list.length === 1 ? "session" : "sessions" }}</option>
        <option v-for="s in newest" :key="s.id" :value="s.id">{{ when(s.started_at) }}: {{ scoreText(drill, s) }}</option>
      </select>
    </label>
    <table aria-label="Made at each level">
      <thead><tr><th scope="col">Level</th><th scope="col">Made</th></tr></thead>
      <tbody>
        <tr v-for="r in rows" :key="r.level" :class="{ untried: !r.attempts }">
          <th scope="row">{{ r.level }}: {{ r.label }}</th>
          <td>{{ r.attempts ? `${r.made} of ${r.attempts}` : "not tried" }}</td>
        </tr>
      </tbody>
    </table>
  </figure>
</template>

<style scoped>
.ladder-map { margin: 0.5rem 0; display: grid; gap: 0.5rem; }
label { display: grid; gap: 0.25rem; font-weight: 600; }
select { max-width: 100%; }
table { border-collapse: collapse; width: 100%; }
th, td { text-align: left; padding: 0.4rem 0.5rem 0.4rem 0; border-bottom: 1px solid var(--line); font-weight: 400; }
thead th { font-weight: 700; }
td { white-space: nowrap; font-weight: 700; font-variant-numeric: tabular-nums; }
.untried th, .untried td { color: var(--muted); font-weight: 400; }
</style>
