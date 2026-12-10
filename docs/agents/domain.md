# Domain Docs

How the engineering skills should consume this repo's domain documentation when exploring the codebase. Single-context repo.

## Before exploring, read these

- **`GLOSSARY.md`** at the repo root, if it exists. The `/domain-modeling` skill creates it lazily when a term gets resolved. Do not flag its absence.
- **`docs/DECISIONS.md`**: this repo's decision log (entries D1, D2, ...). Read the entries that touch the area you work in. There is no `docs/adr/`; do not create one.
- **`docs/METRICS.md`**: authoritative metric definitions, units and status. **`docs/ARCHITECTURE.md`**: module boundaries and data contracts.

## Recording a decision

Append the next `## Dn. Title (proposed, YYYY-MM-DD)` entry to `docs/DECISIONS.md`, in the style of the existing entries. Bruce changes `proposed` to `accepted`. Metric definitions, thresholds and calibration need his approval first (`.claude/rules/stroke-science.md`).

## Use the glossary's vocabulary

When your output names a domain concept (in an issue title, a refactor proposal, a hypothesis, a test name), use the term as `GLOSSARY.md` or `docs/METRICS.md` defines it: L (upper-arm length), contact (an estimate, not an observed impact), shot, practice stroke, final stroke.

## Flag decision conflicts

If your output contradicts an entry in `docs/DECISIONS.md`, say so explicitly rather than silently overriding:

> _Contradicts D7 (contact = centre of the near-peak speed plateau), but worth reopening because..._
