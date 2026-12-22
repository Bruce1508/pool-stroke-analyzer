/** The sessions on this device, kept in step with IndexedDB: a change shows only after it is stored. */
import { computed, ref } from "vue";
import type { Drill } from "./drills";
import { go } from "./route";
import { newSession, type Session } from "./scoring";
import { requestPersist } from "./device";
import { allSessions, loadInstall, readDevice, readExport, saveImport, StaleError, updateDevice, writeSession, type Device } from "./store";
import { buildExport, invalidStoredPoints, limitError, MAX_IMPORT_BYTES, mergeMeta, mergeSessions, parseImport, pickMeta, type Merge, type Meta } from "./transfer";

export const sessions = ref<Session[]>([]);
/** The install identity (D35); undefined until read, or when reading failed. */
export const install = ref<Meta>();
export const device = ref<Device>({});
export const storageError = ref<string>();
/** False until the stored sessions are read, so a new session cannot start beside an open one not yet loaded, or on a device whose storage does not open. */
export const loaded = ref(false);
const writes = ref(0);
/** True while a change is being written; the session screen ignores taps until it is stored. */
export const busy = computed(() => writes.value > 0);

/** A started session with no attempt yet. It is not stored, so a reload drops it and nothing is lost. */
export const fresh = ref<Session>();

/** The session being played: the stored unfinished one, or a fresh one. At most one is open at a time. */
export const active = computed(() => sessions.value.find((s) => s.ended_at === undefined) ?? fresh.value);

const STALE = "Another tab changed your sessions. This was not saved here; this tab now shows what is stored.";
const reason = (e: unknown) => (e instanceof Error ? e.message : String(e)).replace(/\.$/, "");

/**
 * Runs a storage change, reporting a failure with `failed`. A change refused because another tab got there first rereads the stored sessions.
 * Only a session change or a load clears an earlier error (`clears`), so a side read never hides an unsaved attempt.
 */
async function guard(work: () => Promise<void>, failed = "Could not use this device's storage.", clears = true): Promise<boolean> {
  writes.value += 1;
  try {
    await work();
    if (clears) storageError.value = undefined;
    return true;
  } catch (e) {
    if (!(e instanceof StaleError)) {
      storageError.value = `${failed} Details: ${reason(e)}.`;
      return false;
    }
    storageError.value = STALE;
    try {
      sessions.value = await allSessions();
      fresh.value = undefined;
    } catch (again) {
      storageError.value = `${STALE} Reading it failed, reload the page. Details: ${reason(again)}.`;
    }
    return false;
  } finally {
    writes.value -= 1;
  }
}

/** Reads the device's sessions, install identity and flags; the first start creates the install id (D35). Then asks to keep the data, on every start (D35), and records the answer for the data page. */
export async function load(): Promise<void> {
  loaded.value = await guard(async () => {
    const stored = await allSessions();
    const flags = await readDevice();
    const meta = await loadInstall(() => {
      const id = crypto.randomUUID();
      return { install_id: id, install_ids: [id], stats_enabled: false };
    });
    // Assigned only once every read succeeded, so a half-read device offers no session to play.
    [sessions.value, device.value, install.value] = [stored, flags, meta];
  }, "Could not open this device's storage. Sessions cannot be saved.");
  if (!loaded.value) return;
  // A refused or failed request leaves the answer unknown; it never stops the app from saving.
  const persisted = await requestPersist().catch(() => undefined);
  if (persisted !== undefined) await setDevice({ persisted });
}

/** Stores a change to this device's flags; refused until the stored state is read. */
export async function setDevice(change: Device): Promise<boolean> {
  if (!install.value) return false;
  return guard(
    async () => {
      device.value = await updateDevice(change);
    },
    undefined,
    false,
  );
}

/** Compact JSON of the stored sessions, oldest first, and a warning when this app could not import it back; undefined until the install identity is read, or when the sessions cannot be read. */
export async function exportText(now: Date): Promise<{ text: string; warning?: string } | undefined> {
  if (busy.value || !install.value) return undefined;
  const read = await guard(
    async () => {
      const stored = await readExport();
      sessions.value = stored.sessions;
      if (stored.install) install.value = stored.install;
    },
    undefined,
    false,
  );
  if (!read) return undefined;
  const ordered = [...sessions.value].sort((a, b) => Date.parse(a.started_at) - Date.parse(b.started_at));
  const file = buildExport(install.value, ordered, now);
  const text = JSON.stringify(file);
  const over = text.length > MAX_IMPORT_BYTES ? `it is over ${MAX_IMPORT_BYTES / 1024 / 1024} MB` : limitError(file);
  const problem = over ?? (ordered.some(invalidStoredPoints) ? "a stored score does not match its drill" : undefined);
  return problem ? { text, warning: `The file is saved, but this version of the app cannot import it back: ${problem}.` } : { text };
}

const WAIT = { ok: false, message: "Wait for the current change to be saved, then import again." };

/** Validates and merges an export file. A rejected file, or a failed write, changes nothing. Returns what happened, for the player. */
export async function importText(text: string): Promise<{ ok: boolean; message: string }> {
  if (busy.value || !install.value) return WAIT;
  const parsed = await parseImport(text);
  if (!parsed.ok) return { ok: false, message: parsed.error };
  if (busy.value) return WAIT;
  let merge!: Merge;
  const stored = await guard(async () => {
    const saved = await saveImport((current) => (merge = mergeSessions(current, parsed.file.sessions)).put, pickMeta(parsed.file), install.value!, mergeMeta);
    install.value = saved.meta;
    sessions.value = saved.sessions;
    if (merge.put.some((s) => s.ended_at === undefined)) fresh.value = undefined;
  });
  if (!stored) return { ok: false, message: "The import could not be saved on this device. Nothing was changed." };
  const skipped = merge.skippedOpen ? ` ${merge.skippedOpen} open session${merge.skippedOpen === 1 ? " was" : "s were"} skipped because a session is open here.` : "";
  const conflicts = merge.conflicts ? ` Skipped ${merge.conflicts} with a matching ID but a different drill or version. Local scores kept.` : "";
  return { ok: true, message: `Imported: ${merge.added} new, ${merge.updated} updated, ${merge.unchanged} already here.${skipped}${conflicts}` };
}

const seen = (id: string) => sessions.value.find((x) => x.id === id);

/** Stores a session unless another tab changed it since this tab last saw it. */
export function put(s: Session, failed?: string): Promise<boolean> {
  return guard(async () => {
    await writeSession(s.id, seen(s.id), s);
    sessions.value = [...sessions.value.filter((x) => x.id !== s.id), s];
  }, failed);
}

/** Deletes a session unless another tab changed it since this tab last saw it. */
export function remove(id: string): Promise<boolean> {
  return guard(async () => {
    await writeSession(id, seen(id), undefined);
    sessions.value = sessions.value.filter((x) => x.id !== id);
  });
}

/** Opens the session screen: the open session if there is one, otherwise a fresh session of `drill`. */
export function begin(drill: Drill): void {
  if (!active.value) fresh.value = newSession(drill, new Date(), crypto.randomUUID());
  go("#/session");
}

/** Drops the open session after the player confirms; a session with attempts is deleted from the device. */
export async function discardActive(): Promise<boolean> {
  const s = active.value;
  if (busy.value) return false;
  if (!s) return true;
  if (s.attempts.length && !confirm(`Discard this session and its ${s.attempts.length} ${s.attempts.length === 1 ? "attempt" : "attempts"}?`)) return false;
  if (s.attempts.length && !(await remove(s.id))) return false;
  fresh.value = undefined;
  return true;
}
