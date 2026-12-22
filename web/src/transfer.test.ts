import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import Ajv2020 from "ajv/dist/2020.js";
import { describe, expect, it } from "vitest";
import { bundledDrills, findDrill } from "./drills";
import { addAttempt, finish, newSession, type Session } from "./scoring";
import { buildExport, invalidStored, limitError, MAX_IMPORT_ATTEMPTS, MAX_IMPORT_BYTES, MAX_INSTALL_IDS, mergeMeta, mergeSessions, parseImport, type Meta } from "./transfer";

const read = (name: string) => JSON.parse(readFileSync(fileURLToPath(new URL(`../../schemas/${name}`, import.meta.url)), "utf8"));
const validateExport = new Ajv2020({ allErrors: true }).addSchema(read("session.schema.json")).compile(read("export.schema.json"));

const T0 = new Date("2026-12-18T19:00:00.000Z");
const uuid = (n: number) => `00000000-0000-4000-8000-${String(n).padStart(12, "0")}`;
const META: Meta = { install_id: uuid(900), install_ids: [uuid(900)], stats_enabled: false };

function played(drillId: string, shots: (boolean | number)[], id = uuid(1), done = true): Session {
  const d = bundledDrills.find((x) => x.id === drillId)!;
  let s = newSession(d, T0, id);
  shots.forEach((shot, i) => {
    s = addAttempt(d, s, typeof shot === "number" ? { points: shot } : { made: shot }, new Date(T0.getTime() + 1000 * i));
  });
  return done ? finish(d, s, new Date(T0.getTime() + 60_000))! : s;
}

const SESSIONS = [
  played("straight-back", [true, false, true], uuid(1)),
  played("diagonal-stop-ladder", [true, true, false], uuid(2)),
  played("three-speeds-one-line", [2, 0, 1], uuid(3)),
  played("six-ball-runout", [true, true, false, true], uuid(4)),
];

const text = (o: unknown) => JSON.stringify(o);
/** The same session under a drill version the app lacks, so it is checked only by the schema and the drill-independent rules. */
const unknown = (s: Session): Session => ({ ...s, drill_version: 99 });
const fileOf = (sessions: Session[], meta = META) => text(buildExport(meta, sessions, T0));

describe("export", () => {
  it("writes the export object of schemas/export.schema.json", () => {
    const e = buildExport(META, SESSIONS, T0);
    expect(validateExport(e), JSON.stringify(validateExport.errors)).toBe(true);
    expect(e).toMatchObject({ schema_version: 1, exported_at: T0.toISOString(), install_id: META.install_id, stats_enabled: false });
  });
});

