/** Hash routes, so the phone's back button works without a router: #/ list, #/drill/<id>, #/session, #/data. */
import { readonly, ref } from "vue";

export type Route = { name: "list" } | { name: "drill"; id: string } | { name: "session" } | { name: "data" };

export function parse(hash: string): Route {
  const drill = /^#\/drill\/([a-z0-9]+(?:-[a-z0-9]+)*)$/.exec(hash);
  if (drill) return { name: "drill", id: drill[1]! };
  if (hash === "#/session") return { name: "session" };
  return hash === "#/data" ? { name: "data" } : { name: "list" };
}

const current = ref<Route>({ name: "list" });

export const route = readonly(current);

/** Called once from main.ts. */
export function startRouting(): void {
  current.value = parse(location.hash);
  addEventListener("hashchange", () => (current.value = parse(location.hash)));
}

export function go(hash: string): void {
  location.hash = hash;
}
