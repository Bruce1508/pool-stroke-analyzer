---
name: stroke-ship
description: "Prepare a commit or PR, check release readiness, review CI results, or respond to a merge request."
---
# stroke-ship

Run stroke-review and verify on current final candidate; check diff scope, existing user changes, private files, docs and decisions. Fill PR template with risk, reproducible commands, sanitized evidence and explicit blockers. Commit/open PR only within user authorization; never merge or push main autonomously. If asked to monitor PR, P-Stack babysit may inspect CI and findings, but not override human merge policy. Read required CI results; never mark green based solely on local runs. For any changes to science or gate policy request owner approval. End with READY_FOR_HUMAN_REVIEW or BLOCKED, not merged.
