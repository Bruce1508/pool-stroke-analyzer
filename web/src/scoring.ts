/** Drill session records and their scores (docs/ARCHITECTURE.md Session record and Progressive drills). Pure: no storage, no clock. */
import type { Ball, Drill, Zone } from "./drills";

export interface Attempt { t_ms: number; made: boolean; points?: number; run?: number; level?: number; note?: string }

export interface Session {
  schema_version: 1;
  id: string;
  drill_id: string;
  drill_version: number;
  started_at: string;
  attempts: Attempt[];
  score?: number;
  ended_at?: string;
}

export type Shot = { made: boolean } | { points: number };

/** The session schema's limit on attempts; a run_until_miss session ends there. */
export const MAX_ATTEMPTS = 1000;

export function newSession(drill: Drill, now: Date, id: string): Session {
  return { schema_version: 1, id, drill_id: drill.id, drill_version: drill.version, started_at: now.toISOString(), attempts: [] };
}

export function maxPoints(drill: Drill): number {
  return Object.values(drill.scoring.points ?? {}).reduce((a, b) => a + b, 0);
}

/** The level the next attempt is shot at. */
export function currentLevel(drill: Drill, attempts: Attempt[]): number {
  const p = drill.progression!;
  const last = attempts.at(-1);
  if (!last) return p.start;
  const next = last.level! + (last.made ? p.up_on_make : -p.down_on_miss);
  return Math.min(Math.max(next, 1), drill.levels!.length);
}

/** The run the next attempt belongs to, and the balls already made in it. A run ends at a miss or when every target ball is down. Reads back only the current run, so a long session stays cheap to replay. */
export function currentRun(drill: Drill, attempts: Attempt[]): { run: number; made: number } {
  const last = attempts.at(-1);
  if (!last) return { run: 1, made: 0 };
  let made = 0;
  for (let i = attempts.length - 1; i >= 0 && attempts[i]!.run === last.run; i--) if (attempts[i]!.made) made += 1;
  return !last.made || made === drill.targets.length ? { run: last.run! + 1, made: 0 } : { run: last.run!, made };
}

export function isComplete(drill: Drill, attempts: Attempt[]): boolean {
  return attempts.length >= (drill.scoring.mode === "run_until_miss" ? MAX_ATTEMPTS : drill.attempts!);
}

export function addAttempt(drill: Drill, session: Session, shot: Shot, now: Date): Session {
  if (session.drill_id !== drill.id || session.drill_version !== drill.version) throw new Error("session belongs to another drill version");
  if (session.ended_at !== undefined || isComplete(drill, session.attempts)) throw new Error("session is complete");
  const mode = drill.scoring.mode;
  const t_ms = Math.max(0, now.getTime() - Date.parse(session.started_at));
  let attempt: Attempt;
  if (mode === "points") {
    if (!("points" in shot)) throw new Error("points drills take points");
    const p = shot.points;
    if (!Number.isInteger(p) || p < 0 || p > maxPoints(drill)) throw new Error(`points must be 0 to ${maxPoints(drill)}`);
    attempt = { t_ms, made: p > 0, points: p };
  } else {
    if (!("made" in shot)) throw new Error(`${mode} drills take made or missed`);
    attempt = { t_ms, made: shot.made };
    if (mode === "run_until_miss") attempt.run = currentRun(drill, session.attempts).run;
    if (mode === "progressive") attempt.level = currentLevel(drill, session.attempts);
  }
  return { ...session, attempts: [...session.attempts, attempt] };
}

export function undo(session: Session): Session {
  return { ...session, attempts: session.attempts.slice(0, -1) };
}

/** Undefined until the first attempt. */
export function score(drill: Drill, attempts: Attempt[]): number | undefined {
  if (!attempts.length) return undefined;
  switch (drill.scoring.mode) {
    case "made_of_attempts":
      return attempts.filter((a) => a.made).length;
    case "points":
      return attempts.reduce((sum, a) => sum + a.points!, 0);
    case "progressive":
      return currentLevel(drill, attempts);
    case "run_until_miss": {
      const made = new Map<number, number>();
      for (const a of attempts) made.set(a.run!, (made.get(a.run!) ?? 0) + (a.made ? 1 : 0));
      return Math.max(...made.values());
    }
  }
}

/** The highest score a session can reach, for scaling the trend. */
export function scoreMax(drill: Drill): number {
  switch (drill.scoring.mode) {
    case "made_of_attempts":
      return drill.attempts!;
    case "points":
      return maxPoints(drill) * drill.attempts!;
    case "progressive":
      return drill.levels!.length;
    case "run_until_miss":
      return drill.targets.length;
  }
}

export function scoreText(drill: Drill, session: Session): string {
  const s = score(drill, session.attempts);
  if (s === undefined) return "no attempts";
  switch (drill.scoring.mode) {
    case "made_of_attempts":
      return `${s} of ${session.attempts.length}`;
    case "points":
      return `${s} points`;
    case "progressive":
      return `level ${s}`;
    case "run_until_miss":
      return `best run ${s}`;
  }
}

/** The finished record, or null when no attempt was made: an empty session is not kept. */
export function finish(drill: Drill, session: Session, now: Date): Session | null {
  if (!session.attempts.length) return null;
  const ended = new Date(Math.max(now.getTime(), Date.parse(session.started_at)));
  return { ...session, score: score(drill, session.attempts), ended_at: ended.toISOString() };
}

/** The balls and zones a level plays: each level entry replaces the base entry with the same id. */
export function layout(drill: Drill, level: number | undefined): { balls: Ball[]; zones: Zone[] } {
  const lv = level === undefined ? undefined : drill.levels?.[level - 1];
  const merge = <T extends { id: string }>(base: T[], over: T[] = []) => base.map((b) => over.find((o) => o.id === b.id) ?? b);
  return { balls: merge(drill.balls, lv?.balls), zones: merge(drill.zones, lv?.zones) };
}
