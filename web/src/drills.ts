/** The drills bundled into the app at build time from ../drills (D35: works offline, no API needed). */
export interface DrillSummary {
  id: string;
  version: number;
  title: string;
  level: "beginner" | "intermediate" | "advanced";
}

const LEVEL_ORDER: Record<DrillSummary["level"], number> = { beginner: 0, intermediate: 1, advanced: 2 };

export function sortDrills(drills: DrillSummary[]): DrillSummary[] {
  return [...drills].sort((a, b) => LEVEL_ORDER[a.level] - LEVEL_ORDER[b.level] || a.title.localeCompare(b.title));
}

const files = import.meta.glob<DrillSummary>("../../drills/*.json", { eager: true, import: "default" });

export const bundledDrills: DrillSummary[] = sortDrills(Object.values(files));
