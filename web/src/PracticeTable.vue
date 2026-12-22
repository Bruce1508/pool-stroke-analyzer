<script setup lang="ts">
// The drill's table with two ways past the small phone diagram: a larger upright view and the layout in words.
import { computed, nextTick, ref } from "vue";
import TableDiagram from "./TableDiagram.vue";
import type { Drill } from "./drills";
import { legend, moved } from "./legend";

const props = defineProps<{ drill: Drill; level?: number; from?: number }>();
const words = computed(() => legend(props.drill, props.level));
const stepped = computed(() => props.level !== undefined && moved(props.drill, props.from, props.level).length > 0);
const dialog = ref<HTMLDialogElement>();
const opener = ref<HTMLButtonElement>();
const open = ref(false);

async function show() {
  open.value = true;
  await nextTick();
  dialog.value!.showModal();
}
function closed() {
  open.value = false;
  opener.value?.focus();
}
</script>

<template>
  <figure class="practice-table">
    <div class="board"><TableDiagram :drill="drill" :level="level" :from="from" /></div>
    <figcaption>
      <button ref="opener" type="button" class="link" data-testid="zoom" @click="show">Larger table</button>
      <details>
        <summary>Positions in words</summary>
        <ul data-testid="legend"><li v-for="line in words" :key="line">{{ line }}</li></ul>
      </details>
    </figcaption>
    <dialog ref="dialog" class="zoom" aria-labelledby="zoom-title" @close="closed">
      <template v-if="open">
        <h2 id="zoom-title">{{ drill.title }}</h2>
        <TableDiagram :drill="drill" :level="level" :from="from" vertical />
        <p class="hint">Head rail at the bottom.<template v-if="stepped"> Dashed outline: where it was.</template></p>
        <form method="dialog"><button type="submit" class="primary" data-testid="zoom-close">Close</button></form>
      </template>
    </dialog>
  </figure>
</template>

<style scoped>
.practice-table { margin: 0; }
figcaption { display: flex; flex-wrap: wrap; gap: 0.25rem 1rem; align-items: baseline; margin-top: 0.4rem; font-size: 0.9375rem; }
.link { padding: 0.5rem 0; min-height: 2.75rem; border: 0; background: none; color: var(--link); font-weight: 500; text-decoration: underline; }
details { flex: 1 1 12rem; }
ul { margin: 0.25rem 0 0; padding-left: 1.1rem; color: var(--ink); line-height: 1.45; }
.zoom { width: min(26rem, calc(100vw - 1rem)); max-height: calc(100dvh - 1rem); padding: 0.75rem; border: 0; border-radius: 16px; background: var(--canvas); color: var(--ink); }
.zoom::backdrop { background: rgb(0 0 0 / 0.6); }
.zoom h2 { font-size: 1.25rem; margin: 0 0 0.5rem; }
.zoom :deep(.table) { max-height: calc(100dvh - 9.5rem); width: auto; margin: 0 auto; }
.zoom .hint { margin: 0.25rem 0; font-size: 0.875rem; }
.zoom form button { width: 100%; min-height: 3rem; }
</style>
