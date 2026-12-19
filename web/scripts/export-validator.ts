/** Vite plugin: compiles schemas/export.schema.json (with the session schema) to plain JavaScript at build time, so the app validates imports without `new Function` and the CSP needs no `unsafe-eval` (D40). */
import { readFileSync } from "node:fs";
import Ajv2020 from "ajv/dist/2020.js";
import standaloneCode from "ajv/dist/standalone/index.js";
import type { Plugin } from "vite";

const ID = "virtual:export-validator";
const UCS2 = 'require("ajv/dist/runtime/ucs2length").default';

const read = (name: string) => JSON.parse(readFileSync(new URL(`../../schemas/${name}`, import.meta.url), "utf8"));

/** The module source: `export const validate`, a standalone Ajv validator with an `errors` property. */
export function validatorSource(): string {
  const exp = read("export.schema.json");
  const ajv = new Ajv2020({ schemas: [read("session.schema.json"), exp], code: { source: true, esm: true } });
  // Ajv's ESM output still requires its code point counter; strings are counted by code point, as Python's len() does (D36), without building an array.
  const code = standaloneCode(ajv, { validate: exp.$id }).replaceAll(UCS2, "((s) => { let n = 0; for (const _ of s) n++; return n; })");
  if (code.includes("require(")) throw new Error("the standalone validator still needs require(); inline the new runtime helper");
  return code;
}

export function exportValidator(): Plugin {
  return {
    name: "export-validator",
    resolveId: (id) => (id === ID ? `\0${ID}` : undefined),
    load: (id) => (id === `\0${ID}` ? validatorSource() : undefined),
  };
}
