/** Sessions and settings on the device in IndexedDB (D35, D38, D39). Version 2 adds the `meta` store for the settings record. */
import type { Session } from "./scoring";
import type { Meta } from "./transfer";

/** The install identity (exported) and this device's own flags (not exported). */
export interface Settings extends Meta { persisted?: boolean; home_hint_dismissed?: boolean }

const DB = "strokelab";
const SESSIONS = "sessions";
const META = "meta";
const SETTINGS_KEY = "settings";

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
async function run<T>(stores: string[], mode: IDBTransactionMode, work: (tx: IDBTransaction) => IDBRequest<T> | void): Promise<T | undefined> {
  const tx = (await open()).transaction(stores, mode);
  const req = work(tx);
  return new Promise((resolve, reject) => {
    tx.oncomplete = () => resolve(req ? req.result : undefined);
    tx.onabort = tx.onerror = () => reject(tx.error ?? (req && req.error) ?? new Error("the write was aborted"));
  });
}

/** Plain copies: Vue's reactive proxies cannot be cloned into IndexedDB. */
const plain = <T>(v: T): T => JSON.parse(JSON.stringify(v));

export async function allSessions(): Promise<Session[]> {
  return (await run([SESSIONS], "readonly", (tx) => tx.objectStore(SESSIONS).getAll() as IDBRequest<Session[]>))!;
}

export async function saveSession(session: Session): Promise<void> {
  await run([SESSIONS], "readwrite", (tx) => tx.objectStore(SESSIONS).put(plain(session)));
}

export async function deleteSession(id: string): Promise<void> {
  await run([SESSIONS], "readwrite", (tx) => tx.objectStore(SESSIONS).delete(id));
}

export function readSettings(): Promise<Settings | undefined> {
  return run([META], "readonly", (tx) => tx.objectStore(META).get(SETTINGS_KEY) as IDBRequest<Settings | undefined>);
}

export async function saveSettings(settings: Settings): Promise<void> {
  await run([META], "readwrite", (tx) => tx.objectStore(META).put(plain(settings), SETTINGS_KEY));
}

/** Writes imported sessions and the merged settings in one transaction: either all are stored or none. */
export async function saveImport(sessions: Session[], settings: Settings): Promise<void> {
  await run([SESSIONS, META], "readwrite", (tx) => {
    for (const s of sessions) tx.objectStore(SESSIONS).put(plain(s));
    tx.objectStore(META).put(plain(settings), SETTINGS_KEY);
  });
}
