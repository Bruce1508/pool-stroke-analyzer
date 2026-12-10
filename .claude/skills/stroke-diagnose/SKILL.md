---
name: stroke-diagnose
description: "Investigate a crash, flaky test, inaccurate metric, pose jitter, regression, or unexplained runtime behavior."
---
# stroke-diagnose

Use Matt Pocock `diagnosing-bugs` when available, and P-Stack `how`/`why` for code/history questions. Reproduce first on a specific input and settings. Reduce to earliest divergence and compare intermediate artifacts across known-good and failing cases. Form ranked falsifiable hypotheses; change one variable at a time. Inspect logs, raw keypoints, timestamp mappings and derived signals as applicable. Verify root cause with a failing regression, not a guessed patch. If unreproducible, state blocker and next experiment. Route the fix through stroke-implement.
