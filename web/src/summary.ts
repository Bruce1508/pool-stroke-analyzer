/** What a finished or open session means to the player: the score with its denominator, how long it ran, and each attempt in order. Derived from stored fields only (D38 scores unchanged). */
import { findDrill, type Drill } from "./drills";
import { maxPoints, score, scoreMax, scoreText, type Attempt, type Session } from "./scoring";
import { invalidStored } from "./transfer";

export const MODE_NAME: Record<Drill["scoring"]["mode"], string> = {
  made_of_attempts: "made or missed",
  points: "score points",
  progressive: "climb levels",
  run_until_miss: "longest run",
};

/** What each attempt mark shows, for screen readers. */
export const MARKS_NAME: Record<Drill["scoring"]["mode"], string> = {
  made_of_attempts: "Attempts in order, made or missed",
  points: "Points of each attempt, in order",
  progressive: "Level of each attempt, in order",
  run_until_miss: "Attempts in order, made or missed",
};

/** A finished session this app can replay and rank: its drill version is known and its points match the drill. */
export function countable(s: Session): boolean {
  return s.ended_at !== undefined && !invalidStored(s) && findDrill(s.drill_id, s.drill_version) !== undefined;
}

export interface Summary {
  /** Equal to `scoreText`, so stored progress reads the same everywhere. */
  headline: string;
  detail: string;
  /** Ended before the drill's attempt count. A best-run drill has none, so it is never short. */
  short: boolean;
  marks: { made: boolean; label: string }[];
  /** Made share or points share, 0 to 1; undefined where the drill has no per-attempt maximum (ladder, best run). */
  rate?: number;
}

/** The best finished session of one drill version by its raw score (D38); the earliest started wins a tie, whatever the list order. */
export function bestOf(drill: Drill, list: Session[]): Session | undefined {
  const ordered = [...list].sort((a, b) => Date.parse(a.started_at) - Date.parse(b.started_at));
  return ordered.reduce<Session | undefined>((top, s) => (top && score(drill, top.attempts)! >= score(drill, s.attempts)! ? top : s), undefined);
}

/**
 * One value from 0 to 1 per session for the progress line. Made or points drills use the share of what that session's attempts could earn,
 * so a longer session with a higher count but a lower share does not draw a rise; ladders and best runs use the score against the drill's maximum.
 */
export function trendShares(drill: Drill, list: Session[]): number[] {
  // ponytail: a drill whose best is unbounded or 0 (cue-only run, all-zero table) scales to its best session instead.
  const max = Math.max(scoreMax(drill), ...list.map((s) => score(drill, s.attempts)!), 1);
  return list.map((s) => summarize(drill, s).rate ?? score(drill, s.attempts)! / max);
}

const madeOrMissed = (x: Attempt) => ({ made: x.made, label: x.made ? "made" : "missed" });

export function summarize(drill: Drill, session: Session): Summary {
  const a = session.attempts;
  const n = a.length;
  const length = drill.attempts ? `${n} of ${drill.attempts} attempts` : `${n} attempts`;
  const short = drill.attempts !== undefined && n < drill.attempts;
  const headline = scoreText(drill, session);
  switch (drill.scoring.mode) {
    case "made_of_attempts": {
      const made = a.filter((x) => x.made).length;
      const rate = n ? made / n : 0;
      return { headline, short, rate, detail: `${Math.round(100 * rate)}% made · ${length}`, marks: a.map(madeOrMissed) };
    }
    case "points": {
      const possible = a.reduce((sum, _, i) => sum + maxPoints(drill, i), 0);
      const got = a.reduce((sum, x) => sum + x.points!, 0);
      return { headline, short, rate: possible ? got / possible : 0, detail: `of ${possible} possible · ${length}`, marks: a.map((x) => ({ made: x.made, label: String(x.points) })) };
    }
    case "progressive":
      return { headline, short, detail: `started at level ${drill.progression!.start} · ${length}`, marks: a.map((x) => ({ made: x.made, label: `L${x.level}` })) };
    case "run_until_miss": {
      const runs = a.at(-1)?.run ?? 0;
      return { headline, short, detail: `${runs} ${runs === 1 ? "run" : "runs"} · ${length} · ${drill.targets.length} balls a rack`, marks: a.map(madeOrMissed) };
    }
  }
}

/** A session start as the player reads it, in their own locale. */
export const when = (iso: string) => new Date(iso).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" });

export interface LevelCount { level: number; label: string; made: number; attempts: number }

/** Makes and attempts at each level of a ladder drill version across the given sessions, highest level first; a level never shot at counts zero. Read from each stored attempt's level. */
export function levelCounts(drill: Drill, list: Session[]): LevelCount[] {
  const rows = drill.levels!.map((l, i) => ({ level: i + 1, label: l.label, made: 0, attempts: 0 }));
  for (const a of list.flatMap((s) => s.attempts)) {
    const row = rows[a.level! - 1]!;
    row.attempts += 1;
    if (a.made) row.made += 1;
  }
  return rows.reverse();
}
