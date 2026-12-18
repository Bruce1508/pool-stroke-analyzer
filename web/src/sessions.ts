/** The sessions on this device, kept in step with IndexedDB: a change shows only after it is stored. */
import { computed, ref } from "vue";
import type { Session } from "./scoring";
import { allSessions, deleteSession, readSettings, saveImport, saveSession, saveSettings, type Settings } from "./store";
import { buildExport, mergeMeta, mergeSessions, parseImport } from "./transfer";

export const sessions = ref<Session[]>([]);
export const settings = ref<Settings>();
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

/** Reads the device's sessions and settings; the first start creates the install id (D35). */
export async function load(): Promise<void> {
  await guard(async () => {
    sessions.value = await allSessions();
    let s = await readSettings();
    if (!s) {
      const id = crypto.randomUUID();
      s = { install_id: id, install_ids: [id], stats_enabled: false };
      await saveSettings(s);
    }
    settings.value = s;
  });
  loaded.value = true;
}

/** Stores a change to this device's flags. */
export function updateSettings(change: Partial<Settings>): Promise<boolean> {
  return guard(async () => {
    const next = { ...settings.value!, ...change };
    await saveSettings(next);
    settings.value = next;
  });
}

export function exportText(now: Date): string {
  const { install_id, install_ids, stats_enabled } = settings.value!;
  const ordered = [...sessions.value].sort((a, b) => a.started_at.localeCompare(b.started_at));
  return JSON.stringify(buildExport({ install_id, install_ids, stats_enabled }, ordered, now), null, 2);
}

/** Validates and merges an export file. A rejected file, or a failed write, changes nothing. Returns what happened, for the player. */
export async function importText(text: string): Promise<{ ok: boolean; message: string }> {
  if (busy.value || !settings.value) return { ok: false, message: "Wait for the current change to be saved, then import again." };
  const parsed = await parseImport(text);
  if (!parsed.ok) return { ok: false, message: parsed.error };
  const merge = mergeSessions(sessions.value, parsed.file.sessions);
  const nextSettings = { ...settings.value, ...mergeMeta(settings.value, parsed.file) };
  const stored = await guard(async () => {
    await saveImport(merge.put, nextSettings);
    const ids = new Set(merge.put.map((s) => s.id));
    sessions.value = [...sessions.value.filter((s) => !ids.has(s.id)), ...merge.put];
    settings.value = nextSettings;
    if (merge.put.some((s) => s.ended_at === undefined)) fresh.value = undefined;
  });
  if (!stored) return { ok: false, message: "The import could not be saved on this device. Nothing was changed." };
  const skipped = merge.skippedOpen ? ` ${merge.skippedOpen} open session${merge.skippedOpen === 1 ? " was" : "s were"} skipped because a session is open here.` : "";
  return { ok: true, message: `Imported: ${merge.added} new, ${merge.updated} updated, ${parsed.file.sessions.length - merge.added - merge.updated - merge.skippedOpen} already here.${skipped}` };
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
