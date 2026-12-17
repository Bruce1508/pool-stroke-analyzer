// Fails when any installed package (direct or transitive) has a GPL or AGPL licence or none at all (CLAUDE.md, D3).
import { readFileSync, existsSync } from "node:fs";
import { join } from "node:path";
import { isBanned } from "./licence-policy.mjs";

const root = new URL("..", import.meta.url).pathname;
const lock = JSON.parse(readFileSync(join(root, "package-lock.json"), "utf8"));
const problems = [];
const counts = {};
for (const path of Object.keys(lock.packages)) {
  if (!path) continue;
  const pkgFile = join(root, path, "package.json");
  if (!existsSync(pkgFile)) continue; // optional package for another platform
  const pkg = JSON.parse(readFileSync(pkgFile, "utf8"));
  const licence = typeof pkg.license === "string" ? pkg.license : pkg.license?.type;
  const name = `${pkg.name}@${pkg.version}`;
  if (!licence) problems.push(`${name}: no licence field`);
  else if (isBanned(licence)) problems.push(`${name}: ${licence}`);
  counts[licence ?? "none"] = (counts[licence ?? "none"] ?? 0) + 1;
}

console.log(Object.entries(counts).sort((a, b) => b[1] - a[1]).map(([l, n]) => `${n} ${l}`).join(", "));
if (problems.length) {
  console.error(`Licence policy violations:\n${problems.join("\n")}`);
  process.exit(1);
}
console.log("No GPL, AGPL or missing licences.");
