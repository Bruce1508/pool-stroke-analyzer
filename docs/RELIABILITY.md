# Reliability harness

A metric is only as useful as it is repeatable. The harness answers one question: **if nothing about the stroke changes, how much does the number change?**

Status: built (B1-1 to B1-3). Rules the spec left open are in [DECISIONS.md](DECISIONS.md) D19. Real-clip baselines are B1-4.

## Command

```bash
python -m strokelab reliability data/2026-12-12_s1_side240.mov --arm right
python -m strokelab reliability data/ --arm right          # every clip in the folder
```

Output: `reports/reliability/<clip-stem>.md` (table for humans) and `.json` (for regression checks). Reports contain numbers only, never keypoints or frames, so they can be committed.

## Perturbations

Each one changes the pixels but not the stroke. Run pose on each, then the normal analysis.

| ID | Change | Why |
|---|---|---|
| `base` | None | Reference |
| `crop_l`, `crop_r` | Crop 8% off the left or right edge | Player position in frame |
| `crop_t` | Crop 8% off the top | Vertical framing |
| `down50` | Downscale to 50% of the width the pose model would see (after `max_width`) | Lower resolution |
| `up2` | Upscale 2x before the pose model's own resize | Model input detail |
| `bright_p`, `bright_m` | Brightness +15% and -15% | Lighting |
| `skip3` | Drop the first 3 frames | Tracker initialization |

Crops must keep the whole player in frame. If the player bounding box from `base` touches the cropped edge, skip that perturbation and say so.

Metrics in % L, ms and degrees are invariant to crop and scale, so values compare directly across perturbations. Contact time compares after adding back skipped frames.

## Statistic

For each shot and each metric: **spread = max minus min across perturbations**. Report the median and the worst spread across shots. Shot count must be identical across perturbations. If it is not, the clip fails and the report lists which shots appear or vanish.

## Pass thresholds (per metric, worst shot)

| Metric | Max spread |
|---|---|
| Contact time | 2 frames and 10 ms |
| `elbow_drop_pre_contact_pct` | 3% L |
| `forearm_angle_contact_deg` | 3 deg |
| `head_lift_pct` | 3% L |
| `pause_ms` | 40 ms |
| `finish_hold_ms` | 80 ms |
| `backswing_ms`, `forward_ms` | 25 ms |
| `tempo_ratio` | 0.3 |
| `follow_through_pct` | 5% L |

Below 100 fps one frame is already more than 10 ms, so the ms limit would force a spread of 0. There contact time passes with a spread of at most 1 frame (D30). From 100 to 200 fps the 10 ms limit also caps the spread at 1 frame, so the rule is the same; the 2 frame limit binds only from 200 fps.

The 25 ms limits of `backswing_ms` and `forward_ms` become 2 frames when 2 frames are longer, which is the case for clips under 80 fps (D32).

These are set so a spread under the threshold is smaller than the differences a coach would point at. Change them only with a written reason in [DECISIONS.md](DECISIONS.md), never to make a run pass.

## Other checks in the same report

- **Jitter gate:** keypoint jitter of elbow and wrist on stance frames with no stroke. Median distance from a 15-frame rolling median, in % L. Target ≤ 1.5% L.
- **Synthetic accuracy:** existing unit tests. A change that improves real-clip spread but breaks synthetic accuracy is rejected.
- **Runtime:** seconds of pose per second of video, per perturbation.

## Cost

Nine perturbations means nine pose runs. Cache keypoints in `cache/<clip-hash>/<perturbation>_<model>_<pose-settings-hash>.csv` (gitignored). Reruns of the analysis then take seconds. A cache entry is valid only for the same clip hash, model and pose settings.

## Using it to judge a change

1. Run the harness on `main`. Save the JSON.
2. Make the change on a branch. Run again.
3. Keep the change only if the worst spread drops for the targeted metric and no other metric gets worse by more than 10%. Compare only metrics whose `shots_measured` is the same in both runs: a spread can fall because shots were hidden as Not measured (D21).
4. Put both numbers in the commit message.

## Real-clip regression test

`tests/test_real_clips.py`, skipped when `data/` is empty: shot count identical across `base`, `crop_l`, `bright_m`, and contact within 2 frames. These hold on any good clip. Metric values do not belong in tests.
