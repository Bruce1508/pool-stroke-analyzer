import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import Ajv2020 from "ajv/dist/2020.js";
import { expect, type Page } from "@playwright/test";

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
          const hasMeta = r.result.objectStoreNames.contains("meta");
          const tx = r.result.transaction(hasMeta ? ["sessions", "meta"] : ["sessions"]);
          const s = tx.objectStore("sessions").getAll();
          const i = hasMeta ? tx.objectStore("meta").get("install") : undefined;
          const d = hasMeta ? tx.objectStore("meta").get("device") : undefined;
          tx.oncomplete = () => {
            r.result.close();
            resolve({ sessions: s.result, install: i?.result, device: d?.result });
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

export async function openDrill(page: Page, title: string): Promise<void> {
  await page.getByRole("link", { name: new RegExp(title) }).click();
  await expect(page.getByTestId("drill-view").getByRole("heading", { name: title })).toBeVisible();
}

/** Ends the open session, checks its result screen, then opens the drill's history, as a player does after saving (audit 07). */
export async function endAndOpenHistory(page: Page): Promise<void> {
  await page.getByTestId("end").click();
  await expect(page.getByTestId("result-score")).toBeVisible();
  await page.getByTestId("history").click();
  await expect(page.getByTestId("drill-view")).toBeVisible();
}
