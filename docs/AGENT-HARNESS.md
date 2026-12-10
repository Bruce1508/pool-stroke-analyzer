# StrokeLab Agent Harness v1 — setup

This branch integrates the additive harness directly into the repository. No ZIP installer is needed. The existing product code and canonical product/science documents are unchanged. Review the PR before merging; the harness is a starter kit, not proof of correctness.

## 1. Local setup

From the repository root, check out the reviewed harness branch or merge it after review. Use Python 3.10+, Git, current Claude Code, and the existing project dependencies. Inspect `CLAUDE.md`, `.claude/settings.json`, and the routing hook before trusting execution. Git push is denied in Claude Bash as a conservative local guard, not a security boundary; owner pushes from their own terminal. No PR/merge credentials should be granted to agents. Existing personal settings may override project configuration.

## 2. Upstream plugins (one-time setup)

In shell: `claude plugin install mattpocock-skills@claude-plugins-official`.
In Claude Code: `/plugin marketplace add cursor/plugins`, `/plugin install pstack@cursor-plugins`.
Restart/reload per Claude Code instructions. Run `/pstack:setup-pstack` and the Matt Pocock setup skill (find exact namespaced name in slash menu). Choose existing GitHub issues, docs/BACKLOG.md and docs/DECISIONS.md, not a duplicate documentation hierarchy. P-Stack's setup writes its own role mapping; configure Opus high as lead, Sonnet high implementation, independent Opus high/xhigh review, Fable xhigh critical audit if available. Inspect plugin permissions/updates. Custom agents have their own role frontmatter; upstream delegation may use its own model settings. Do not install duplicate copies through skills.sh and the plugin. See verification/SOURCES.md.

## 3. Launch and prove activation

`claude --model opus --effort high` from repo root. Do not set a global effort environment override. Check `/doctor`, `/agents`, `/hooks`, `/context` and actual skills list. Run verification/ACTIVATION-EVALS.md; a natural-language request should route automatically, not require a slash command. Descriptions and hook context improve routing but cannot guarantee compliance. Canonical local `verify` also participates in native precommit instructions on supported Claude Code versions; use v2.1.286+ for that behavior. Review actual role models; Fable availability is account/provider dependent.

## 4. Runtime verification

Install project requirements in a venv as README specifies. Run `python3 verification/check.py`. Review local `.stroke-evidence/` JSON/logs. For browser interaction use Claude Chrome or install Microsoft Playwright MCP following its official repository; grant only localhost access and no private data outside authorized local environment. Keep approved local clips in data/ and never commit them. Follow FEATURES.md and SCIENCE.md. An opt-in `verification/live_app.py` runs the actual upload, analysis, overlay and save journey using a locally approved labeled clip; see FEATURES.md for the command. Its selectors and execution have not yet been validated against the real checkout. Build the real-clip perturbation/accuracy runner and additional journeys next. No real data means scientific status is BLOCKED.

## 5. Enforce GitHub policy

Enable a GitHub ruleset or branch protection for main: require PRs, require `strokelab-baseline`, require current checks, prevent force push/deletion and restrict bypass. If you have a genuinely independent human collaborator require their review and dismiss stale approvals. A solo owner cannot approve their own PR as an independent GitHub reviewer; use owner-controlled merge credentials and manually inspect evidence, or add an independent reviewer. CI only checks baseline here; do not call it a scientific or browser gate. Once real datasets and a trusted runner exist, add separate required runtime/scientific checks. Protect workflow and verification changes with independent review. Never use `pull_request_target` to execute untrusted PR code with secrets. Pin action revisions and lock dependencies after confirming your supported environment; supplied workflow uses standard major-version tags and Python 3.11, not a reproducibility lock.

## 6. What is complete

Local routing, role definitions, skills, verification policy, feature/science protocols, a runnable baseline, initial CI, and a PR template. Not included: installed plugins, actual Claude activation evaluation, validated browser E2E coverage (one initial driver is provided), real footage/ground truth, scientific runner, GitHub branch configuration, or executed project tests. Verify these in the real checkout before trusting the harness. All human approvals remain in force.

The standalone ZIP's installer and installation fragments are not duplicated here: their effective contents are integrated into `CLAUDE.md`, `.gitignore`, `.claude/settings.json` and the overlay paths. This guide replaces the archive-specific README.
