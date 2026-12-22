<script setup lang="ts">
import { computed, ref } from "vue";
import { busy, device, exportText, importText, install, sessions } from "./sessions";
import { MAX_IMPORT_BYTES, TOO_LARGE } from "./transfer";

const result = ref<{ ok: boolean; message: string }>();
const keeping = computed(() =>
  device.value.persisted === true
    ? "This browser has agreed to keep the app's data."
    : device.value.persisted === false
      ? "This browser may clear the app's data when space runs low. Save a backup file now and then."
      : "This browser does not say whether it keeps the app's data. Save a backup file now and then.",
);

let lastUrl: string | undefined;

async function download() {
  const now = new Date();
  const out = await exportText(now);
  if (out === undefined) return;
  const blob = new Blob([out.text], { type: "application/json" });
  // The previous file's URL is released here, not right after the click, so a slow download is never cut off.
  if (lastUrl) URL.revokeObjectURL(lastUrl);
  lastUrl = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = lastUrl;
  a.download = `strokelab-sessions-${new Date(now.getTime() - now.getTimezoneOffset() * 60_000).toISOString().slice(0, 10)}.json`;
  a.click();
  result.value = out.warning ? { ok: false, message: out.warning } : undefined;
}

async function pick(event: Event) {
  const input = event.target as HTMLInputElement;
  const file = input.files?.[0];
  input.value = "";
  if (!file) return;
  try {
    result.value = file.size > MAX_IMPORT_BYTES ? { ok: false, message: TOO_LARGE } : await importText(await file.text());
  } catch {
    result.value = { ok: false, message: "The file could not be checked. Nothing was changed." };
  }
}
</script>

<template>
  <section data-testid="data-view">
    <p class="crumb"><a href="#/">All drills</a></p>
    <h2 class="display">Your data</h2>
    <p>Sessions stay on this device: {{ sessions.length }} stored. Nothing is sent anywhere.</p>
    <p data-testid="persisted">{{ keeping }}</p>

    <h3>Back up</h3>
    <p class="hint">Saves every session as one file. Keep it as a backup, or restore it on another phone. Keep the file to yourself: it holds a private ID for this app.</p>
    <button type="button" class="primary" data-testid="export" :disabled="!install || busy" @click="download">Save a backup file</button>

    <h3>Restore from a backup file</h3>
    <p class="hint">Adds the sessions of a backup file. Nothing here is deleted: when both have the same session, the fuller copy stays. Restoring the same file twice adds nothing.</p>
    <input type="file" class="file" accept="application/json,.json" data-testid="import" :disabled="!install || busy" @change="pick" />
    <p v-if="result" :class="result.ok ? 'panel' : 'error'" role="status" data-testid="import-result">{{ result.message }}</p>
  </section>
</template>

<style scoped>
.file { display: block; max-width: 100%; margin: 0.5rem 0; font: inherit; }
.file::file-selector-button { font: inherit; min-height: 2.75rem; margin-right: 0.75rem; font-weight: 600; padding: 0.5rem 1rem; border: 1px solid var(--ink); border-radius: 12px; background: var(--surface); color: var(--ink); }
.file:disabled::file-selector-button { color: var(--muted); border-color: var(--muted); border-style: dashed; cursor: not-allowed; }
</style>
