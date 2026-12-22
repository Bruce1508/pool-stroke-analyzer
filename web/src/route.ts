/** Hash routes, so the phone's back button works without a router: #/ list, #/drill/<id>, #/session, #/result/<session id>, #/data. */
import { readonly, ref } from "vue";

export type Route = { name: "list" } | { name: "drill"; id: string } | { name: "session" } | { name: "result"; id: string } | { name: "data" };

export function parse(hash: string): Route {
  const drill = /^#\/drill\/([a-z0-9]+(?:-[a-z0-9]+)*)$/.exec(hash);
  if (drill) return { name: "drill", id: drill[1]! };
  const result = /^#\/result\/([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})$/.exec(hash);
  if (result) return { name: "result", id: result[1]! };
  if (hash === "#/session") return { name: "session" };
  return hash === "#/data" ? { name: "data" } : { name: "list" };
}

const current = ref<Route>({ name: "list" });

export const route = readonly(current);

/** Called once from main.ts. */
export function startRouting(): void {
  current.value = parse(location.hash);
  // A new screen starts at its top; otherwise a drill page scrolled to Start would open the session scrolled past its call.
  addEventListener("hashchange", () => {
    current.value = parse(location.hash);
    scrollTo(0, 0);
  });
}

export function go(hash: string): void {
  location.hash = hash;
}

/** Replaces the current history entry, so Back skips a screen that no longer applies (an ended session). */
export function swap(hash: string): void {
  location.replace(hash);
}
