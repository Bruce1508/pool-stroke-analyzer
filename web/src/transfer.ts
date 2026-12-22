/** Export and import of all sessions as one JSON file (PRD R15, D35, D39). Pure apart from loading the validator on first import. */
import { findDrill, type Drill } from "./drills";
import { addAttempt, newSession, score, type Attempt, type Session } from "./scoring";

export interface Meta { install_id: string; install_ids: string[]; stats_enabled: boolean }

export interface ExportFile extends Meta { schema_version: 1; exported_at: string; sessions: Session[] }

/** Large enough for years of daily sessions; a bigger file is refused before it is parsed. */
export const MAX_IMPORT_BYTES = 10 * 1024 * 1024;
export const TOO_LARGE = `The file is too large: the limit is ${MAX_IMPORT_BYTES / 1024 / 1024} MB.`;
/** Bounds the replay work of one import, which runs on the main thread. */
export const MAX_IMPORT_ATTEMPTS = 100_000;
/** A device holds a few install ids; a long list is not an export of this app. */
export const MAX_INSTALL_IDS = 1000;
/** The longest drill id schemas/drill.schema.json allows. */
const MAX_DRILL_ID = 60;

export function pickMeta({ install_id, install_ids, stats_enabled }: Meta): Meta {
  return { install_id, install_ids, stats_enabled };
}

export function buildExport(meta: Meta, sessions: Session[], now: Date): ExportFile {
  return { schema_version: 1, exported_at: now.toISOString(), ...pickMeta(meta), sessions };
}

export type ImportResult = { ok: true; file: ExportFile } | { ok: false; error: string };

let validator: Promise<(data: unknown) => string | undefined> | undefined;

/** The validator is compiled at build time (scripts/export-validator.ts) and loads only when a file is imported, so the app bundle stays small. */
function schemaCheck(): Promise<(data: unknown) => string | undefined> {
  validator ??= import("virtual:export-validator")
    .then(({ validate }) => (data: unknown) => {
      if (validate(data)) return undefined;
      const e = validate.errors![0]!;
      return `${e.instancePath || "the file"} ${e.message}`;
    })
    .catch((e) => {
      validator = undefined;
      throw e;
    });
  return validator;
}

const newer = (o: unknown) => {
  const v = (o as { schema_version?: unknown } | null)?.schema_version;
  return typeof v === "number" && v > 1;
};

/** The work limits of an import, also checked at export so the player learns before the file is needed. */
export function limitError(file: ExportFile): string | undefined {
  if (file.install_ids.length > MAX_INSTALL_IDS) return "it lists too many install ids";
  if (file.sessions.reduce((n, s) => n + s.attempts.length, 0) > MAX_IMPORT_ATTEMPTS) return `it holds too many attempts to check (the limit is ${MAX_IMPORT_ATTEMPTS})`;
  return undefined;
}

/** The schema's pattern admits 30 February; the reference checker does not (D36), so neither does import. */
function realTime(iso: string): boolean {
  const [y, m, d] = iso.slice(0, 10).split("-").map(Number) as [number, number, number];
  return d <= new Date(Date.UTC(y, m, 0)).getUTCDate() && Number.isFinite(Date.parse(iso));
}

/** Rules that hold for every session, whether or not the app has its drill. */
function sessionError(s: Session): string | undefined {
  if (s.drill_id.length > MAX_DRILL_ID) return "its drill id is too long";
  if (!s.attempts.length) return "it has no attempts";
  if (s.ended_at === undefined && s.score !== undefined) return "an open session has a score";
  if (![s.started_at, s.ended_at].every((t) => t === undefined || realTime(t))) return "a time in it is not a real date";
  if (s.ended_at !== undefined && Date.parse(s.ended_at) < Date.parse(s.started_at)) return "it ends before it starts";
  return undefined;
}

