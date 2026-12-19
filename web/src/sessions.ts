/** The sessions on this device, kept in step with IndexedDB: a change shows only after it is stored. */
import { computed, ref } from "vue";
import type { Session } from "./scoring";
import { allSessions, deleteSession, loadInstall, readDevice, saveImport, saveSession, updateDevice, type Device } from "./store";
import { buildExport, limitError, MAX_IMPORT_BYTES, mergeMeta, mergeSessions, parseImport, pickMeta, type Meta } from "./transfer";

export const sessions = ref<Session[]>([]);
/** The install identity (D35); undefined until read, or when reading failed. */
export const install = ref<Meta>();
export const device = ref<Device>({});
export const storageError = ref<string>();
/** False until the stored sessions are read, so a new session cannot start beside an open one not yet loaded. */
export const loaded = ref(false);
const writes = ref(0);
/** True while a change is being written; the session screen ignores taps until it is stored. */
export const busy = computed(() => writes.value > 0);

/** A started session with no attempt yet. It is not stored, so a reload drops it and nothing is lost. */
export const fresh = ref<Session>();

/** The session being played: the stored unfinished one, or a fresh one. At most one is open at a time. */
export const active = computed(() => sessions.value.find((s) => s.ended_at === undefined) ?? fresh.value);

async function guard(work: () => Promise<void>): Promise<boolean> {
  writes.value += 1;
  try {
    await work();
    storageError.value = undefined;
    return true;
  } catch (e) {
    storageError.value = `Could not use this device's storage: ${e instanceof Error ? e.message : String(e)}`;
    return false;
  } finally {
    writes.value -= 1;
  }
}

/** Reads the device's sessions, install identity and flags; the first start creates the install id (D35). */
export async function load(): Promise<void> {
  await guard(async () => {
    sessions.value = await allSessions();
    device.value = await readDevice();
    install.value = await loadInstall(() => {
      const id = crypto.randomUUID();
      return { install_id: id, install_ids: [id], stats_enabled: false };
    });
  });
  loaded.value = true;
}

/** Stores a change to this device's flags; refused until the stored state is read. */
export async function setDevice(change: Device): Promise<boolean> {
  if (!install.value) return false;
  return guard(async () => {
    device.value = await updateDevice(change);
  });
}

/** Compact JSON, oldest session first, and a warning when this app could not import it back; undefined until the install identity is read. */
export function exportText(now: Date): { text: string; warning?: string } | undefined {
  if (!install.value) return undefined;
  const ordered = [...sessions.value].sort((a, b) => Date.parse(a.started_at) - Date.parse(b.started_at));
  const file = buildExport(install.value, ordered, now);
  const text = JSON.stringify(file);
  const over = text.length > MAX_IMPORT_BYTES ? `it is over ${MAX_IMPORT_BYTES / 1024 / 1024} MB` : limitError(file);
  return over ? { text, warning: `The file is saved, but this version of the app cannot import it back: ${over}.` } : { text };
}

const WAIT = { ok: false, message: "Wait for the current change to be saved, then import again." };

/** Validates and merges an export file. A rejected file, or a failed write, changes nothing. Returns what happened, for the player. */
export async function importText(text: string): Promise<{ ok: boolean; message: string }> {
  if (busy.value || !install.value) return WAIT;
  const parsed = await parseImport(text);
  if (!parsed.ok) return { ok: false, message: parsed.error };
  if (busy.value) return WAIT;
  const merge = mergeSessions(sessions.value, parsed.file.sessions);
  const stored = await guard(async () => {
    install.value = await saveImport(merge.put, pickMeta(parsed.file), install.value!, mergeMeta);
    const ids = new Set(merge.put.map((s) => s.id));
    sessions.value = [...sessions.value.filter((s) => !ids.has(s.id)), ...merge.put];
    if (merge.put.some((s) => s.ended_at === undefined)) fresh.value = undefined;
  });
  if (!stored) return { ok: false, message: "The import could not be saved on this device. Nothing was changed." };
  const skipped = merge.skippedOpen ? ` ${merge.skippedOpen} open session${merge.skippedOpen === 1 ? " was" : "s were"} skipped because a session is open here.` : "";
  return { ok: true, message: `Imported: ${merge.added} new, ${merge.updated} updated, ${merge.unchanged} already here.${skipped}` };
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
