/** The drills bundled into the app at build time from ../drills (D35: works offline, no API needed). Shape: schemas/drill.schema.json. */
export interface Ball { id: string; x: number; y: number; frozen_to?: string }
export interface Zone { id: string; x0: number; y0: number; x1: number; y1: number }
export interface Level { label: string; balls?: Ball[]; zones?: Zone[] }

export interface Drill {
  schema_version: 1 | 2;
  id: string;
  version: number;
  title: string;
  level: "beginner" | "intermediate" | "advanced";
  tables: number[];
  zones: Zone[];
  balls: Ball[];
  cue_ball: string;
  targets: { ball: string; pocket?: string; zone?: string }[];
  cue_targets?: string[];
  order: "any" | string[];
  reset: "each_attempt" | "each_run" | "never";
  attempts?: number;
  scoring: {
    mode: "made_of_attempts" | "points" | "run_until_miss" | "progressive";
    points?: Record<string, number>;
    outcomes?: string[][];
    rotate_cue_targets?: true;
  };
  levels?: Level[];
  progression?: { start: number; up_on_make: number; down_on_miss: number };
  instructions: string;
  author: string;
  source: string;
  licence: "CC-BY-4.0" | "CC0-1.0";
}

export type DrillSummary = Pick<Drill, "id" | "version" | "title" | "level">;

const LEVEL_ORDER: Record<Drill["level"], number> = { beginner: 0, intermediate: 1, advanced: 2 };

export function sortDrills<T extends DrillSummary>(drills: T[]): T[] {
  return [...drills].sort((a, b) => LEVEL_ORDER[a.level] - LEVEL_ORDER[b.level] || a.title.localeCompare(b.title));
}

const current = import.meta.glob<Drill>("../../drills/*.json", { eager: true, import: "default" });
const archived = import.meta.glob<Drill>("../../drills/archive/*.json", { eager: true, import: "default" });

export const bundledDrills: Drill[] = sortDrills(Object.values(current));
/** Current and archived versions, so a session of an older version can still be drawn and scored. */
export const allDrills: Drill[] = [...bundledDrills, ...Object.values(archived)];

export function findDrill(id: string, version: number): Drill | undefined {
  return allDrills.find((d) => d.id === id && d.version === version);
}

/** The version of a drill this app offers for new sessions. */
export function bundledDrill(id: string): Drill | undefined {
  return bundledDrills.find((d) => d.id === id);
}
