<script setup lang="ts">
import { computed } from "vue";
import DataView from "./DataView.vue";
import DrillView from "./DrillView.vue";
import SessionView from "./SessionView.vue";
import { bundledDrills, findDrill } from "./drills";
import { route } from "./route";
import { isStandalone, needsHomeScreenHint } from "./device";
import { active, busy, device, discardActive, install, load, loaded, setDevice, storageError } from "./sessions";

const hint = computed(
  () => install.value !== undefined && device.value.home_hint_dismissed !== true && needsHomeScreenHint(navigator.userAgent, navigator.platform, navigator.maxTouchPoints, isStandalone()),
);
const openTitle = computed(() => active.value && (findDrill(active.value.drill_id, active.value.drill_version)?.title ?? active.value.drill_id));
</script>

<template>
  <main>
    <header>
      <h1><a href="#/">strokelab drills</a></h1>
      <a href="#/data" data-testid="data-link">Your data</a>
    </header>
    <p v-if="storageError" class="error" role="alert">
      {{ storageError }}
      <button v-if="!loaded" type="button" data-testid="retry" :disabled="busy" @click="load">Retry</button>
    </p>
    <p v-if="active && route.name !== 'session'" class="open" data-testid="open-session">
      Session open: {{ openTitle }}.
      <a href="#/session">Resume</a>
      <button type="button" data-testid="discard" @click="discardActive">Discard</button>
    </p>

    <SessionView v-if="route.name === 'session'" :key="active?.id" />
    <DrillView v-else-if="route.name === 'drill'" :id="route.id" />
    <DataView v-else-if="route.name === 'data'" />
    <template v-else>
      <p class="lead">Open pool drills, scored on your phone. Works offline after the first visit.</p>
      <div v-if="hint" class="open" data-testid="home-hint">
        <span>iPhone Safari can clear this app's sessions after a week without a visit. Add it to your Home Screen to keep them: tap Share, then Add to Home Screen.</span>
        <button type="button" data-testid="hint-dismiss" @click="setDevice({ home_hint_dismissed: true })">Got it</button>
      </div>
      <ul v-if="bundledDrills.length" class="drills">
        <li v-for="drill in bundledDrills" :key="drill.id" data-testid="drill">
          <a :href="`#/drill/${drill.id}`">
            <span class="title">{{ drill.title }}</span>
            <span class="level">{{ drill.level }}</span>
          </a>
        </li>
      </ul>
      <p v-else class="empty" data-testid="empty">No drills yet. The first drills are being written.</p>
    </template>
  </main>
</template>

<style>
:root {
  --green: #0f5132;
  font-family: system-ui, -apple-system, "Segoe UI", Roboto, sans-serif;
  color: #1a1a1a;
  background: #ffffff;
}
body { margin: 0; }
main { max-width: 40rem; margin: 0 auto; padding: 1rem 1rem calc(1rem + env(safe-area-inset-bottom)); }
header { display: flex; justify-content: space-between; align-items: baseline; gap: 1rem; }
h1 { font-size: 1.5rem; margin: 0.5rem 0; }
h1 a { color: var(--green); text-decoration: none; }
a { color: var(--green); }
button { font: inherit; padding: 0.5rem 0.9rem; border: 1px solid #bbb; border-radius: 0.5rem; background: #f6f6f6; color: inherit; }
button:disabled { opacity: 0.45; }
.lead { color: #444; margin-top: 0; }
.drills { list-style: none; padding: 0; }
.drills a { display: flex; justify-content: space-between; padding: 0.75rem 0; border-bottom: 1px solid #ddd; color: inherit; text-decoration: none; }
.level { color: #555; text-transform: capitalize; }
.empty, .open { padding: 0.75rem; background: #f3f6f4; border-radius: 0.5rem; }
.open { display: flex; flex-wrap: wrap; gap: 0.5rem; align-items: center; }
.primary { background: var(--green); color: #fff; }
.hint { color: #555; font-size: 0.9rem; }
.error { padding: 0.75rem; background: #fbe9e9; color: #7a1f1f; border-radius: 0.5rem; }
</style>
