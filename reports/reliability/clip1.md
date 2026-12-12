# Reliability: clip1

**Verdict: FAIL**. 60 fps, 9.8 s, clip sha256 `211729633815f809`, arm right, model full, max_width 960, filter savgol.

## Metrics (spread = max minus min across perturbations)

| Metric | Threshold | Median spread | Worst spread | Shots measured | Status |
|---|---|---|---|---|---|
| `contact_time` | 2 fr / 10.0 ms | 1 fr / 16.7 ms | 1 fr / 16.7 ms | 1/1 | fail |
| `elbow_drop_pre_contact_pct` | 3.00 | 8.68 | 8.68 | 1/1 | fail |
| `forearm_angle_contact_deg` | 3.00 | 13.33 | 13.33 | 1/1 | fail |
| `head_lift_pct` | 3.00 | 4.63 | 4.63 | 1/1 | fail |
| `pause_ms` | 40.00 | 16.68 | 16.68 | 1/1 | pass |
| `finish_hold_ms` | 80.00 | 617.09 | 617.09 | 1/1 | fail |
| `backswing_ms` | 25.00 | 66.71 | 66.71 | 1/1 | fail |
| `forward_ms` | 25.00 | 66.71 | 66.71 | 1/1 | fail |
| `tempo_ratio` | 0.30 | 1.33 | 1.33 | 1/1 | fail |
| `follow_through_pct` | 5.00 | 14.29 | 14.29 | 1/1 | fail |

## Perturbations

| ID | Status | Shots | Pose s per video s |
|---|---|---|---|
| `base` | run | 1 | cached |
| `crop_l` | run | 1 | cached |
| `crop_r` | run | 1 | cached |
| `crop_t` | run | 1 | cached |
| `down50` | run | 1 | cached |
| `up2` | run | 1 | cached |
| `bright_p` | run | 1 | cached |
| `bright_m` | run | 1 | cached |
| `skip3` | run | 1 | cached |

## Jitter (in-stance frames outside strokes)

Elbow 1.84% L, wrist 1.29% L over 193 frames. Target 1.5% L: not ok. Does not change the verdict.
