# Product requirements: strokelab

Owner: Bruce Vo. Status: Phase 1 of [ROADMAP.md](ROADMAP.md). Last updated: 2026-12-10.

## One line

A free, open-source tool that measures a pool player's stroke mechanics from a phone video. No sensor to buy. The video stays on the player's device.

## Problem

A player cannot see their own stroke while shooting. Lessons cost money and a coach is not at every practice. The tools that exist measure something else:

| Tool | Input | Measures | Gap |
|---|---|---|---|
| DigiCue Blue, QMD4 | Sensor on the cue | Cue path, speed, finish | Says the cue moved badly, not which body part caused it. Hardware to buy. |
| TrueCue | Apple Watch | Straightness, acceleration, pause, finish | Same gap. Needs a watch. |
| DrillRoom, PerformStars | Camera on the table | Balls: made or missed, position, speed | Does not look at the body. |

strokelab measures the body: elbow, forearm, head, timing. It answers "what does my arm do when I miss".

## Users

- **Primary: the self-coached amateur.** Plays in a league or at a pool hall, practices alone 1 to 3 times a week, owns a phone and can borrow or buy a tripod. Wants to fix one specific flaw.
- **Secondary: the coach.** Reviews student videos and wants a slow-motion clip with the arm drawn on and numbers to point at.
- **Not for (v1):** live match analysis, players who want shot planning, carom or snooker.

## Product principles

1. **Compare players to themselves.** Hits vs misses, this week vs last month. No universal "correct stroke". Different strokes work for different players.
2. **"Not measured" beats a wrong number.** If keypoints are too noisy, the metric is hidden with the reason.
3. **Every report ends with one thing to practice** and the drill to practice it with. A diagnosis with no next step is useless.
4. **Setup in under 2 minutes.** The app checks the camera position before the session, not after.
5. **Video stays on the device.** Pose runs in the browser (target, see [docs/DECISIONS.md](docs/DECISIONS.md) D8).
6. **Open.** Code under Apache-2.0. Methods and accuracy numbers are documented and reproducible.

## Core flow (v1)

1. Open a link on a phone or laptop.
2. **Setup check.** Place the phone. A 3-second preview returns pass, or one fix ("move 1 m back", "turn the camera 20 degrees left", "film at 60 fps or more").
3. Record a session of the straight-in drill ([docs/RECORDING.md](docs/RECORDING.md)), or upload a clip.
4. The app splits shots, labels hit or miss, and computes metrics.
5. **Report:** one sentence finding, a slow-motion hit next to a miss with the arm drawn on, a metric table with a status per metric.
6. History across sessions. Export CSV.

## Requirements

| ID | Requirement | Priority | Status |
|---|---|---|---|
| R1 | Setup check: fps, framing, side-view angle, keypoint jitter. Pass or one fix. | Must | Partly done: `check` command and the app's Analyze button run the checks and show pass or one fix. No live camera preview |
| R2 | Split a session into shots, practice strokes and final stroke | Must | Done, checked on 2 real clips |
| R3 | Metrics with a stability status from the reliability harness | Must | Metrics exist, all experimental |
| R4 | Hit/miss labels: manual with shortcuts, automatic for the straight-in drill | Must | Manual only, slow |
| R5 | Hits vs misses comparison with a sample-size warning | Must | Done (CLI and app) |
| R6 | Report: finding sentence, side-by-side clip, drill to practice | Must | Overlay video only |
| R7 | Local history and CSV export | Must | Done (SQLite) |
| R8 | Shareable report file for a coach | Should | Not started |
| R9 | Behind view: cue straightness from tape markers | Should | Not started |
| R10 | Opt-in donation of keypoints (no video) to an open dataset | Could | Not started |

## Out of scope for v1

Real-time feedback during the stroke. Ball and table tracking during games. Shot suggestions. User accounts and cloud storage. Native mobile apps. Carom and snooker.

## Success measures

- **Accuracy (gate for everything else):** thresholds in [docs/RELIABILITY.md](docs/RELIABILITY.md).
- **Personal (Phase 2):** after 100 or more labeled shots, Bruce finds at least one metric that separates his hits from misses, or documents that none does.
- **Usefulness (Phase 4 pilot, 10 to 20 players):** at least 1/3 upload a second session. At least half say the finding matched what they felt or what a coach told them.

## Risks

| Risk | Signal | Response |
|---|---|---|
| Markerless pose too noisy | Harness fails on good recordings | Colored tape on elbow, wrist and cue |
| Setup too much effort | Pilot users drop before the first report | Simplify R1, accept a front-angle mode |
| Wrong advice harms a stroke | Finding contradicts coach | Only show stable metrics. Phrase as observation, not instruction |
| Small market | Few pilot sign-ups | Keep it a portfolio and community project, not a business |

## Open questions

- Is the straight-in drill enough to label shots for players of every level?
- Which metric do coaches care about most? Ask one coach before Phase 3.
- Can a mid-range phone run browser pose on a 60 fps clip fast enough? Measure in Phase 3.
