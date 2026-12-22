/** Sessions and settings on the device in IndexedDB (D35, D38, D39). Version 2 adds the `meta` store: the install identity and this device's flags. */
import type { Session } from "./scoring";
import type { Meta } from "./transfer";

/** This device's own flags; never exported. */
export interface Device { persisted?: boolean; home_hint_dismissed?: boolean }

const DB = "strokelab";
const SESSIONS = "sessions";
const META = "meta";
const INSTALL = "install";
const DEVICE = "device";

let db: Promise<IDBDatabase> | undefined;

/** Opens once; a failed open, a closed connection or a newer version in another tab makes the next call open again. */
function open(): Promise<IDBDatabase> {
  db ??= new Promise<IDBDatabase>((resolve, reject) => {
    const r = indexedDB.open(DB, 2);
    r.onupgradeneeded = () => {
      if (!r.result.objectStoreNames.contains(SESSIONS)) r.result.createObjectStore(SESSIONS, { keyPath: "id" });
      if (!r.result.objectStoreNames.contains(META)) r.result.createObjectStore(META);
    };
    r.onblocked = () => reject(new Error("another strokelab tab holds an older version open; close it and reload"));
    r.onsuccess = () => {
      const conn = r.result;
      conn.onclose = () => (db = undefined);
      conn.onversionchange = () => {
        conn.close();
        db = undefined;
      };
      resolve(conn);
    };
    r.onerror = () => reject(r.error);
  }).catch((e) => {
    db = undefined;
    throw e;
  });
  return db;
}

/** Another tab changed the stored sessions since this tab last read or wrote them. */
export class StaleError extends Error {}

/** Runs the work in one transaction and settles when it commits, so an aborted write is an error and a multi-store write is all or nothing. `fail` aborts it with that error. */
async function run(stores: string[], mode: IDBTransactionMode, work: (tx: IDBTransaction, fail: (e: Error) => void) => void): Promise<void> {
  const tx = (await open()).transaction(stores, mode);
  let failure: Error | undefined;
  try {
    work(tx, (e) => {
      failure = e;
      tx.abort();
    });
  } catch (e) {
    tx.abort();
    throw e;
  }
  return new Promise((resolve, reject) => {
    tx.oncomplete = () => resolve();
    tx.onabort = tx.onerror = () => reject(failure ?? tx.error ?? new Error("the write was aborted"));
  });
}

/** Plain copies: Vue's reactive proxies cannot be cloned into IndexedDB. */
const plain = <T>(v: T): T => JSON.parse(JSON.stringify(v));

/** Rows are plain JSON in both places, so equal text means the same record. */
const same = (a: unknown, b: unknown) => JSON.stringify(a ?? null) === JSON.stringify(b ?? null);

const isOpen = (s: Session) => s.ended_at === undefined;

const isMeta = (m: unknown): m is Meta =>
  typeof (m as Meta)?.install_id === "string" && Array.isArray((m as Meta).install_ids) && (m as Meta).install_ids.includes((m as Meta).install_id) && typeof (m as Meta).stats_enabled === "boolean";

/** Reads a record and writes back what `change` makes of it, inside the caller's transaction, so concurrent writers never undo each other. */
function update<T>(tx: IDBTransaction, key: string, change: (current: unknown) => T, done: (next: T) => void): void {
  const meta = tx.objectStore(META);
  const req = meta.get(key);
  req.onsuccess = () => {
    const next = change(req.result);
    if (next !== req.result) meta.put(plain(next), key);
    done(next);
  };
}

/** The stored sessions and install identity, read together so an export never mixes two moments. A broken identity reads as undefined. */
export async function readExport(): Promise<{ sessions: Session[]; install?: Meta }> {
  let out!: { sessions: Session[]; install?: Meta };
  await run([SESSIONS, META], "readonly", (tx) => {
    const s = tx.objectStore(SESSIONS).getAll();
    const i = tx.objectStore(META).get(INSTALL);
    i.onsuccess = () => (out = { sessions: s.result, install: isMeta(i.result) ? i.result : undefined });
  });
  return out;
}

export async function allSessions(): Promise<Session[]> {
  let out: Session[] = [];
  await run([SESSIONS], "readonly", (tx) => {
    const req = tx.objectStore(SESSIONS).getAll();
    req.onsuccess = () => (out = req.result);
  });
  return out;
}

/**
 * Stores `next` as session `id`, or deletes the row when `next` is undefined, only if the stored row still equals `seen`:
 * the copy this tab last read or wrote, undefined for a session never stored. A session stored for the first time
 * must also find no other open session. Otherwise nothing changes and it throws StaleError.
 */
export async function writeSession(id: string, seen: Session | undefined, next: Session | undefined): Promise<void> {
  await run([SESSIONS], "readwrite", (tx, fail) => {
    const rows = tx.objectStore(SESSIONS);
    const req = rows.get(id);
    req.onsuccess = () => {
      if (!same(req.result, seen)) return fail(new StaleError());
      if (!next) return void rows.delete(id);
      if (seen || !isOpen(next)) return void rows.put(plain(next));
      const all = rows.getAll();
      all.onsuccess = () => {
        if ((all.result as Session[]).some((s) => isOpen(s) && s.id !== id)) return fail(new StaleError());
        rows.put(plain(next));
      };
    };
  });
}

/** The stored install identity; a missing or broken record is replaced by `fresh()` (D35: the first start creates the install id). */
export async function loadInstall(fresh: () => Meta): Promise<Meta> {
  let out!: Meta;
  await run([META], "readwrite", (tx) => update(tx, INSTALL, (cur) => (isMeta(cur) ? cur : fresh()), (next) => (out = next)));
  return out;
}

export async function readDevice(): Promise<Device> {
  let out: Device = {};
  await run([META], "readonly", (tx) => {
    const req = tx.objectStore(META).get(DEVICE);
    req.onsuccess = () => (out = req.result ?? {});
  });
  return out;
}

export async function updateDevice(change: Device): Promise<Device> {
  let out!: Device;
  await run([META], "readwrite", (tx) => update(tx, DEVICE, (cur) => ({ ...(cur as Device | undefined), ...change }), (next) => (out = next)));
  return out;
}

/**
 * Writes the sessions `pick` chooses from the stored ones, and merges the install identity with the stored one (or `local` if the stored one is broken),
 * in one transaction: either all of it is stored or none, and the choice sees every session another tab stored. Returns the stored identity and sessions.
 */
export async function saveImport(pick: (stored: Session[]) => Session[], imported: Meta, local: Meta, merge: (local: Meta, imported: Meta) => Meta): Promise<{ meta: Meta; sessions: Session[] }> {
  let meta!: Meta;
  let sessions!: Session[];
  await run([SESSIONS, META], "readwrite", (tx) => {
    const all = tx.objectStore(SESSIONS).getAll();
    all.onsuccess = () => {
      const put = pick(all.result);
      for (const s of put) tx.objectStore(SESSIONS).put(plain(s));
      const ids = new Set(put.map((s) => s.id));
      sessions = [...(all.result as Session[]).filter((s) => !ids.has(s.id)), ...put];
    };
    update(tx, INSTALL, (cur) => merge(isMeta(cur) ? cur : local, imported), (next) => (meta = next));
  });
  return { meta, sessions };
}
