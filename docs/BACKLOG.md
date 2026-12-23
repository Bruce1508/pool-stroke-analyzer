# Backlog

Work top to bottom. This file sets the order. GitHub Issues hold status, acceptance criteria and dependencies; each phase is a [milestone](https://github.com/Bruce1508/pool-stroke-analyzer/milestones). Tick the box in the same commit that closes the issue. Do not copy issue detail here.

## Phase 0

- [ ] **B0-1 Record clips (Bruce).** ([#24](https://github.com/Bruce1508/pool-stroke-analyzer/issues/24)) Follow [RECORDING.md](RECORDING.md): one still clip and one straight-in session at 60 fps, side view (D30). Done when `jitter` on the still clip prints elbow and wrist ≤ 1.5% L, or the numbers are recorded in README if they are higher.

## Phase 1: measure correctly

- [x] **B1-1 Keypoint cache.** ([#2](https://github.com/Bruce1508/pool-stroke-analyzer/issues/2)) `analyze --keypoints <csv>` skips pose and runs `analyze_track` on a saved raw track. `extract_track` writes to `cache/<clip sha256>/<perturbation>_<model>_<pose settings hash>.csv` and reuses it when present. Add `cache/` and `reports/` handling to `.gitignore` (cache ignored, reports kept). Files: `pose.py`, `cli.py`, `.gitignore`. Done when: a test shows analysis from the CSV equals analysis from the video on the synthetic clip.

- [x] **B1-2 Perturbations.** ([#1](https://github.com/Bruce1508/pool-stroke-analyzer/issues/1)) New `strokelab/perturb.py` with a frame transform per perturbation ID from [RELIABILITY.md](RELIABILITY.md). `extract_track` takes an optional transform. Keypoints are mapped back to original-frame pixels (D17). Frames count from 0 in every track; `skip3` records a 3-frame offset for the harness. Done when: unit tests show each transform returns the expected frame size, a known point maps back to its original pixel under every transform, and `skip3` reports its offset.

- [x] **B1-3 Harness command.** ([#3](https://github.com/Bruce1508/pool-stroke-analyzer/issues/3), [#4](https://github.com/Bruce1508/pool-stroke-analyzer/issues/4)) `python -m strokelab reliability <clip or folder>`. Runs every perturbation (cached), matches shots across runs by contact time, computes spread per metric, applies thresholds, writes `reports/reliability/<stem>.md` and `.json`. New `strokelab/reliability.py`. Done when: a test runs it on the rendered synthetic video with 3 perturbations and checks the JSON fields and pass/fail logic.

- [ ] **B1-4 Baseline reports.** (clip1 and four more 60 fps clips done, reports in `reports/reliability/`, D34; of the new files six fail `check` on `arm_size` and one on `side_view`, so they need refilming, and `16-00 5` is `clip1` itself, which also fails `arm_size`; the 240 fps clips are still missing) ([#6](https://github.com/Bruce1508/pool-stroke-analyzer/issues/6)) Run the harness on every clip in `data/`. Commit the reports. Update the evidence column in [METRICS.md](METRICS.md). Done when: reports exist for each clip and README Limitations quotes the worst spreads.

- [x] **B1-5 One Euro filter.** (option added, default stays savgol, D23) ([#7](https://github.com/Bruce1508/pool-stroke-analyzer/issues/7)) Add `filter: "savgol" | "one_euro"` to `Config`, implement in `signals.py` (pure NumPy, no dependency). Compare with the harness. Done when: the commit message has before and after worst spreads, and the default is whichever is better.

- [x] **B1-6 Heavy model.** (measured on clip1, default unchanged, D24) ([#8](https://github.com/Bruce1508/pool-stroke-analyzer/issues/8)) Run the harness with `model="heavy"` and `"lite"`. Record spread and runtime per second of video in a DECISIONS entry. Change the default only if spread drops and runtime stays under 3x of `full`.

- [x] **B1-7 Tracked crop.** (option added, default stays none, no gain on clip1, D26) ([#9](https://github.com/Bruce1508/pool-stroke-analyzer/issues/9)) Pass 1: `lite` model on every 4th frame at 480 px to get the player box. Smooth the box over time, add 15% margin. Pass 2: pose on the crop. Option `crop: "none" | "track"`. Done when: harness comparison on all clips is in the commit message.

- [x] **B1-8 Second pose backend (ask Bruce first).** (optional `--backend rtmpose`, default unchanged, D33) ([#10](https://github.com/Bruce1508/pool-stroke-analyzer/issues/10)) Define a `PoseBackend` protocol in `pose.py` that returns the raw track columns. Candidate: RTMPose through ONNX Runtime. Check the license of the wrapper package and the weights before writing code. Done when: harness comparison against MediaPipe is recorded in DECISIONS.
  - [ ] Follow-up before shipping RTMPose to users: verify weights and dataset terms (UNVERIFIED), pin the `lite` and `heavy` ONNX SHA-256 (only `full` is pinned, D33), and run `check` and `analyze` with `--backend rtmpose` on a real clip.
  - [x] Pin the `full` ONNX SHA-256 and verify after download; split `pose.py` into `pose.py` and `pose_mediapipe.py` (D33).

- [x] **B1-9 Contact from cue ball motion.** (reported by default, `contact_source=ball` is opt-in, D25) ([#13](https://github.com/Bruce1508/pool-stroke-analyzer/issues/13), [#12](https://github.com/Bruce1508/pool-stroke-analyzer/issues/12), [#14](https://github.com/Bruce1508/pool-stroke-analyzer/issues/14)) Find the cue ball in the frame before the final stroke (brightest near-white circle ahead of the bridge hand; Hough circles on a grayscale crop). Contact = first frame where the ball center moves more than 0.25 ball diameters. Fall back to the speed proxy when the ball is not found. Report the proxy minus detected gap in ms per shot. Files: new `strokelab/ball.py`, `segment.py`, `metrics.py`. Done when: a synthetic test with a drawn ball passes and the gap is reported on real clips where the ball is visible.

- [x] **B1-10 "Not measured" gating.** ([#25](https://github.com/Bruce1508/pool-stroke-analyzer/issues/25)) For each shot, estimate local jitter of elbow, wrist and head: residual between raw and smoothed signal on stance frames within 1 s of contact, in % L. Above `max_local_jitter_pct` (config, start at 2.0), set the dependent metrics to NaN and add a `not_measured` reason. Show "Not measured" in the overlay, app and CLI. Done when: synthetic test with noise 5 px hides the position metrics and keeps timing metrics.

- [x] **B1-11 Setup check.** ([#26](https://github.com/Bruce1508/pool-stroke-analyzer/issues/26)) `python -m strokelab check <clip>`. Checks, in order: fps ≥ 59 (was 120, D30); upper arm at least 60 px long at the pose model's input size (replaces the body span check, D29); stroke axis within 20 deg of horizontal (side view); elbow and wrist visible in ≥ 90% of stance frames; jitter ≤ 1.5% L. Prints PASS or the first failed check with one fix sentence. Done when: each check has a unit test with a synthetic track that fails it.

- [x] **B1-12 Camera shake (optional, only if handheld clips remain common).** (closed without building, D27) ([#15](https://github.com/Bruce1508/pool-stroke-analyzer/issues/15), [#16](https://github.com/Bruce1508/pool-stroke-analyzer/issues/16)) Estimate frame-to-frame translation from background features outside the player box (OpenCV optical flow) and subtract it from keypoints. Done when: harness on a handheld clip shows lower jitter.

## Phase 1 support

- [ ] Decide Phase 1 exit definitions (Bruce) ([#27](https://github.com/Bruce1508/pool-stroke-analyzer/issues/27)). Blocks the exit report ([#11](https://github.com/Bruce1508/pool-stroke-analyzer/issues/11)).
- [ ] Confirm clip1 labels (Bruce) ([#28](https://github.com/Bruce1508/pool-stroke-analyzer/issues/28)).
- [x] Real-clip regression test ([#5](https://github.com/Bruce1508/pool-stroke-analyzer/issues/5)).
- [ ] Enable branch protection on main (Bruce) ([#29](https://github.com/Bruce1508/pool-stroke-analyzer/issues/29)).
- [ ] Rerun activation evals ([#30](https://github.com/Bruce1508/pool-stroke-analyzer/issues/30)). Decide reviewer model downgrades ([#31](https://github.com/Bruce1508/pool-stroke-analyzer/issues/31)).
- [x] Not reproduced, guarded by a test (2026-12-11: browser run with two viewport changes and a full-page screenshot made 1 analysis call; `test_analysis_runs_once_per_click_and_not_on_plain_reruns`). Bug: app may re-run analysis after a viewport change ([#22](https://github.com/Bruce1508/pool-stroke-analyzer/issues/22)).
- [ ] Phase 1 exit report ([#11](https://github.com/Bruce1508/pool-stroke-analyzer/issues/11)).

## Track A: practice platform (D35)

Does not wait for Phase 1 or 2. [Milestone](https://github.com/Bruce1508/pool-stroke-analyzer/milestone/7). Exit checks in [ROADMAP.md](../ROADMAP.md), Track A.

- [x] **A1-1 Drill JSON Schema and CI validation.** (schemas in `schemas/`, rules in `tools/drillcheck.py`, D36) ([#84](https://github.com/Bruce1508/pool-stroke-analyzer/issues/84)) PRD R11, R16.
- [x] **A1-0 Drill data licence, then contribution guide (Bruce).** ([#91](https://github.com/Bruce1508/pool-stroke-analyzer/issues/91)) Licence done: CC BY 4.0 in `drills/LICENSE`. The contribution guide follows in A2.
- [x] **A1-2 Write 10 original drills (Bruce).** ([#85](https://github.com/Bruce1508/pool-stroke-analyzer/issues/85)) PRD R12. Ten drills in `drills/`: 3 beginner, 4 intermediate, 3 advanced, four of them `progressive`. Bruce confirmed originality on 2026-12-18.
- [x] **A1-3 Scaffold `web/`: Vue 3, Vite, PWA.** (D37) ([#86](https://github.com/Bruce1508/pool-stroke-analyzer/issues/86)) Supersedes the Next.js shell in [#20](https://github.com/Bruce1508/pool-stroke-analyzer/issues/20).
- [x] **A1-4 Drill session scoring and progress.** (D38) ([#87](https://github.com/Bruce1508/pool-stroke-analyzer/issues/87)) PRD R13, R14. Needs A1-1, A1-3.
- [x] **A1-5 Persistent storage, Home Screen prompt, export and import.** (D39; the real-iPhone check moves to A1-6) ([#88](https://github.com/Bruce1508/pool-stroke-analyzer/issues/88)) PRD R15. Needs A1-4.
- [ ] **A1-6 Deploy and first-use test (Bruce).** ([#89](https://github.com/Bruce1508/pool-stroke-analyzer/issues/89)) A1 exit check.
- [ ] **A2-1 Scaffold `api/`: FastAPI, PostgreSQL, drill endpoints, route-method test.** ([#90](https://github.com/Bruce1508/pool-stroke-analyzer/issues/90))
- [ ] **A2-3 Opt-in pseudonymous session statistics.** ([#92](https://github.com/Bruce1508/pool-stroke-analyzer/issues/92)) PRD R17. Needs A1-4, A2-1.

## iPhone pilot (D50)

Local only, separate from Track A. Setup and limits in [ios/README.md](../ios/README.md).

- [x] **I-1 Place and compare.** Native app with two invented positions, a Debug-only private study, tests and a Release check.
- [ ] **I-2 Try it on a real iPhone (Bruce).** Drag, loupe, VoiceOver, largest text, the replay link and the return from it. Then show it to two or three players and note where they hesitate.

## Phase 2 (outline, detail when Phase 1 exits)

- B2-1 ([#32](https://github.com/Bruce1508/pool-stroke-analyzer/issues/32)) Automatic hit/miss in the straight-in drill by tracking the cue ball's return path.
- B2-2 ([#33](https://github.com/Bruce1508/pool-stroke-analyzer/issues/33)) Read `data/sessions.csv` outcomes in `analyze` and the app.
- B2-3 ([#17](https://github.com/Bruce1508/pool-stroke-analyzer/issues/17)) App labeling with keyboard shortcuts (H, M, Space for unlabeled).
- B2-4 ([#18](https://github.com/Bruce1508/pool-stroke-analyzer/issues/18)) `calibrate` command: per metric, hit vs miss distributions, effect size, proposed threshold, confidence by sample size. Refuses below 30 shots per group.
- B2-5 ([#36](https://github.com/Bruce1508/pool-stroke-analyzer/issues/36)) Write `reports/phase2.md` with the result.
- Record 100 or more labeled shots ([#34](https://github.com/Bruce1508/pool-stroke-analyzer/issues/34)). Ask one coach which metric matters ([#35](https://github.com/Bruce1508/pool-stroke-analyzer/issues/35)).

## Phase 3 and 4

Scope and exit checks are in [ROADMAP.md](../ROADMAP.md). Issues: [Phase 3 milestone](https://github.com/Bruce1508/pool-stroke-analyzer/milestone/6), [Phase 4 milestone](https://github.com/Bruce1508/pool-stroke-analyzer/milestone/3). Detail them here when Phase 2 exits.
