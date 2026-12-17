# Product requirements: strokelab

Owner: Bruce Vo. Status: Track B is in Phase 1 of [ROADMAP.md](ROADMAP.md); Track A is planned (D35). Last updated: 2026-12-14.

## One line

A free, open-source practice platform for pool players. Track A: an open drill library, drill sessions scored on the phone, and progress over time. Track B: stroke mechanics measured from a phone video, shown only when the measurement is proven. No sensor to buy, no subscription. Video stays on the player's device.

## Problem

A player cannot see their own stroke while shooting. Lessons cost money and a coach is not at every practice. The tools that exist measure something else:

| Tool | Input | Measures | Gap |
|---|---|---|---|
| DigiCue Blue, QMD4 | Sensor on the cue | Cue path, speed, finish | Says the cue moved badly, not which body part caused it. Hardware to buy. |
| TrueCue | Apple Watch | Straightness, acceleration, pause, finish | Same gap. Needs a watch. |
| DrillRoom, PerformStars | Camera on the table | Balls: made or missed, position, speed | Does not look at the body. |
| WPB, Cueist, DrillRoom | Phone app | Drill libraries, scoring, progress | Paid: yearly plans of $59.99 (WPB) and $95.90 (Cueist) on the US App Store in December 2026; DrillRoom Pro was $39.99 a year in 2021 (D35). Each app owns its drills. |

strokelab gives the drill routine and progress record away as open source (Track A), and adds what none of them measures: the body, elbow, forearm, head and timing (Track B). It answers "what does my arm do when I miss".

## Users

- **Primary: the self-coached amateur.** Plays in a league or at a pool hall, practices alone 1 to 3 times a week, owns a phone and can borrow or buy a tripod. Wants a practice routine, a record of progress, and to fix one specific flaw.
- **Secondary: the coach.** Reviews student videos and wants a slow-motion clip with the arm drawn on and numbers to point at.
- **Not for (v1):** live match analysis, players who want shot planning, carom or snooker.

## Product principles

1. **Compare players to themselves.** Hits vs misses, this week vs last month. No universal "correct stroke". Different strokes work for different players.
2. **"Not measured" beats a wrong number.** If keypoints are too noisy, the metric is hidden with the reason.
3. **Every report ends with one thing to practice** and the drill to practice it with. A diagnosis with no next step is useless.
4. **Setup in under 2 minutes.** The app checks the camera position before the session, not after.
5. **Video stays on the device.** Pose runs in the browser (target, see [docs/DECISIONS.md](docs/DECISIONS.md) D8).
6. **Open.** Code under Apache-2.0. Methods and accuracy numbers are documented and reproducible.
7. **Open drills, no paywall.** Every drill, score and progress view is free. Drills are original or carry a permissive licence, and each names its author and source (D35).
8. **Science gate.** A stroke metric reaches users only when it is `stable` in [docs/METRICS.md](docs/METRICS.md). The practice platform never waits on that gate and never shows an unproven metric as advice.

## Core flow, Track A (practice platform v1)

1. Open a link on a phone; optionally add it to the Home Screen so it works offline and keeps its data.
2. Pick a drill from the library (diagram, rules, scoring).
3. Shoot the drill and tap made or missed per attempt, or enter the score at the end.
4. See the session score, the trend for that drill, and a suggestion of the next drill.
5. Export all sessions as a file, and import them on another device. No account.

## Core flow, Track B (stroke analysis, after the science gate)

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
| R11 | Drill format: versioned JSON with a JSON Schema; table size, ball positions, targets, attempts and scoring rule; author, source and licence per drill | Must (Track A) | Not started |
| R12 | Drill library: at least 10 original drills from beginner to advanced, served by the API and bundled for offline use | Must (Track A) | Not started |
| R13 | Drill session: tap made or missed per attempt, or enter a score; works offline | Must (Track A) | Not started |
| R14 | Progress: score history and trend per drill, best and recent sessions | Must (Track A) | Not started |
| R15 | Device storage that survives: persistent-storage request, Home Screen prompt, export and import of all sessions as JSON | Must (Track A) | Not started |
| R16 | Drill contributions by pull request, validated in CI against the schema and the licence fields | Should (Track A) | Not started |
| R17 | Opt-in pseudonymous session statistics: off by default; exactly `install_id`, `drill_id`, `drill_version`, ISO `week`, `attempts`, `made` and `score` (exactly one of the last two set; `attempts` absent for `run_until_miss`); delete on request for every install id the app has held (D35) | Should (Track A) | Not started |

## Out of scope for v1

Real-time feedback during the stroke. Ball and table tracking during games. Shot suggestions. User accounts and cloud sync of sessions (revisit when users ask, D35). Any upload of video. Leagues, tournaments and ratings. Native mobile apps. Carom and snooker.

## Success measures

- **Accuracy (gate for everything else):** thresholds in [docs/RELIABILITY.md](docs/RELIABILITY.md).
- **Personal (Phase 2):** after 100 or more labeled shots, Bruce finds at least one metric that separates his hits from misses, or documents that none does.
- **Practice (Track A):** players come back. Among players who turn on statistics (R17), at least 1/3 log a drill session in a second week; a short survey in the pilot covers players who do not.
- **Usefulness (Phase 4 pilot, 10 to 20 players):** at least 1/3 record a second session. At least half say the finding matched what they felt or what a coach told them.

## Risks

| Risk | Signal | Response |
|---|---|---|
| Markerless pose too noisy | Harness fails on good recordings | Colored tape on elbow, wrist and cue |
| Setup too much effort | Pilot users drop before the first report | Simplify R1, accept a front-angle mode |
| Wrong advice harms a stroke | Finding contradicts coach | Only show stable metrics. Phrase as observation, not instruction |
| Small market | Few pilot sign-ups | Keep it a portfolio and community project, not a business |
| Sessions lost on iPhone | Safari can delete site data after 7 days of Safari use without visiting the site, unless the app is on the Home Screen (reported, not guaranteed) | Persistent-storage request, Home Screen install, export and import (R15) |
| Copied drill content | A drill matches a published exam or a paid app | Accept only original or permissively licensed drills with author and source fields (R11, R16) |
| Practice app without the analysis | Players use drills but never record video | Fine: Track A stands on its own. Filmed sessions can also give labels to Phase 2 |
| Statistics seen as tracking | Few players turn them on, or complaints | Off by default, minimal fields, privacy note, working delete (R17) |

## Open questions

- Is the straight-in drill enough to label shots for players of every level?
- Licence of the drill data: CC BY 4.0 proposed (D35). Bruce confirms before the first drill is written.
- Accounts and sync: which user request would justify them?
- Which metric do coaches care about most? Ask one coach before Phase 3.
- Can a mid-range phone run browser pose on a 60 fps clip fast enough? Measure in Phase 3.
