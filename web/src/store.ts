/** Sessions on the device in IndexedDB (D35, D38): one object store keyed by session id. */
import type { Session } from "./scoring";

const DB = "strokelab";
const STORE = "sessions";

let db: Promise<IDBDatabase> | undefined;

/** Opens once; a failed open or a connection the browser closes is retried on the next call. */
function open(): Promise<IDBDatabase> {
  db ??= new Promise<IDBDatabase>((resolve, reject) => {
    const r = indexedDB.open(DB, 1);
    r.onupgradeneeded = () => r.result.createObjectStore(STORE, { keyPath: "id" });
    r.onsuccess = () => {
      r.result.onclose = () => (db = undefined);
      resolve(r.result);
    };
    r.onerror = () => reject(r.error);
  }).catch((e) => {
    db = undefined;
    throw e;
  });
  return db;
}

/** Runs one request and settles when its transaction commits, so an aborted write is an error, not a success. */
async function run<T>(mode: IDBTransactionMode, work: (s: IDBObjectStore) => IDBRequest<T>): Promise<T> {
  const tx = (await open()).transaction(STORE, mode);
  const req = work(tx.objectStore(STORE));
  return new Promise((resolve, reject) => {
    tx.oncomplete = () => resolve(req.result);
    tx.onabort = tx.onerror = () => reject(tx.error ?? req.error ?? new Error("the write was aborted"));
  });
}

export function allSessions(): Promise<Session[]> {
  return run("readonly", (s) => s.getAll() as IDBRequest<Session[]>);
}

/** Writes a plain copy: Vue's reactive proxies cannot be cloned into IndexedDB. */
export async function saveSession(session: Session): Promise<void> {
  await run("readwrite", (s) => s.put(JSON.parse(JSON.stringify(session))));
}

export async function deleteSession(id: string): Promise<void> {
  await run("readwrite", (s) => s.delete(id));
}
