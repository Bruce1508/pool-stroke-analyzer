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

/** Runs the work in one transaction and settles when it commits, so an aborted write is an error and a multi-store write is all or nothing. */
async function run(stores: string[], mode: IDBTransactionMode, work: (tx: IDBTransaction) => void): Promise<void> {
  const tx = (await open()).transaction(stores, mode);
  work(tx);
  return new Promise((resolve, reject) => {
    tx.oncomplete = () => resolve();
    tx.onabort = tx.onerror = () => reject(tx.error ?? new Error("the write was aborted"));
  });
}

/** Plain copies: Vue's reactive proxies cannot be cloned into IndexedDB. */
const plain = <T>(v: T): T => JSON.parse(JSON.stringify(v));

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

export async function allSessions(): Promise<Session[]> {
  let out: Session[] = [];
  await run([SESSIONS], "readonly", (tx) => {
    const req = tx.objectStore(SESSIONS).getAll();
    req.onsuccess = () => (out = req.result);
  });
  return out;
}

export async function saveSession(session: Session): Promise<void> {
  await run([SESSIONS], "readwrite", (tx) => tx.objectStore(SESSIONS).put(plain(session)));
}

export async function deleteSession(id: string): Promise<void> {
  await run([SESSIONS], "readwrite", (tx) => tx.objectStore(SESSIONS).delete(id));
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

/** Writes imported sessions and merges the install identity with the stored one (or `local` if the stored one is broken) in one transaction: either all of it is stored or none. */
export async function saveImport(sessions: Session[], imported: Meta, local: Meta, merge: (local: Meta, imported: Meta) => Meta): Promise<Meta> {
  let out!: Meta;
  await run([SESSIONS, META], "readwrite", (tx) => {
    for (const s of sessions) tx.objectStore(SESSIONS).put(plain(s));
    update(tx, INSTALL, (cur) => merge(isMeta(cur) ? cur : local, imported), (next) => (out = next));
  });
  return out;
}