describe("import validation", () => {
  it("reads back what export wrote", async () => {
    const r = await parseImport(fileOf(SESSIONS));
    expect(r.ok && r.file.sessions).toEqual(SESSIONS);
  });

  const rejects: [string, RegExp, string | (() => string)][] = [
    ["not JSON", /not valid JSON/, "{\"schema_version\": 1, \"sessions\": ["],
    ["truncated file", /cut short/, () => fileOf(SESSIONS).slice(0, -40)],
    ["not an export", /required property/, text({ hello: 1 })],
    ["newer export version", /newer version/, () => text({ ...buildExport(META, SESSIONS, T0), schema_version: 2 })],
    ["newer session version", /newer version/, () => text({ ...buildExport(META, SESSIONS, T0), sessions: [{ ...SESSIONS[0], schema_version: 2 }] })],
    ["schema error inside a session", /\/sessions\/0\/id/, () => text({ ...buildExport(META, SESSIONS, T0), sessions: [{ ...SESSIONS[0], id: "x" }] })],
    ["duplicate session ids", /appears twice/, () => fileOf([SESSIONS[0]!, SESSIONS[0]!])],
    ["current install id missing from the list", /list of install ids/, () => fileOf(SESSIONS, { ...META, install_ids: [uuid(901)] })],
    ["a level that breaks the progression", /attempt 2 does not follow/, () => fileOf([{ ...SESSIONS[1]!, attempts: SESSIONS[1]!.attempts.map((a, i) => (i === 1 ? { ...a, level: 3 } : a)) }])],
    ["a run on a made_of_attempts drill", /attempt 1 does not follow/, () => fileOf([{ ...SESSIONS[0]!, attempts: [{ ...SESSIONS[0]!.attempts[0]!, run: 1 }, ...SESSIONS[0]!.attempts.slice(1)] }])],
    ["points above the v1 table", /points must be 0 to 4/, () => fileOf([{ ...SESSIONS[2]!, drill_version: 1, attempts: [{ t_ms: 0, made: true, points: 9 }] }])],
    ["points above the v2 maximum", /points cannot be earned/, () => fileOf([{ ...SESSIONS[2]!, attempts: [{ t_ms: 0, made: true, points: 9 }] }])],
    ["a score that does not follow from the attempts", /score does not follow/, () => fileOf([{ ...SESSIONS[0]!, score: 3 }])],
    ["more attempts than the drill allows", /attempt 21: session is complete/, () => fileOf([{ ...SESSIONS[0]!, attempts: Array.from({ length: 21 }, (_, i) => ({ t_ms: i, made: true })), score: 21 }])],
    ["a session with no attempts", /has no attempts/, () => fileOf([{ ...unknown(SESSIONS[0]!), attempts: [], score: undefined }])],
    ["an open session with a score", /open session has a score/, () => fileOf([{ ...played("straight-back", [true], uuid(9), false), score: 1 }])],
    ["a session that ends before it starts", /ends before it starts/, () => fileOf([{ ...SESSIONS[0]!, ended_at: "2026-12-18T18:00:00.000Z" }])],
    ["a day that does not exist", /not a real date/, () => fileOf([{ ...SESSIONS[0]!, started_at: "2026-02-30T19:00:00.000Z", ended_at: "2026-03-01T19:00:00.000Z" }])],
    ["an export time that does not exist", /not a real date/, () => text({ ...buildExport(META, SESSIONS, T0), exported_at: "2026-04-31T10:00:00Z" })],
    ["too many install ids", /too many install ids/, () => fileOf(SESSIONS, { ...META, install_ids: [META.install_id, ...Array.from({ length: MAX_INSTALL_IDS }, (_, i) => uuid(1000 + i))] })],
    ["a drill id longer than drills allow", /drill id is too long/, () => fileOf([{ ...unknown(SESSIONS[0]!), drill_id: "a".repeat(61) }])],
    ["more attempts in all than an import checks", /too many attempts/, () =>
      fileOf(Array.from({ length: MAX_IMPORT_ATTEMPTS / 1000 + 1 }, (_, i) => ({ ...unknown(SESSIONS[0]!), id: uuid(2000 + i), attempts: Array.from({ length: 1000 }, (_, t) => ({ t_ms: t, made: true })) })))],
  ];
  for (const [name, reason, make] of rejects) {
    it(`rejects ${name} and says why`, async () => {
      const r = await parseImport(typeof make === "string" ? make : make());
      expect(r.ok).toBe(false);
      expect(!r.ok && r.error).toMatch(reason);
    });
  }

  it("rejects a file over the size limit before reading it", async () => {
    const r = await parseImport(" ".repeat(MAX_IMPORT_BYTES + 1));
    expect(!r.ok && r.error).toMatch(/too large/);
  });

  it("counts a note by code point, as Python len() does (D36)", async () => {
    const withNote = (note: string) => fileOf([{ ...SESSIONS[0]!, attempts: SESSIONS[0]!.attempts.map((a, i) => (i ? a : { ...a, note })) }]);
    expect((await parseImport(withNote("\u{1F600}".repeat(200)))).ok).toBe(true);
    expect((await parseImport(withNote("\ud800" + "a".repeat(199)))).ok).toBe(true);
    const r = await parseImport(withNote("\u{1F600}".repeat(201)));
    expect(!r.ok && r.error).toMatch(/note must NOT have more than 200 characters/);
  });

  it("keeps a session of a drill this app lacks, unchecked against the drill", async () => {
    const other = { ...SESSIONS[0]!, id: uuid(7), drill_version: 99 };
    expect(findDrill(other.drill_id, 99)).toBeUndefined();
    const r = await parseImport(fileOf([other]));
    expect(r.ok && r.file.sessions).toEqual([other]);
  });
});

describe("limits", () => {
  it("names the limit an export over the import's attempt cap would hit", () => {
    const big = Array.from({ length: MAX_IMPORT_ATTEMPTS / 1000 + 1 }, (_, i) => ({ ...unknown(SESSIONS[0]!), id: uuid(3000 + i), attempts: Array.from({ length: 1000 }, (_, t) => ({ t_ms: t, made: true })) }));
    expect(limitError(buildExport(META, big, T0))).toMatch(/too many attempts/);
    expect(limitError(buildExport(META, SESSIONS, T0))).toBeUndefined();
  });
});

