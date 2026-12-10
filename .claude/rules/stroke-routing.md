# Automatic routing (always loaded)

For every engineering request classify intent and risk from the actual requested behavior, files and diff. Do not require slash commands. Invoke named skills with the Skill tool when available, using their actual listed names (plugins may be namespaced); otherwise read the local skill file. A missing upstream plugin is a disclosed fallback, not a reason to skip local gates. When Bruce runs `/pstack:poteto-mode`, it owns its playbook; do not run a second general orchestration loop. Local skills are project-specific gates, not competing orchestration.

| Intent | Required route |
|---|---|
| Read/explain only | Explore; no implementation or review gate |
| New or ambiguous behavior | stroke-design → stroke-plan → stroke-implement |
| Bug, wrong numbers, crash, flaky test | stroke-diagnose → stroke-implement |
| Refactor, cleanup | stroke-design if boundaries change → stroke-implement → stroke-unslop |
| Any source change | stroke-unslop → stroke-review → verify; fix findings and repeat |
| UI, CLI or user-visible behavior | stroke-verify-app, plus verify |
| Pose/signals/segment/metrics/config/calibration | stroke-verify-science + independent scientific audit |
| Unexpected failures, input handling, security | stroke-adversarial-test |
| PR, commit, release, merge request | stroke-ship; human controls merge |
| Repeated failure or correction | stroke-learn after fixing |

Reclassify once the diff is known; use highest applicable tier. Small documentation-only changes need factual and diff review, not a full scientific run. Do not ask for decisions that docs or experiments settle; ask Bruce about contradictory requirements, scientific definitions, privacy, heavy dependencies, GPU, or irreversible actions. Before final response report risk, skills actually used, checks/evidence, unresolved findings and verdict.
