---
name: verify
description: "Verify any source change against real execution before completion or commit; collect fresh evidence and invoke relevant app/science checks."
---
# verify

This is the canonical local verify skill (also used by Claude Code pre-commit instructions on supported versions). Run `python3 verification/check.py` for deterministic baseline. Read output, retain run ID, report status and scope. Run stroke-verify-app for behavior/CLI/UI changes; stroke-verify-science for measurement paths; stroke-adversarial-test for risky input changes. Use real tools and fresh artifacts, not proxies or old results. Delegate log collection but keep judgments with qualified reviewers. Validate candidate identity after execution. A passing baseline alone is not full verification; report missing required checks as BLOCKED. On new failure diagnose/fix, then re-run and re-review. Read verification/README.md and relevant feature map.
