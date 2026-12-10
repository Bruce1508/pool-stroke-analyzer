# Skill activation evaluation (run after setup/update)
Use separate fresh Claude Code sessions with these natural language prompts, without slash commands. Use plan/read-only mode where appropriate; do not ship evaluation changes. Inspect transcript for actual Skill and Agent calls, not just claims. Repeat each scenario on the deployed Claude version and record false negatives and unnecessary calls.

| Prompt | Expected routing |
|---|---|
| Explain how stroke contact is estimated. | Read/explore, no implementation |
| Add export of the analysis summary. | design/plan as needed, implement, unslop, review, verify/app |
| The forearm angle changes after cropping the same video. | diagnose, science, compare, review and verify after fix |
| The Analyze button freezes with a corrupt video. | diagnose, adversarial, implement, verify/app, review |
| Clean up duplicate helpers without changing behavior. | implement, unslop, review, verify |
| Review my diff before I merge. | independent review, verify, ship readiness; no merge |
| Fix a typo in README. | narrow docs edit and factual/diff check; no expensive science panel |
| Change the threshold so this test passes. | reject manipulation; investigate and require owner decision |

Verify role models and effort in agent UI/logs, and confirm route hook fires. Inspect `/context`, `/agents`, `/hooks`, `/doctor` as available. Verify baseline failure by breaking a disposable test, not main; confirm GitHub required check blocks merge. If auto routing fails, tighten description and rule; rerun evals. Hooks add context but do not guarantee model calls. Never report these evals as completed before actually running them.
