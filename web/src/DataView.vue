<script setup lang="ts">
import { computed, ref } from "vue";
import { busy, exportText, importText, loaded, sessions, settings } from "./sessions";
import { MAX_IMPORT_BYTES } from "./transfer";

const result = ref<{ ok: boolean; message: string }>();
const keeping = computed(() =>
  settings.value?.persisted === true
    ? "This browser has agreed to keep the app's data."
    : settings.value?.persisted === false
      ? "This browser may clear the app's data when space runs low. Export a backup now and then."
      : "This browser does not say whether it keeps the app's data. Export a backup now and then.",
);

let lastUrl: string | undefined;

function download() {
  const now = new Date();
  // The previous file's URL is released here, not right after the click, so a slow download is never cut off.
  if (lastUrl) URL.revokeObjectURL(lastUrl);
  lastUrl = URL.createObjectURL(new Blob([exportText(now)], { type: "application/json" }));
  const a = document.createElement("a");
  a.href = lastUrl;
  a.download = `strokelab-sessions-${now.toISOString().slice(0, 10)}.json`;
  a.click();
}

async function pick(event: Event) {
  const input = event.target as HTMLInputElement;
  const file = input.files?.[0];
  input.value = "";
  if (!file) return;
  result.value = file.size > MAX_IMPORT_BYTES
    ? { ok: false, message: `The file is too large: the limit is ${MAX_IMPORT_BYTES / 1024 / 1024} MB.` }
    : await importText(await file.text());
}
</script>

<template>
  <section data-testid="data-view">
    <p><a href="#/">All drills</a></p>
    <h2>Your data</h2>
    <p>Sessions stay on this device: {{ sessions.length }} stored. Nothing is sent anywhere.</p>
    <p data-testid="persisted">{{ keeping }}</p>

    <h3>Export</h3>
    <p class="hint">Saves every session as one file. Keep it as a backup, or import it on another phone.</p>
    <button type="button" class="primary" data-testid="export" :disabled="!loaded || busy" @click="download">Export sessions</button>

    <h3>Import</h3>
    <p class="hint">Adds the sessions of an export file. Sessions already here are kept; importing the same file twice adds nothing.</p>
    <label class="file">
      <input type="file" accept="application/json,.json" data-testid="import" :disabled="!loaded || busy" @change="pick" />
    </label>
    <p v-if="result" :class="result.ok ? 'ok' : 'error'" role="status" data-testid="import-result">{{ result.message }}</p>
  </section>
</template>

<style scoped>
.file { display: block; margin: 0.5rem 0; }
.ok { padding: 0.75rem; background: #f3f6f4; border-radius: 0.5rem; }
</style>
