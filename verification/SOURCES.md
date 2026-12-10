# Design provenance (reviewed 2026-12-10)
Primary documentation consulted:
- StrokeLab public repository: https://github.com/Bruce1508/pool-stroke-analyzer (CLAUDE.md, README, pyproject, requirements, app.py, cli.py, ARCHITECTURE.md, METRICS.md, RELIABILITY.md). Existing docs are canonical; current demo creates two synthetic shots; real clips are excluded from Git.
- Anthropic skills: https://code.claude.com/docs/en/skills — discovery via description; automatic invocation is allowed unless disabled; canonical local verify can receive precommit instruction on supported versions.
- Anthropic subagents: https://code.claude.com/docs/en/sub-agents — model/effort, tools, delegation and isolation caveats.
- Anthropic hooks: https://code.claude.com/docs/en/hooks — UserPromptSubmit injects context, not guaranteed action; use permissions and CI for enforcement.
- Anthropic memory/rules: https://code.claude.com/docs/en/memory ; settings: https://code.claude.com/docs/en/settings .
- Agent Skills spec: https://agentskills.io/specification — name and description, concise procedures, supporting files.
- Matt Pocock: https://github.com/mattpocock/skills — composable discovery, behavior-first TDD, diagnosis and design; install upstream rather than copy.
- P-Stack: https://github.com/cursor/plugins/blob/main/pstack/README.md ; setup: https://github.com/cursor/plugins/blob/main/pstack/docs/guide/01-setup.md — playbook, adversarial review, evidence, structural guardrails. `unslop` primarily edits prose; custom code-slop reviewer is separate. Use plugin-prefixed commands in Claude Code.
- Browser: https://github.com/microsoft/playwright-mcp ; https://code.claude.com/docs/en/chrome .
- Branch protections: https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches .

Project-specific files are original instructions inspired by these sources, not verbatim upstream copies. Recheck upstream versions before enabling automatic updates; use actual installed skill names. The original harness was written without a checkout or app run; the 2026-12-10 audit later ran the app, a real clip and activation evals (see docs/AGENT-HARNESS.md).