describe("install ids", () => {
  it("keeps every install id of both devices and takes the imported id", () => {
    const here: Meta = { install_id: uuid(1), install_ids: [uuid(1)], stats_enabled: false };
    const there: Meta = { install_id: uuid(2), install_ids: [uuid(3), uuid(2)], stats_enabled: false };
    expect(mergeMeta(here, there)).toEqual({ install_id: uuid(2), install_ids: [uuid(1), uuid(3), uuid(2)], stats_enabled: false });
    expect(mergeMeta(there, there)).toEqual(there);
  });

  it("lets a file turn statistics off but never on (D39)", () => {
    const on = (b: boolean, n: number): Meta => ({ install_id: uuid(n), install_ids: [uuid(n)], stats_enabled: b });
    expect(mergeMeta(on(false, 1), on(true, 2)).stats_enabled).toBe(false);
    expect(mergeMeta(on(true, 1), on(false, 2)).stats_enabled).toBe(false);
    expect(mergeMeta(on(true, 1), on(true, 2)).stats_enabled).toBe(true);
  });
});

describe("merge by session id", () => {
  it("adds new sessions, and importing the same file twice adds nothing", () => {
    const first = mergeSessions([], SESSIONS);
    expect(first.put).toHaveLength(4);
    expect(first.added).toBe(4);
    const again = mergeSessions(first.put, SESSIONS);
    expect(again).toMatchObject({ put: [], added: 0, updated: 0 });
  });

  it("keeps the copy that went further: finished over open, then more attempts, else the local one", () => {
    const open = played("straight-back", [true], uuid(5), false);
    const longer = played("straight-back", [true, true], uuid(5), false);
    const done = played("straight-back", [true], uuid(5));
    expect(mergeSessions([open], [done])).toMatchObject({ put: [done], updated: 1 });
    expect(mergeSessions([done], [longer])).toMatchObject({ put: [], updated: 0 });
    expect(mergeSessions([open], [longer])).toMatchObject({ put: [longer], updated: 1 });
    expect(mergeSessions([longer], [open])).toMatchObject({ put: [], updated: 0 });
    const sameLength = { ...open, attempts: [{ t_ms: 0, made: false }] };
    expect(mergeSessions([open], [sameLength])).toMatchObject({ put: [], updated: 0 });
  });

  it("closes a local open session before taking another open one, whatever the file order", () => {
    const openA = played("straight-back", [true], uuid(5), false);
    const doneA = played("straight-back", [true], uuid(5));
    const openB = played("three-ball-pattern", [true], uuid(6), false);
    for (const file of [[openB, doneA], [doneA, openB]]) {
      expect(mergeSessions([openA], file)).toMatchObject({ put: [doneA, openB], updated: 1, added: 1, skippedOpen: 0 });
    }
  });

  it("skips an open session when another session is open here", () => {
    const mine = played("straight-back", [true], uuid(5), false);
    const theirs = played("three-ball-pattern", [true], uuid(6), false);
    expect(mergeSessions([mine], [theirs])).toMatchObject({ put: [], added: 0, skippedOpen: 1 });
    expect(mergeSessions([], [theirs])).toMatchObject({ put: [theirs], added: 1, skippedOpen: 0 });
  });
});

describe("stored sessions checked again before use", () => {
  const drill = findDrill("diagonal-stop-ladder", 1)!;
  let s = newSession(drill, new Date("2026-12-20T10:00:00Z"), "00000000-0000-4000-8000-0000000000aa");
  for (const made of [true, false]) s = addAttempt(drill, s, { made }, new Date("2026-12-20T10:00:05Z"));
  const done = finish(drill, s, new Date("2026-12-20T10:01:00Z"))!;

  it("accepts sessions this app writes: a finished ladder, an open best run and a short made-or-missed session", () => {
    expect(invalidStored(done)).toBe(false);
    const runout = findDrill("six-ball-runout", 1)!;
    let open = newSession(runout, new Date("2026-12-20T10:00:00Z"), "00000000-0000-4000-8000-0000000000ab");
    for (const made of [true, true, false, true]) open = addAttempt(runout, open, { made }, new Date("2026-12-20T10:00:05Z"));
    expect(invalidStored(open)).toBe(false);
    const straight = findDrill("straight-back", 1)!;
    const short = finish(straight, addAttempt(straight, newSession(straight, new Date("2026-12-20T10:00:00Z"), "00000000-0000-4000-8000-0000000000ac"), { made: false }, new Date("2026-12-20T10:00:05Z")), new Date("2026-12-20T10:00:09Z"))!;
    expect(invalidStored(short)).toBe(false);
  });

  it("rejects a ladder session whose stored level the drill does not have or would not reach", () => {
    expect(invalidStored({ ...done, attempts: [{ ...done.attempts[0]!, level: 7 }, done.attempts[1]!] })).toBe(true);
    expect(invalidStored({ ...done, attempts: [done.attempts[0]!, { ...done.attempts[1]!, level: 3 }] })).toBe(true);
  });
});
