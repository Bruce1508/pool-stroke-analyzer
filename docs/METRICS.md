# Metrics

All metrics describe the **final stroke** of a shot. Code: `strokelab/metrics.py`.

Notation: L is upper-arm length (median shoulder to elbow, px) in the same clip. `s` is forward start, `c` contact, `e` end of forward motion. Image y points down, so a larger y is lower.

## Status

- **stable**: meets the harness thresholds in [RELIABILITY.md](RELIABILITY.md) on at least two 60 fps side-view sessions (D30). Shown in reports.
- **experimental**: computed, shown only in debug output. The default.
- **not measured**: hidden for this shot because keypoint noise around it is too high (Phase 1 task B1-10).

| Metric | Unit | Status | Evidence so far |
|---|---|---|---|
| Shot count, practice stroke count | count | experimental | Shot count same on 2 runs of each clip. Practice count 1 vs 3 on clip 1, 3 vs 3 on clip 2 |
| Contact time | s | experimental | Within 1 frame on 2 runs of each clip (60 fps) |
| `forward_ms` | ms | experimental | 150 vs 167 ms (clip 2), 233 vs 200 ms (clip 1) |
| `backswing_ms`, `tempo_ratio` | ms, ratio | experimental | Fixed a bug on clip 2. No stability data yet. |
| `pause_ms` | ms | experimental | Breaks down above about 3.5% L jitter (synthetic) |
| `elbow_drop_pre_contact_pct` | % L | experimental | 16 vs 8 across runs of clip 2 |
| `forearm_angle_contact_deg` | deg | experimental | -1 vs -10 across runs of clip 2 |
| `head_lift_pct` | % L | experimental | 7 vs 6 across runs of clip 2 |
| `finish_hold_ms` | ms | experimental | 200 vs 17 across runs of clip 2 |
| `follow_through_pct`, `peak_speed_Lps` | % L, L/s | experimental | Peak speed 28 vs 10 across runs of clip 1 |

Clip 1: `IMG_5929.MOV` (4K, 60 fps, handheld, behind-right view). Clip 2: `VIDEO-2026-03-25-21-16-48.mp4` (832x464, 60 fps, side-ish view). "2 runs" means full frame vs a cropped or upscaled copy.

Update a row when a harness report changes it. Link the report file.

## Definitions

| Metric | Formula | Good direction |
|---|---|---|
| `elbow_drop_pre_contact_pct` | (median elbow y over c ± 10 ms) minus (median elbow y over the 50 ms before s), / L × 100 | Near 0. Positive means the elbow dropped before contact. |
| `elbow_drop_post_contact_pct` | elbow y near e minus elbow y near c, / L × 100 | Informational. Dropping after contact is normal for many players. |
| `forearm_angle_contact_deg` | atan2(sign × (wrist x − elbow x), wrist y − elbow y) at frame c | 0 means wrist directly below elbow. Positive means wrist ahead, toward the bridge. |
| `head_lift_pct` | (median head y over 100 ms before s) minus (min head y from s to c + 300 ms), / L × 100. Head y = mean of nose and ear, smoothed 0.15 s. | Near 0. Positive means the head rose. |
| `pause_ms` | Length of the still run around the most backward wrist position | Player-specific. Many coaches teach a pause. |
| `backswing_ms` | `pause_start` minus `backswing_start` | Player-specific |
| `forward_ms` | c minus s | Player-specific |
| `tempo_ratio` | `backswing_ms` / `forward_ms` | Consistency matters more than the value |
| `follow_through_pct` | (u at e − u at c) × 100 | Longer usually means acceleration through the ball |
| `finish_hold_ms` | Still frames after e, starting within 200 ms, capped at 2 s, while in stance | Longer means the player stayed down |
| `peak_speed_Lps` | Max v during the stroke. Converted to m/s if `upper_arm_cm` is set. | Informational |
| `practice_strokes` | Strokes in the shot before the final one | Consistency matters |

## Flags

Rule flags in `metrics.evaluate` use thresholds from `config.py`. They are placeholders. Do not show flags to users until Phase 2 calibration sets thresholds from labeled shots. The long-term plan is to flag deviation from the player's own hits, not a fixed value.

## Measurement limits to keep in mind

- Side view only. Cue straightness (side-to-side) needs a behind view.
- At 60 fps one frame is 16.7 ms. Pauses under about 150 ms and timing differences under 2 frames are below resolution.
- The forearm angle is sensitive to contact timing: one frame of error (16.7 ms at 60 fps) can move it several degrees.
- A camera that is not level shifts every "vertical" measure by the camera tilt.

## Not measured

A shot's position metrics are hidden when the keypoints they need are too jittery near contact (D21). The shot CSV keeps `local_jitter_elbow_pct`, `local_jitter_wrist_pct`, `local_jitter_head_pct` and a `not_measured` list of reasons. Limit: `max_local_jitter_pct` in `config.py`, 2.0% L until real clips tune it.
