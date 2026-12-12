# Pool stroke analyzer

Analyzes a pool player's stroke from a side-view phone video. It finds each shot, separates practice strokes from the final stroke, and measures the final stroke: elbow drop before contact, forearm angle at contact, head movement, pause at the back, finish hold and tempo. You label shots as hit or miss, and the app shows which metrics actually separate your hits from your misses.

Status: v0. The pipeline is tested on synthetic strokes with known ground truth. Thresholds are not yet calibrated on real footage.

## How it works

1. **Pose.** MediaPipe Pose Landmarker gives shoulder, elbow, wrist, bridge wrist and head positions per frame.
2. **Cleaning.** Low-confidence points are dropped, short gaps interpolated, signals smoothed (Savitzky-Golay).
3. **Units.** Everything is divided by the upper-arm length measured in the same video, so results do not depend on camera distance. `% L` means percent of your upper arm.
4. **Strokes.** The stroke axis is the main direction of wrist motion relative to the shoulder. Peaks in wrist speed along that axis mark strokes. Strokes inside one stretch of stance form a shot. The fastest one is the final stroke; motion after it is ignored.
5. **Contact.** Estimated as the centre of the peak-speed plateau. This is a proxy: pose alone cannot see the cue ball.
6. **Metrics and flags.** Computed for the final stroke, checked against thresholds in `strokelab/config.py`.

## Setup

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m pytest            # no video needed
python -m strokelab demo    # synthetic clip -> out_demo/
```

The pose model (about 9 MB) downloads to `~/.cache/strokelab` on first use (`STROKELAB_MODEL_DIR` overrides the folder).

Optional second pose backend, RTMPose through ONNX Runtime (D33). MediaPipe stays the default.

```bash
pip install -r requirements-rtmpose.txt
python -m strokelab reliability data/clip.mp4 --backend rtmpose   # also on analyze, check and jitter
```

Its weights (about 150 MB for `--model full`) download from OpenMMLab on first use, into `rtmlib/` under the same folder. The license terms of those weights and their training datasets are not verified.

## Use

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

In the app, Analyze first runs the same setup check as `check`. A clip that passes is analyzed. A clip that fails shows the failed check and its one fix, and is analyzed only if you press Analyze anyway. The check and the analysis share the keypoint cache, so pose runs once per clip and settings.

`analyze` writes `overlay.mp4` (slow motion with the arm and phases drawn on), `shots.csv`, a chart per shot and the raw keypoints. Keypoints are also cached in `cache/`, so a second run on the same clip and pose settings skips pose. `analyze --keypoints out/keypoints_raw.csv --out out_rerun/` reruns the analysis from a saved track, without the overlay. Use a new `--out` folder, so the old overlay does not sit next to new numbers.

## Filming

Full protocol: [docs/RECORDING.md](docs/RECORDING.md). Short version:


- Tripod, camera level with the table bed, on the side of your stroking arm, perpendicular to the cue line.
- Whole upper body and arm in frame, as large as possible.
- Video at 60 fps or more (D30). Below 59 fps the app warns that pause and contact timing are coarse.
- Mark the tripod position on the floor so sessions are comparable.
- One player in frame if possible. The largest detected person is used.

## Getting labels

Use the straight-in drill: cue ball on the head spot, shoot over the foot spot into the end rail, and see whether it comes back to the cue tip. Say "hit" or "miss" after each shot so the label is in the audio.

## Limitations

First real clip (iPhone 14, 60 fps, handheld, camera behind and to the right of the player at about 45 degrees): the shot and the final stroke were found at the right time, but keypoint jitter was 4 to 5% L (median) and up to 20% L on single frames. Elbow, forearm and head metrics changed sign between two runs on the same clip. Pose-based metrics need the side view described above.

Position metrics (elbow drop, forearm angle, head lift, follow-through) show "Not measured" for a shot when the keypoints they need jitter by more than 2.0% L near contact (D21). The limit is untuned. On `data/clip1.mp4` (832x464, 60 fps) the local jitter near the one shot is 0.9 to 1.1% L, so nothing is hidden there, even though earlier runs of this clip disagreed on elbow drop and forearm angle (below). The gate catches high-frequency scatter only; it does not show that a metric is repeatable. Use `reliability` for that.

Baseline harness run on `data/clip1.mp4` (the second clip below, 60 fps, 1 shot, default settings, report in `reports/reliability/clip1.md`): verdict FAIL. Worst spreads across the nine perturbations: contact 1 frame (16.7 ms; the old 10 ms limit cannot be met at 60 fps, see D30), elbow drop 8.68% L, forearm angle 13.33 deg, head lift 4.63% L, finish hold 617 ms, backswing and forward 66.7 ms, tempo ratio 1.33, follow-through 14.29% L. Only pause passes (16.7 ms). One shot at 60 fps is a measurement, not a validation, and no genuine 240 fps clip has been run yet.

Second clip (832x464, 60 fps, tripod-like view from the long rail, player small in frame): jitter was 1.4 to 2% L for elbow and wrist. The shot and contact time were the same (5.75 s) on the full frame and on a 2x upscaled crop. Elbow drop (16% vs 8%), forearm angle (-1 vs -10 deg) and finish hold (200 vs 17 ms) differed between the two runs. Treat contact time and pause as usable (1 frame), the other timing metrics as +/- 70 ms, and angles and drops as +/- 8 until jitter is lower.

- **Keypoint jitter sets the floor.** On synthetic data, noise up to about 1.5% L keeps every metric close to ground truth. Around 3.5% L the pause and finish-hold measurements break down. Run `jitter` before trusting anything.
- **Contact is estimated, not seen.** Forearm angle at contact is sensitive to it: one frame off at 60 fps (16.7 ms) can shift the angle by several degrees.
- **Side view only.** Cue straightness (side-to-side deviation) needs a view from behind and cue tracking. Not built yet.
- **Thresholds are guesses.** Calibrate them on your own labeled shots.
- **Thresholds from one player** do not transfer to another.

## Roadmap

Current phase: measure correctly. See [ROADMAP.md](ROADMAP.md).

## Docs

- [PRD.md](PRD.md): what the product is, who it is for, requirements
- [ROADMAP.md](ROADMAP.md): phases and exit checks
- [docs/BACKLOG.md](docs/BACKLOG.md): next tasks with acceptance criteria
- [docs/RECORDING.md](docs/RECORDING.md): how to film a session
- [docs/METRICS.md](docs/METRICS.md): metric definitions and their reliability status
- [docs/RELIABILITY.md](docs/RELIABILITY.md): how metrics are tested for repeatability
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md), [docs/DECISIONS.md](docs/DECISIONS.md)
- [CLAUDE.md](CLAUDE.md): instructions for AI coding agents

## License

Apache-2.0. See [LICENSE](LICENSE).

Module layout: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).
