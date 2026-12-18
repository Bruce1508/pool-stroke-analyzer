<script setup lang="ts">
import { bundledDrills } from "./drills";
</script>

<template>
  <main>
    <h1>strokelab drills</h1>
    <p class="lead">Open pool drills, scored on your phone. Works offline after the first visit.</p>
    <ul v-if="bundledDrills.length" class="drills">
      <li v-for="drill in bundledDrills" :key="drill.id" data-testid="drill">
        <span class="title">{{ drill.title }}</span>
        <span class="level">{{ drill.level }}</span>
      </li>
    </ul>
    <p v-else class="empty" data-testid="empty">No drills yet. The first drills are being written.</p>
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
h1 { color: var(--green); font-size: 1.5rem; margin: 0.5rem 0; }
.lead { color: #444; margin-top: 0; }
.drills { list-style: none; padding: 0; }
.drills li { display: flex; justify-content: space-between; padding: 0.75rem 0; border-bottom: 1px solid #ddd; }
.level { color: #555; text-transform: capitalize; }
.empty { padding: 1rem; background: #f3f6f4; border-radius: 0.5rem; }
</style>
