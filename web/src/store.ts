/** Sessions on the device in IndexedDB (D35, D38): one object store keyed by session id. */
import type { Session } from "./scoring";

const DB = "strokelab";
const STORE = "sessions";

let db: Promise<IDBDatabase> | undefined;

function request<T>(r: IDBRequest<T>): Promise<T> {
  return new Promise((resolve, reject) => {
    r.onsuccess = () => resolve(r.result);
    r.onerror = () => reject(r.error);
  });
}

function open(): Promise<IDBDatabase> {
  db ??= new Promise((resolve, reject) => {
    const r = indexedDB.open(DB, 1);
    r.onupgradeneeded = () => r.result.createObjectStore(STORE, { keyPath: "id" });
    r.onsuccess = () => resolve(r.result);
    r.onerror = () => reject(r.error);
  });
  return db;
}

async function store(mode: IDBTransactionMode): Promise<IDBObjectStore> {
  return (await open()).transaction(STORE, mode).objectStore(STORE);
}

export async function allSessions(): Promise<Session[]> {
  return request((await store("readonly")).getAll() as IDBRequest<Session[]>);
}

/** Writes a plain copy: Vue's reactive proxies cannot be cloned into IndexedDB. */
export async function saveSession(s: Session): Promise<void> {
  await request((await store("readwrite")).put(JSON.parse(JSON.stringify(s))));
}

export async function deleteSession(id: string): Promise<void> {
  await request((await store("readwrite")).delete(id));
}
