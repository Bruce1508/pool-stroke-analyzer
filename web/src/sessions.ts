/** The sessions on this device, kept in step with IndexedDB: a change shows only after it is stored. */
import { computed, ref } from "vue";
import type { Session } from "./scoring";
import { allSessions, deleteSession, saveSession } from "./store";

export const sessions = ref<Session[]>([]);
export const storageError = ref<string>();

/** A started session with no attempt yet. It is not stored, so a reload drops it and nothing is lost. */
export const fresh = ref<Session>();

/** The session being played: the stored unfinished one, or a fresh one. At most one is open at a time. */
export const active = computed(() => sessions.value.find((s) => s.ended_at === undefined) ?? fresh.value);

async function guard(work: () => Promise<void>): Promise<boolean> {
  try {
    await work();
    storageError.value = undefined;
    return true;
  } catch (e) {
    storageError.value = `Could not save on this device: ${e instanceof Error ? e.message : String(e)}`;
    return false;
  }
}

export function load(): Promise<boolean> {
  return guard(async () => {
    sessions.value = await allSessions();
  });
}

export function put(s: Session): Promise<boolean> {
  return guard(async () => {
    await saveSession(s);
    sessions.value = [...sessions.value.filter((x) => x.id !== s.id), s];
  });
}

export function remove(id: string): Promise<boolean> {
  return guard(async () => {
    await deleteSession(id);
    sessions.value = sessions.value.filter((x) => x.id !== id);
  });
}
