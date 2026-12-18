/** The sessions on this device, kept in step with IndexedDB: a change shows only after it is stored. */
import { computed, ref } from "vue";
import type { Session } from "./scoring";
import { allSessions, deleteSession, saveSession } from "./store";

export const sessions = ref<Session[]>([]);
export const storageError = ref<string>();
/** False until the stored sessions are read, so a new session cannot start beside an open one not yet loaded. */
export const loaded = ref(false);
/** True while a change is being written; the session screen ignores taps until it is stored. */
export const busy = ref(false);

/** A started session with no attempt yet. It is not stored, so a reload drops it and nothing is lost. */
export const fresh = ref<Session>();

/** The session being played: the stored unfinished one, or a fresh one. At most one is open at a time. */
export const active = computed(() => sessions.value.find((s) => s.ended_at === undefined) ?? fresh.value);

async function guard(work: () => Promise<void>): Promise<boolean> {
  busy.value = true;
  try {
    await work();
    storageError.value = undefined;
    return true;
  } catch (e) {
    storageError.value = `Could not save on this device: ${e instanceof Error ? e.message : String(e)}`;
    return false;
  } finally {
    busy.value = false;
  }
}

export async function load(): Promise<void> {
  await guard(async () => {
    sessions.value = await allSessions();
  });
  loaded.value = true;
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

/** Drops the open session after the player confirms; a session with attempts is deleted from the device. */
export async function discardActive(): Promise<boolean> {
  const s = active.value;
  if (busy.value) return false;
  if (!s) return true;
  if (s.attempts.length && !confirm(`Discard this session and its ${s.attempts.length} attempts?`)) return false;
  if (s.attempts.length && !(await remove(s.id))) return false;
  fresh.value = undefined;
  return true;
}
