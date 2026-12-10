---
name: stroke-unslop
description: "Review or simplify code for AI slop, unnecessary abstractions, dead code, duplication, hidden failures or excessive complexity after implementation."
---
# stroke-unslop

Run stroke-anti-slop-reviewer against actual diff and callers. Prefer removal of unused code, avoid broad cleanup. Check abstractions, fallback handling, comments, dependencies and tests against concrete needs. Do not invoke P-Stack unslop as a substitute for code review: it primarily edits prose; use its engineering principles and this project review instead. Implement only justified findings with behavior-preserving tests. Reverify and record unresolved tradeoffs.
