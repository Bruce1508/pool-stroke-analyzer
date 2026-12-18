import { createApp } from "vue";
import { registerSW } from "virtual:pwa-register";
import App from "./App.vue";
import { requestPersist } from "./device";
import { startRouting } from "./route";
import { load, settings, updateSettings } from "./sessions";

registerSW({ immediate: true });
startRouting();
createApp(App).mount("#app");

/** Asks on every start (D35), after the settings exist, and records the answer for the data page. */
async function start() {
  await load();
  const persisted = await requestPersist();
  if (persisted !== undefined && settings.value) await updateSettings({ persisted });
}
void start();