/** Validates a whole file; any error rejects all of it, so a failed import changes nothing. */
export async function parseImport(text: string): Promise<ImportResult> {
  if (text.length > MAX_IMPORT_BYTES) return { ok: false, error: TOO_LARGE };
  let data: unknown;
  try {
    data = JSON.parse(text);
  } catch {
    return { ok: false, error: "This is not a strokelab export: the file is not valid JSON, or it was cut short." };
  }
  const sessions = (data as { sessions?: unknown })?.sessions;
  if (newer(data) || (Array.isArray(sessions) && sessions.some(newer))) {
    return { ok: false, error: "This file was made by a newer version of strokelab. Update the app, then import it again." };
  }
  const schemaError = (await schemaCheck())(data);
  if (schemaError) return { ok: false, error: `This is not a valid strokelab export: ${schemaError}.` };
  const file = data as ExportFile;
  const invalid = (why: string): ImportResult => ({ ok: false, error: `This is not a valid strokelab export: ${why}.` });
  if (!realTime(file.exported_at)) return invalid("its export time is not a real date");
  if (!file.install_ids.includes(file.install_id)) return invalid("its install id is not in its list of install ids");
  const tooMuch = limitError(file);
  if (tooMuch) return invalid(tooMuch);
  const ids = new Set<string>();
  for (const s of file.sessions) {
    if (ids.has(s.id)) return invalid(`session ${s.id} appears twice`);
    ids.add(s.id);
    const broken = sessionError(s);
    if (broken) return invalid(`in session ${s.id}, ${broken}`);
    const drill = findDrill(s.drill_id, s.drill_version);
    const problem = drill && replayError(drill, s);
    if (problem) return { ok: false, error: `Session ${s.id} of ${s.drill_id} does not match its drill: ${problem}.` };
  }
  return { ok: true, file };
}

const same = (a: Attempt, b: Attempt) => a.made === b.made && a.points === b.points && a.run === b.run && a.level === b.level;

/** Plays the attempts again under the drill's rules (ARCHITECTURE.md Session scores) and reports the first difference. */
function replayError(drill: Drill, s: Session): string | undefined {
  let r: Session = { ...newSession(drill, new Date(s.started_at), s.id), started_at: s.started_at };
  for (const [i, a] of s.attempts.entries()) {
    try {
      const shot = drill.scoring.mode === "points" ? { points: a.points ?? -1 } : { made: a.made };
      r = addAttempt(drill, r, shot, new Date(Date.parse(s.started_at) + a.t_ms));
    } catch (e) {
      return `attempt ${i + 1}: ${e instanceof Error ? e.message : String(e)}`;
    }
    if (!same(a, r.attempts[i]!)) return `attempt ${i + 1} does not follow the drill's scoring`;
  }
  if (s.ended_at !== undefined && s.score !== score(drill, s.attempts)) return "the score does not follow from the attempts";
  return undefined;
}

/** An older app could import a then-unknown version without replaying it, so a stored session of a known version is played again before its score, points or levels are used. */
export function invalidStored(s: Session): boolean {
  const drill = findDrill(s.drill_id, s.drill_version);
  return drill !== undefined && Boolean(sessionError(s) || replayError(drill, s));
}

export interface Merge { put: Session[]; added: number; updated: number; unchanged: number; skippedOpen: number; conflicts: number }

const finished = (s: Session) => s.ended_at !== undefined;
/** A finished copy beats an open one; otherwise the copy with more attempts; a tie keeps the local copy. */
const further = (a: Session, b: Session) => (finished(a) !== finished(b) ? finished(a) : a.attempts.length > b.attempts.length);

/** The sessions to write. At most one session stays open: an incoming open session is skipped while another is open here. */
export function mergeSessions(local: Session[], incoming: Session[]): Merge {
  // Finished copies first, so a local open session they close frees the slot whatever the file order.
  incoming = [...incoming.filter(finished), ...incoming.filter((s) => !finished(s))];
  const byId = new Map(local.map((s) => [s.id, s]));
  let openId = local.find((s) => !finished(s))?.id;
  const out: Merge = { put: [], added: 0, updated: 0, unchanged: 0, skippedOpen: 0, conflicts: 0 };
  for (const s of incoming) {
    const mine = byId.get(s.id);
    if (mine && (mine.drill_id !== s.drill_id || mine.drill_version !== s.drill_version)) {
      out.conflicts += 1;
      continue;
    }
    if (mine && !further(s, mine)) {
      out.unchanged += 1;
      continue;
    }
    if (!finished(s) && openId !== undefined && openId !== s.id) {
      out.skippedOpen += 1;
      continue;
    }
    if (finished(s) && openId === s.id) openId = undefined;
    if (!finished(s)) openId = s.id;
    out.put.push(s);
    byId.set(s.id, s);
    if (mine) out.updated += 1;
    else out.added += 1;
  }
  return out;
}

/** The install ids of both devices are kept, so "delete my data" (D35) can reach every row either has sent. A file can turn statistics off, never on (D39). */
export function mergeMeta(local: Meta, imported: Meta): Meta {
  const install_ids = [...new Set([...local.install_ids, ...imported.install_ids])];
  // ponytail: no device sends statistics before A2-3, so the imported id always wins; A2-3 keeps the local id once this device has sent.
  return { install_id: imported.install_id, install_ids, stats_enabled: local.stats_enabled && imported.stats_enabled };
}
