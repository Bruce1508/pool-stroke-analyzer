# StrokeLab

[![CI](https://github.com/Bruce1508/pool-stroke-analyzer/actions/workflows/strokelab-baseline.yml/badge.svg)](https://github.com/Bruce1508/pool-stroke-analyzer/actions/workflows/strokelab-baseline.yml)
[![License: Apache-2.0](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](LICENSE)

**StrokeLab measures a pool player's stroke from one side-view phone video: elbow, forearm, head and timing.** No sensor on the cue. It tells you what your arm does, not only that the cue moved badly.

Status: Phase 1, "measure correctly". The pipeline works on synthetic strokes with known ground truth. On the one real clip measured so far, the metrics are not repeatable enough to call any of them stable. Every metric has the status experimental in [docs/METRICS.md](docs/METRICS.md). See [Limitations](#limitations).

![Synthetic stroke with the overlay: arm segments, phase label and contact marker](docs/img/demo-overlay.gif)

*Synthetic demo (`python -m strokelab demo`): a stick figure with known motion, shown in slow motion around the contact estimate. It is not a real player. No real footage is published in this repository.*

## Why

A player cannot see their own stroke while shooting, and a coach is not at every practice. Existing tools measure the cue (DigiCue Blue and QMD4 with a sensor on it, TrueCue with an Apple Watch) or the balls (DrillRoom, PerformStars). StrokeLab measures the body. The goal is to answer "what does my arm do when I miss", by comparing you to yourself: your hits against your misses. See [PRD.md](PRD.md).

Two principles shape the code:

- "Not measured" beats a wrong number. If keypoints are too noisy near contact, a metric is hidden with the reason.
- A metric is "stable" only after harness reports on at least two 60 fps side-view sessions meet the thresholds in [docs/RELIABILITY.md](docs/RELIABILITY.md) ([docs/METRICS.md](docs/METRICS.md)). None has yet.

## Quickstart

Python 3.10 or newer (`pyproject.toml`). CI runs 3.11. The install and the demo were run on 3.10.20 (pandas 2.3.3) and 3.11.15 (pandas 3.1.2). Before pandas 3.1, the default `read_csv` parser reads some floats a few ulps off (measured on pandas 2.3.3 and 3.0.6), which broke exact fps recovery from a saved track. `load_track` now asks for exact parsing on those versions. The Python version does not matter by itself: `requirements.txt` allows `pandas>=2.1`.

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m pytest            # no video needed
python -m strokelab demo    # synthetic clip -> out_demo/
```

The demo writes `synthetic.mp4` (the clip), `overlay.mp4`, `shots.csv`, one chart per shot, `keypoints_raw.csv` and `config.json` to `out_demo/`. The synthetic clip is 1280x720 at 120 fps with 2 shots. The demo prints the metrics of each shot:

```text
2 shot(s) found. Upper arm = 145 px.
shot practice_strokes elbow_drop_pre_contact_pct forearm_angle_contact_deg head_lift_pct pause_ms finish_hold_ms tempo_ratio
   1                2                        0.7                       4.3          -0.1    341.7          666.7         3.1
   2                3                       10.0                       5.1          10.2      0.0          125.0         3.5
  shot 1: no flags
  shot 2: Elbow drops before contact, Head moves up during the stroke, No pause at the back, Finish not held
```

The pose model (about 9 MB) downloads to `~/.cache/strokelab` on first use. `STROKELAB_MODEL_DIR` overrides the folder.

![Per-shot chart: wrist position, wrist speed, elbow drop and head rise, with the pause shaded and the contact estimate in red](docs/img/demo-shot-chart.png)

*Chart written by the demo for shot 1 (synthetic data). The shaded band is the pause at the back. The red line is the contact estimate.*

## What it measures

All metrics describe the final stroke of a shot. Lengths are in % L, where L is your upper-arm length measured in the same clip, so results do not depend on camera distance. Definitions and formulas: [docs/METRICS.md](docs/METRICS.md).

| Metric | Unit | Meaning | Status |
|---|---|---|---|
| `elbow_drop_pre_contact_pct` | % L | Elbow height change before contact. Positive means it dropped. | experimental |
| `forearm_angle_contact_deg` | deg | Wrist relative to elbow at contact. 0 is directly below. | experimental |
| `head_lift_pct` | % L | How much the head rose during the stroke | experimental |
| `pause_ms` | ms | Still time at the most backward wrist position | experimental |
| `backswing_ms`, `forward_ms`, `tempo_ratio` | ms, ratio | Stroke timing | experimental |
| `follow_through_pct` | % L | Wrist travel after contact | experimental |
| `finish_hold_ms` | ms | How long you stay still after the stroke | experimental |
| `peak_speed_Lps` | L/s | Peak wrist speed. Informational. | experimental |
| Shot count, practice strokes, contact time | count, s | Shot segmentation and the contact estimate | experimental |

"Experimental" means no metric has met the stability criteria yet. The CLI and the app still print every value, and the CLI prints the rule flags, so do not read them as validated. The app and the overlay video do not show the rule flags, except the low arm visibility warning (D43). Evidence per metric: [docs/METRICS.md](docs/METRICS.md#status).

## How it works

```mermaid
flowchart LR
    A[Side-view video] --> B[Pose<br/>MediaPipe or RTMPose]
    B --> C[Cleaning<br/>gaps, smoothing]
    C --> D[Units<br/>% of upper arm]
    D --> E[Strokes and shots<br/>wrist speed peaks]
    E --> F[Contact estimate<br/>peak-speed plateau]
    F --> G[Metrics and<br/>Not measured gate]
    G --> H[shots.csv, charts,<br/>overlay.mp4, SQLite]
```

1. **Pose.** Shoulder, elbow, wrist, bridge wrist and head positions per frame.
2. **Cleaning.** Low-confidence points are dropped, short gaps interpolated, signals smoothed (Savitzky-Golay by default, One Euro optional).
3. **Units.** Everything is divided by the upper-arm length measured in the same video.
4. **Strokes.** The stroke axis is the main direction of wrist motion relative to the shoulder. Peaks in wrist speed along that axis mark strokes. Strokes inside one stretch of stance form a shot. The fastest one is the final stroke.
5. **Contact.** Estimated as the centre of the peak-speed plateau. This is a proxy: pose alone cannot see the cue ball. An opt-in mode takes contact from the cue ball leaving its spot (`--contact-source ball`, D25).
6. **Metrics.** Computed for the final stroke. A metric is hidden when the keypoints it needs jitter by more than 2.0% L near contact (D21).

Module layout: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Setup check and reliability harness

Two commands exist because a plausible number from noisy keypoints is worse than no number.

**`check`** tells you whether a clip is good enough to measure. It checks frame rate, arm size in pixels, side view, arm visibility and keypoint jitter, and stops at the first failure with one fix. The Streamlit app runs it before every analysis.

Real output on the synthetic demo clip, where pose finds no person because a stick figure is not a human:

```text
ok   fps: 120.00 fps (need 59 or more)
ok   frame_rate: no repeated frames found in the first 4 s (file says 120 fps)
FAIL arm_visible: Shoulder and elbow were never detected. Check camera angle and arm setting.
Fix: Film from the side of the stroking arm and keep the arm in frame.
```

**`reliability`** asks one question: if nothing about the stroke changes, how much does each number change? It re-runs pose and analysis on eight pixel-level variants of the clip plus the unmodified base run (crops, 50% downscale, 2x upscale, brightness plus and minus 15%, first 3 frames dropped) and reports the spread (max minus min) per metric against the thresholds in [docs/RELIABILITY.md](docs/RELIABILITY.md). It measures repeatability. It does not measure accuracy: a metric can be repeatable and still wrong.

```bash
python -m strokelab reliability data/clip1.mp4 --arm right
```

Result of that command on `data/clip1.mp4` (not published; 59.96 fps, 9.8 s, 1 shot, clip sha256 prefix `211729633815f809`, arm right, model full, max_width 960, filter savgol). The full report is [reports/reliability/clip1.md](reports/reliability/clip1.md). Verdict: FAIL.

| Metric | Limit | Worst spread | Status |
|---|---|---|---|
| `contact_time` | 1 frame below 100 fps (D30) | 1 frame (16.7 ms) | pass |
| `elbow_drop_pre_contact_pct` | 3.00 % L | 8.68 | fail |
| `forearm_angle_contact_deg` | 3.00 deg | 13.33 | fail |
| `head_lift_pct` | 3.00 % L | 4.63 | fail |
| `pause_ms` | 40 ms | 16.68 | pass |
| `finish_hold_ms` | 80 ms | 617.09 | fail |
| `backswing_ms`, `forward_ms` | 33.4 ms (2 frames, D32) | 66.71 each | fail |
| `tempo_ratio` | 0.30 | 1.33 | fail |
| `follow_through_pct` | 5.00 % L | 14.29 | fail |

Jitter on the same clip: elbow 1.84% L, wrist 1.29% L, against a target of 1.5% L. `pause_ms` and `contact_time` pass. The table is the current `reliability` output; the report in `reports/` was regenerated with the same command on the current code. One shot is a measurement, not a validation.

<details>
<summary>Model and filter comparison on the same clip (D31), and RTMPose (D33)</summary>

Worst spread per metric on `data/clip1.mp4` (59.96 fps, 1 shot, 9 perturbations, one shot each time). Limits in brackets are those of D31: 25 ms for backswing and forward. Since D32 the limit is 2 frames (33.4 ms) at 60 fps. Source: [docs/DECISIONS.md](docs/DECISIONS.md), D31.

| Metric | full+savgol (default) | full+one_euro | heavy+savgol | heavy+one_euro |
|---|---|---|---|---|
| elbow drop % L (3) | 8.68 | 6.60 | 5.35 | 3.16 |
| head lift % L (3) | 4.63 | 6.68 | 2.19 | 1.34 |
| finish hold ms (80) | 617 | 133 | 183 | 33 |
| backswing ms (25) | 66.7 | 50.0 | 83.4 | 50.0 |
| forward ms (25) | 66.7 | 33.4 | 50.0 | 33.4 |
| pause ms (40) | 16.7 | 16.7 | 16.7 | 33.4 |
| forearm deg (3) | 13.3 | 14.6 | 13.6 | 14.6 |
| follow-through % L (5) | 14.3 | 20.0 | 15.8 | 20.0 |

Under the D31 limits no configuration passes elbow drop, forearm angle, backswing or forward time. Under D32 the two `one_euro` columns would pass forward time (33.4 ms); these runs were not repeated. No default changed. RTMPose lowered the jitter on this clip (elbow 0.69% L, wrist 0.81% L) and gave smaller forward and tempo spreads, but it was worse on head lift, finish hold, pause and follow-through, and ran 16 times slower on CPU (12.3 s of pose per video second, against 0.78 for MediaPipe). Lower jitter did not give smaller spreads overall (D33).

</details>

## Usage

```bash
# 1. Measure keypoint noise first: get down in stance and hold still for 5 s.
python -m strokelab jitter still.mp4 --arm right
python -m strokelab check data/clip.mp4 --arm right         # is the clip good enough to measure?
python -m strokelab reliability data/clip.mp4 --arm right   # spread of every metric across pixel perturbations

# 2. Analyze a session
python -m strokelab analyze session.mp4 --arm right --db strokes.db --outcomes hit,miss,hit

# 3. After enough labeled shots
python -m strokelab insights strokes.db

# Or the UI
streamlit run app.py
```

`analyze` writes `overlay.mp4` (slow motion with the arm and phases drawn on), `shots.csv`, a chart per shot and the raw keypoints. Keypoints are cached in `cache/`, so a second run on the same clip and pose settings skips pose. To rerun from a saved track without pose, use a new output folder so the old overlay does not sit next to new numbers:

```bash
python -m strokelab analyze --keypoints out/keypoints_raw.csv --out out_rerun/
```

Common options on `analyze`, `check`, `jitter` and `reliability`: `--arm {right,left}`, `--model {lite,full,heavy}`, `--backend {mediapipe,rtmpose}`. `analyze`, `check` and `reliability` also take `--filter {savgol,one_euro}`. Run `python -m strokelab <command> --help` for the rest.

In the app, Analyze first runs the same setup check as `check`. A clip that passes is analyzed. A clip that fails shows the failed check and its one fix, and is analyzed only if you press Analyze anyway.

![Streamlit app after Analyze: the setup check passed, one shot found, the overlay video and the metrics table](docs/img/app-synthetic.png)

*The app in Chrome on a synthetic 60 fps clip. Pose is replaced by the known synthetic keypoints, because a stick figure is not a human to MediaPipe. It was made with pose patched out; the shipped app fails the setup check on a stick-figure clip. It shows the interface, not pose accuracy.*

## Filming

Full protocol: [docs/RECORDING.md](docs/RECORDING.md). Short version:

- Tripod, lens at table-rail height and level, on the side of your stroking arm, perpendicular to the cue line.
- Whole upper body and arm in frame, as large as possible.
- Video at 60 fps or more (D30). Below 59 fps the app warns that pause and contact timing are coarse.
- Lock focus and exposure. Mark the tripod position on the floor so sessions are comparable.
- One player in frame if possible. The largest detected person is used.

To label shots, use the straight-in drill: cue ball on the head spot, shoot over the foot spot into the end rail, and see whether it comes back to the cue tip. Say "hit" or "miss" after each shot so the label is in the audio.

## Pose backends

- **MediaPipe Pose Landmarker** is the default.
- **RTMPose** through ONNX Runtime is optional (D33): `pip install -r requirements-rtmpose.txt`, then add `--backend rtmpose`. Weights download from OpenMMLab on first use (rtmlib falls back to a Hugging Face mirror). Only the `full` weights are checked against a pinned SHA-256; `lite` and `heavy` are not. Both backends produce the same track columns, so the rest of the pipeline does not know which one ran.

The license terms of the RTMPose weights and of their training datasets are not verified. Check them before you rely on this backend beyond local experiments. The code dependencies are Apache-2.0 (rtmlib) and MIT (onnxruntime); rtmlib also pulls tqdm (MPL-2.0 and MIT).

## Limitations

- **Practice scores are self-reported.** A points attempt stores its total only. Import can check whether that total is possible, but cannot reconstruct the choices. Version 1 scores may include incompatible zones and stay separate from corrected version 2 results (D41).

- **60 fps is the supported frame rate** (D30). One frame is 16.7 ms, so pauses under about 150 ms and timing differences under 2 frames are below resolution. No 120 or 240 fps clip has been run.
- **One real clip, one shot, has been through the harness**, and it failed (table above). Earlier runs of the same clip, on the full frame and on a 2x upscaled crop, disagreed on elbow drop (16 vs 8% L), forearm angle (-1 vs -10 deg) and finish hold (200 vs 17 ms). Only contact time and pause were repeatable to 1 frame, and that is repeatability on one shot, not accuracy. Do not treat any other number as precise: the worst spreads are 8.68% L (elbow drop), 13.33 deg (forearm angle) and 617 ms (finish hold).
- **The contact proxy was 2 frames (33 ms) early** against an unconfirmed label on that shot (D25). One shot, one clip.
- **Handheld or oblique views fail.** An earlier clip filmed from behind and to the side at about 45 degrees, handheld, had keypoint jitter of 4 to 5% L (up to 20% on single frames), and elbow, forearm and head metrics changed sign between two runs. Use the side view.
- **Keypoint jitter sets the floor.** On synthetic data, noise up to about 1.5% L keeps every metric close to ground truth. Around 3.5% L, pause and finish hold break down. Run `jitter` first.
- **Contact is estimated, not seen.** One frame of error (16.7 ms at 60 fps) can shift the forearm angle by several degrees.
- **Thresholds are uncalibrated guesses.** The rule flags and the 2.0% L "Not measured" limit have no real-data basis yet. Do not read the flags as coaching.
- **No independent ground truth.** Repeatability is not accuracy, and nothing here is validated against a reference system.
- **Side view only.** Cue straightness needs a view from behind and cue tracking. Not built.
- **One player.** Thresholds from one player do not transfer to another.

## Roadmap

Two tracks (D35). Track A is an open practice platform: a free drill library, drill sessions scored on the phone and progress over time, as an open alternative to paid drill apps. It is planned and does not depend on any stroke metric. Track B is the stroke analysis in this repository: current phase measure correctly (Phase 1), then calibration on labeled shots (Phase 2), then analysis inside the same web app with no video leaving the device (Phase 3). Exit checks are in [ROADMAP.md](ROADMAP.md).

## Docs

- [PRD.md](PRD.md): what the product is, who it is for, requirements
- [ROADMAP.md](ROADMAP.md): phases and exit checks
- [docs/BACKLOG.md](docs/BACKLOG.md): next tasks with acceptance criteria
- [docs/RECORDING.md](docs/RECORDING.md): how to film a session
- [docs/METRICS.md](docs/METRICS.md): metric definitions and their reliability status
- [docs/RELIABILITY.md](docs/RELIABILITY.md): how metrics are tested for repeatability
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md), [docs/DECISIONS.md](docs/DECISIONS.md): module layout and the decision log

## Contributing

Run `python -m pytest` before every commit. It must pass. Do not loosen a test or a threshold to make it pass, and do not commit video, `.db` files, real keypoints or anything under `data/`. One idea per commit. Instructions for AI coding agents are in [CLAUDE.md](CLAUDE.md).

## License

Code: Apache-2.0, see [LICENSE](LICENSE). Drill data in `drills/`: CC BY 4.0, or CC0 for drills from a CC0 source; see [drills/README.md](drills/README.md).
