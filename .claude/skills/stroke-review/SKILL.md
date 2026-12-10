---
name: stroke-review
description: "Independently review any source diff or PR before completion or shipping; identify correctness, architecture, test integrity and anti-slop failures."
---
# stroke-review

Freeze candidate identity (SHA plus diff hash or commit); write the exact `git diff --binary HEAD` and list any untracked source files to a local ignored evidence directory; supply the readable diff path, acceptance criteria, changed files and expected contracts to reviewers. Do not give implementer conclusions as premises. Spawn stroke-correctness-reviewer and, when appropriate, stroke-architecture-reviewer, stroke-anti-slop-reviewer, stroke-test-auditor or stroke-security-reviewer. For core numerical changes add stroke-scientific-auditor. Use P-Stack `interrogate` as optional adversarial panel, not duplicate every review; Matt Pocock `code-review` may supply a complementary checklist. Reviewers return severity, location, mechanism, evidence/repro, proposed fix, uncertainty. Confirm findings against code or execution; do not discard plausible blockers just because reproduction unavailable. Fix P0/P1 and material contract/test issues; report lower-priority residuals. Independent re-review of final diff required. No reviewer self-approves merge.
