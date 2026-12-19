import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import Ajv2020 from "ajv/dist/2020.js";
import type { Page } from "@playwright/test";

const read = (name: string) => JSON.parse(readFileSync(fileURLToPath(new URL(`../../schemas/${name}`, import.meta.url)), "utf8"));
const ajv = new Ajv2020({ allErrors: true }).addSchema(read("session.schema.json"));
export const validateSession = ajv.getSchema(read("session.schema.json").$id)!;
export const validateExport = ajv.compile(read("export.schema.json"));

export type Row = Record<string, unknown>;

/** Everything the app stored, read straight from IndexedDB. */
export function dump(page: Page): Promise<{ sessions: Row[]; install: Row | undefined; device: Row | undefined }> {
  return page.evaluate(
    () =>
      new Promise((resolve, reject) => {
        const r = indexedDB.open("strokelab");
        r.onsuccess = () => {
          const names = [...r.result.objectStoreNames];
          if (!names.includes("meta")) {
            r.result.close();
            return resolve({ sessions: [], install: undefined, device: undefined });
          }
          const tx = r.result.transaction(["sessions", "meta"]);
          const s = tx.objectStore("sessions").getAll();
          const i = tx.objectStore("meta").get("install");
          const d = tx.objectStore("meta").get("device");
          tx.oncomplete = () => {
            r.result.close();
            resolve({ sessions: s.result, install: i.result, device: d.result });
          };
          tx.onerror = () => reject(tx.error);
        };
        r.onerror = () => reject(r.error);
      }),
  );
}

/** Puts records into the app's database, as another version of the app or a damaged store would have left them. */
export function seed(page: Page, store: "sessions" | "meta", value: Row, key?: string): Promise<void> {
  return page.evaluate(
    ([store, value, key]) =>
      new Promise<void>((resolve, reject) => {
        const r = indexedDB.open("strokelab");
        r.onerror = () => reject(r.error);
        r.onsuccess = () => {
          const tx = r.result.transaction(store, "readwrite");
          tx.objectStore(store).put(value, key ?? undefined);
          tx.oncomplete = () => {
            r.result.close();
            resolve();
          };
          tx.onerror = () => reject(tx.error);
        };
      }),
    [store, value, key ?? null] as const,
  );
}

/** Waits until the app has read its stored state: export is enabled only once the install identity is loaded. */
export async function waitLoaded(page: Page): Promise<void> {
  await page.goto("/#/data");
  await page.getByTestId("export").and(page.locator(":enabled")).waitFor();
}
