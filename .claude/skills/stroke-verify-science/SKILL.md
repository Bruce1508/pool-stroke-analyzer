---
name: stroke-verify-science
description: "Verify pose estimation, signals, segmentation, metric formulas, calibration, timing, uncertainty or reliability changes on synthetic and real inputs."
---
# stroke-verify-science

Read docs/METRICS.md, RELIABILITY.md, ARCHITECTURE.md and verification/SCIENCE.md. When the change touches segmentation or kinematics, invoke `verify-segmentation`. Execute synthetic truth and real footage repeatability/accuracy protocols when implemented and data available. Compare baseline and candidate on identical inputs/config/environment using separate worktrees and cache identities; use independent labels, report per-shot errors and worst case. Validate shot matching before comparing metrics. Never alter thresholds, labels or baselines without owner approval; never conflate stability with accuracy. Escalate to stroke-scientific-auditor, provide evidence; mark unavailable ground truth or missing harness BLOCKED. Run actual scripts only if they exist; do not claim a placeholder is a test.
