---
name: stroke-implement
description: "Implement a feature, bug fix, refactor or code change; automatically use behavioral TDD and appropriate agents."
---
# stroke-implement

Classify risk, read affected contracts and skill rules. Use one TDD workflow: `mattpocock-skills:tdd` when listed, otherwise the steps below. Reproduce failure or write a failing behavior test when feasible. Delegate standard work to stroke-implementer; high-risk work to stroke-core-engineer. Verify RED is the expected failure, implement minimal GREEN, refactor with tests passing. Keep production code and test oracle independently justified. Run stroke-unslop, stroke-review and verify on final candidate; rerun after fixes. Do not self-approve or auto-merge.
