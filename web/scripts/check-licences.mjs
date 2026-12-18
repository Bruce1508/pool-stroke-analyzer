// Checks every package in package-lock.json, installed or not (other platforms' optional binaries included), against D3.
import { readFileSync, existsSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import { isBanned } from "./licence-policy.mjs";

const root = fileURLToPath(new URL("..", import.meta.url));
const lock = JSON.parse(readFileSync(join(root, "package-lock.json"), "utf8"));
const problems = [];
const counts = {};
for (const [path, entry] of Object.entries(lock.packages)) {
  if (!path) continue;
  const pkgFile = join(root, path, "package.json");
  const pkg = existsSync(pkgFile) ? JSON.parse(readFileSync(pkgFile, "utf8")) : {};
  const fromPkg = typeof pkg.license === "string" ? pkg.license : pkg.license?.type;
  const licence = fromPkg ?? entry.license;
  const name = `${path.replace(/^.*node_modules\//, "")}@${entry.version}`;
  if (!licence) problems.push(`${name}: no licence field`);
  else if (isBanned(licence)) problems.push(`${name}: ${licence}`);
  counts[licence ?? "none"] = (counts[licence ?? "none"] ?? 0) + 1;
}

const total = Object.values(counts).reduce((a, b) => a + b, 0);
console.log(`${total} packages: ` + Object.entries(counts).sort((a, b) => b[1] - a[1]).map(([l, n]) => `${n} ${l}`).join(", "));
if (problems.length) {
  console.error(`Licence policy violations:\n${problems.join("\n")}`);
  process.exit(1);
}
console.log("No GPL, AGPL, UNLICENSED, SEE LICENSE IN or missing licences.");
