import { createApp } from "vue";
import { registerSW } from "virtual:pwa-register";
import App from "./App.vue";
import { startRouting } from "./route";
import { load } from "./sessions";

registerSW({ immediate: true });
startRouting();
void load();
createApp(App).mount("#app");
