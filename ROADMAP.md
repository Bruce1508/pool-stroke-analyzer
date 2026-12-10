# Roadmap

Current phase: **Phase 1**. Next tasks: [docs/BACKLOG.md](docs/BACKLOG.md). Task status: [GitHub milestones](https://github.com/Bruce1508/pool-stroke-analyzer/milestones), one per phase.

Dates assume part-time work (school plus a part-time job). A phase ends when its exit check passes, not when its date passes.

## Phase 0: Foundation (week of 2026-12-08)

- [x] Pipeline v0: pose, segmentation, metrics, overlay, SQLite, Streamlit app
- [x] Two real clips analyzed. Findings in README Limitations.
- [x] Apache-2.0 LICENSE, PRD, roadmap, docs
- [ ] Bruce records clips to [docs/RECORDING.md](docs/RECORDING.md): one 5 s still clip and one 30-shot straight-in session, side view, 240 fps

**Exit check:** `python -m strokelab jitter` on the still clip reports elbow and wrist jitter at or under 1.5% L.

## Phase 1: Measure correctly (to 2026-12-31)

Build the reliability harness first, then use it to judge every change.

- Keypoint cache so analysis reruns without pose inference
- Reliability harness ([docs/RELIABILITY.md](docs/RELIABILITY.md))
- Jitter reduction: One Euro filter, heavy model, tracked crop, second pose backend
- Contact from cue ball motion instead of peak wrist speed
- "Not measured" gating per metric
- Setup check command (PRD R1)

**Exit check:** on the 240 fps session, every metric marked stable in [docs/METRICS.md](docs/METRICS.md) meets the harness thresholds. At least contact time, elbow drop and pause are stable.

## Phase 2: Self-use and calibration (January 2027)

- Automatic hit/miss for the straight-in drill (cue ball return near the tip)
- Fast manual labeling in the app (keyboard shortcuts)
- Calibration command: proposes thresholds from labeled shots, prints confidence
- Bruce records 100 or more labeled shots over at least 4 sessions

**Exit check:** a written result in `reports/phase2.md`: which metrics separate hits from misses, with sample sizes and effect sizes, or a statement that none do.

## Phase 3: Web app (February 2027)

- Next.js app, MediaPipe pose in the browser (`@mediapipe/tasks-vision`, VIDEO mode, in a Web Worker)
- Analysis ported to TypeScript with parity tests against the Python version on the same keypoint CSV
- Setup check screen, session report screen, history in IndexedDB
- Deployed as a static site. No server receives video.

**Exit check:** someone who has never seen the project goes from the link to a report in 5 minutes without help.

## Phase 4: Community pilot (March 2027)

- Recruit 10 to 20 players from r/billiards and AZBilliards forums
- Ask one coach to review reports
- Collect feedback in GitHub Discussions

**Exit check:** at least 1/3 of pilot users upload a second session.

## Phase 5: Expand (after the pilot)

Pick by pilot results, not in advance: behind-view cue straightness, coach report export, opt-in keypoint dataset, more drills.

## Stop rules

Decided now so they are not argued away later.

- **Phase 1 fails on good recordings:** markerless pose is not precise enough. Switch to colored tape markers before building anything else.
- **Phase 2 finds no metric linked to hits:** publish that result. Do not start Phase 3 with a promise to "help you play better".
- **Phase 4 return rate under 1/3:** fix the report content first. Do not add features.
