# Decisions

One entry per decision. Add new entries at the bottom. Change status to "replaced by Dn" instead of deleting.

## D1. License: Apache-2.0 (accepted, 2026-12-10)
Same license as MediaPipe. Lets anyone use and modify the code, including commercially, with attribution and a patent grant. Not legal advice; chosen as the common default for ML tooling.

## D2. Pose model: MediaPipe Pose Landmarker (accepted, 2026-12-10; model file licence open, see D35)
Apache-2.0. Runs in Python and in the browser through `@mediapipe/tasks-vision` with the same model files. Gives 33 landmarks with a visibility score. Weak point: jitter on small or occluded arms. Alternatives are judged with the reliability harness, not by benchmark claims.

## D3. No GPL or AGPL dependencies (accepted, 2026-12-10)
Ultralytics states that use of its YOLO code or models requires either open-sourcing the whole project under AGPL-3.0 or buying an Enterprise License. That would force AGPL on everyone who reuses strokelab. MMPose, which includes RTMPose, is Apache-2.0 and is allowed. Check model weights' licenses separately from code licenses.

## D4. Normalize lengths by upper-arm length in the same clip (accepted)
Makes metrics independent of camera distance and resolution. Cost: L itself carries jitter, and a camera angle that foreshortens the upper arm changes every % L value. Report pixel L in every output so this is visible.

## D5. Stroke axis from the main direction of wrist motion (accepted)
Principal component of wrist minus shoulder during stance, oriented toward the bridge hand. Replaced "image x is forward", which failed on angled camera views (clip 1).

## D6. Final stroke = fastest stroke in a shot (accepted)
Replaced "last stroke before standing up", which picked post-shot movement on clip 1. Known failure: very soft shots. Revisit when contact comes from ball motion (D7).

## D7. Contact = centre of the near-peak speed plateau, until ball detection exists (accepted, temporary)
Pose cannot see the ball. Peak forward speed is close to contact for an accelerating stroke. Backlog B1-9 replaces it with cue ball motion where the ball is visible.

## D8. Run pose in the browser for the public app (proposed)
Video never leaves the device, no server cost, no storage of people's footage. Risk: speed on mid-range phones with 240 fps clips. Decide in Phase 3 from a measured benchmark: frames per second of pose on 3 devices.

## D9. Compare players to themselves (accepted)
No universal "correct stroke". Sensor products that enforce one ideal frustrate players with a pendulum stroke. Reports compare hits to misses and sessions to earlier sessions.

## D10. Hide a metric rather than guess (accepted)
When keypoint noise around a shot is above the limit, show "not measured" and why. A wrong number damages trust and can damage a stroke.

## D11. Shared data is keypoints only, opt-in (proposed)
If an open dataset is built (PRD R10), it stores keypoint CSVs and labels, never video or faces. Contributors opt in per session.

## D12. Thresholds come from labeled data, not from guesses (accepted)
Current flag thresholds in `config.py` are placeholders. Phase 2 sets them from at least 30 labeled shots per group. Until then flags are debug output only.

## D13. Harness names only skills Claude can invoke (accepted, 2026-12-10)
The stroke skills own every automatic gate. They name upstream skills only when Claude can invoke them, written as `plugin:name`. Almost all P-Stack skills are slash-only, so they run when Bruce types them. `tests/test_harness.py` enforces this against the local plugin registry and skips where the registry or plugins are missing, as in CI.

## D14. Hypothesis for generated-input checks (accepted, 2026-12-10)
Segmentation promises phase order on every input, and fixed synthetic clips cannot show that. `tests/test_segment_properties.py` uses Hypothesis (MPL-2.0; its dependency sortedcontainers is Apache-2.0) to generate tracks for the real pipeline. No verifier runs on numpy and scipy code, so the check is bounded, not a proof. See `.claude/skills/verify-segmentation/SKILL.md`.

## D15. GitHub Issues track status, BACKLOG sets order (proposed, 2026-12-10; the #19 note is amended by D35)
Each roadmap phase is a GitHub milestone with objective, scope, exit criteria and verification. Issues hold acceptance criteria, native dependencies and sub-issues. BACKLOG.md keeps the order and links each task to its issue; ROADMAP.md keeps phases and exit checks. A milestone closes when its exit check passes, not when its issues close. Phase 5 has no milestone until the pilot picks its scope. The FastAPI backend issue (#19) was closed because it conflicts with PRD principle 5 and the Phase 3 plan.

## D16. Keypoint cache key (accepted with B1-1, 2026-12-11)
A cached track is reused only when the clip bytes (sha256), perturbation, model name, model file (sha256), pose settings (arm, max_width, num_poses, confidence), MediaPipe and OpenCV versions and the source of `pose.py` and `perturb.py` all match. Any edit to `pose.py` therefore reruns pose: slower, but a stale track can never feed a reliability report. A cache entry that fails `load_track` is ignored with a warning and rewritten. A failed write only warns. The cache lives in `cache/` under the working directory, so the Streamlit app keeps keypoints of uploaded clips there until deleted.

## D17. Perturbed runs report original-frame pixels (accepted, 2026-12-11)
A perturbation changes only what the pose model sees. `extract_track` maps keypoints back to original-frame pixels with the inverse offset and scale, taken from the real transformed frame size. Metrics in % L and degrees do not depend on this choice, since they are unchanged by a shift or a uniform scale. The mapping keeps one raw-track contract, lets the harness compare keypoints across runs in pixels, and keeps overlays and ball detection in the same frame. Time follows the same rule: every track counts frames from 0, `skip3` records its 3-frame offset, and the harness adds the offset when it matches contact times. Approved by Bruce.

## D18. `down50` halves the model input width (accepted, 2026-12-11)
`extract_track` shrinks frames wider than `max_width` (960) before pose. A 50% downscale of the source gave the model the same 960 px on 1080p and 4K clips, so `down50` tested nothing there. `down50` now resizes to half of `min(source width, max_width)`. `up2` still upscales the source 2x before the model's own resize, as RELIABILITY.md says. Approved by Bruce.

## D19. Reliability harness rules (accepted, 2026-12-11)
`strokelab reliability` compares one analysis per perturbation. Rules not fixed by RELIABILITY.md:
- **Contact threshold:** "2 frames and 10 ms" passes only when both hold (approved by Bruce). At 240 fps the frame limit binds (8.3 ms). (Superseded by D30 for below 100 fps.) At 60 fps any 1-frame spread fails (16.7 ms).
- **Matching:** shots match by contact time on the original timeline (`contact_frame + frame_offset`), nearest first, within `reliability_match_window_s` (0.25 s, `config.py`). Unmatched shots are listed as vanished or appeared and the clip fails.
- **Missing values:** a metric that is NaN in every run for a shot is not measured. NaN in some runs but not others fails that metric. A metric not measured on any shot is reported `not_measured`. The clip verdict is `FAIL` on any failure, `INCOMPLETE` with no failure but a metric not measured, else `PASS`.
- **Crop skip:** a crop runs only when the base keypoint box (visible points, original pixels) lies inside the cropped frame. Otherwise it is listed as skipped with the reason.
- **Jitter gate:** elbow and wrist, on in-stance frames outside every detected stroke. Reported with a flag against 1.5% L. It does not change the verdict.
- **Thresholds** live in `reliability.py`, not in `Config`, so a flag cannot loosen them. A test compares them with the table in RELIABILITY.md.
- **Report:** stem, clip hash prefix, fps, settings and numbers only. No paths, keypoints or frames. Runtime is null for a cached run. Exit code 1 unless the verdict is `PASS`.

## D20. Setup check stops at the first failure (accepted, 2026-12-11)
`strokelab check` runs fps, body span (replaced by arm size in D29), side view, arm visibility and jitter in that order and stops at the first failure, so the fix it prints is the one to do next. The four new limits are in `config.py` (`check_min_fps`, `check_min_body_span`, `check_max_axis_deg`, `check_min_arm_visible`); jitter reuses the harness definition and its 1.5% L target. Body span and visibility use in-stance frames. It runs pose on the whole clip first, so a slow clip is rejected only after pose finishes. The first check is on fps from the video header alone, so this order can be revisited if that wait matters.

## D21. Per-shot "Not measured" gating (accepted, 2026-12-11)
For each shot, `metrics.local_jitter_pct` estimates the jitter of the elbow, wrist and head: the median 2D distance between the raw and the smoothed position (the cleaned track) on in-stance frames within 1 s of contact, in % L. The head is the mean of nose and ear. Above `max_local_jitter_pct` (2.0, `config.py`, the starting value from the backlog) the metrics that need that point become NaN and the shot gets a reason in `not_measured`; no visible frames near contact counts as not measurable. Mapping (approved by Bruce): elbow hides `elbow_drop_pre_contact_pct`, `elbow_drop_post_contact_pct` and `forearm_angle_contact_deg`; wrist hides `forearm_angle_contact_deg` and `follow_through_pct`; head hides `head_lift_pct`. Timing metrics, `peak_speed_Lps` and `arm_visibility` are never hidden. A hidden metric raises no rule flag. CLI, overlay and app print "Not measured". The reliability harness reports a metric that is measured in some perturbations and hidden in others as a failure, which is the right signal. The 2.0 limit is untuned: it separates 1 px from 5 px synthetic noise, and real clips have not set it.

Known limits (scientific audit, 2026-12-11):
1. The estimator is a high-pass residual of the Savitzky-Golay smoother, so its scale depends on fps. For white noise it reads 1.09, 0.96 and 0.84 times the per-axis noise at 240, 120 and 60 fps, which makes 2.0% L more lenient at 60 fps. Slow wander, handheld shake and a lagging pose are not seen. The median over +/-1 s is dominated by still frames, not the fast frames the metrics read.
2. It is a third "% L jitter" estimator, next to `jitter` (per-axis std) and the harness (15-frame rolling median). The numbers are not on one scale.
3. Not hidden and not judged: shoulder (enters `follow_through_pct` through the axis position), `peak_speed_Lps` (Bruce's choice), contact time and the timing metrics. Not hidden does not mean validated.
4. The harness drops a shot that is hidden in every run and reports no measured-over-total count, so a spread can look better only because shots were hidden. This needs a D19 amendment before any stable promotion.
5. Real evidence so far: `data/clip1.mp4` reads 0.85 to 1.09% L, so nothing is hidden there. There is no 240 fps clip, no still clip and no independent ground truth.

## D22. Harness reports shots measured over total (accepted, 2026-12-11)
Each metric in a reliability report carries `shots_measured` and `shots_total`, and the Markdown table shows them as `n/total`. A shot counts as measured when its spread could be computed; a shot hidden as Not measured in every run (D21) is not counted, so a spread can no longer improve silently by hiding shots. The verdict rules of D19 are unchanged: the count is reported, not gated. RELIABILITY.md says to compare two runs only when the counts match. Added after the B1-10 scientific audit; a gate on the count needs Bruce's approval.

## D23. One Euro filter is an option, savgol stays the default (accepted, 2026-12-11)
`Config.filter = "one_euro"` smooths keypoints with a One Euro filter (pure NumPy, `signals.one_euro`) instead of Savitzky-Golay. It runs forward then backward over each run without NaNs, so the causal filter's lag cancels, and `beta` is a cutoff increase per L/s using the upper arm length, so it does not depend on image size. Speed and acceleration signals still use Savitzky-Golay derivatives. Parameters (`one_euro_min_cutoff_hz` 2.0, `one_euro_beta` 5.0, `one_euro_d_cutoff_hz` 1.0) are untuned starting values.

Harness comparison on `data/clip1.mp4` (60 fps, one shot, base plus 8 perturbations), worst spread, savgol then one_euro: finish_hold_ms 617 then 133, backswing_ms 67 then 50, forward_ms 67 then 33, tempo_ratio 1.33 then 0.67, pause_ms 17 then 17, elbow_drop_pre_contact_pct 8.7 then 6.6, forearm_angle_contact_deg 13.3 then 14.6, head_lift_pct 4.6 then 6.7, follow_through_pct 14.3 then 20.0; contact_time 1 frame for both. Timing improves, position metrics get no better and two get worse, and every metric except pause still fails its threshold under both. Mixed result on one shot, so the default does not change. Decide after a clip with many shots. The filter is recorded in the report `settings` and selectable with `--filter` on `analyze`, `check` and `reliability`.

Known limits: the speed estimate uses raw minus previous raw samples, as in Casiez et al.; speed is per axis, so the cutoff is not isotropic; the backward pass starts from the forward lag, so the first and last samples of a run (and a run of 2 frames) are biased; the local jitter gate of D21 measures the gap to the active smoother, so its reading depends on this choice.

## D24. Pose model comparison on clip1: heavy is a candidate, default stays full (accepted, 2026-12-11)
Harness on `data/clip1.mp4` (60 fps, 832x464, one shot, base plus 8 perturbations, fresh keypoint cache per model, this laptop, MediaPipe CPU). Pose runtime is seconds per video second, mean over the 9 runs. Worst spread across perturbations, lite then full then heavy:

| Metric | lite | full | heavy |
|---|---|---|---|
| runtime (pose s per video s) | 0.72 | 0.78 | 1.23 |
| elbow_drop_pre_contact_pct | 6.1 | 8.7 | 5.4 |
| forearm_angle_contact_deg | 12.6 | 13.3 | 13.6 |
| head_lift_pct | 4.5 | 4.6 | 2.2 |
| pause_ms | 17 | 17 | 17 |
| finish_hold_ms | 617 | 617 | 183 |
| backswing_ms | 50 | 67 | 83 |
| forward_ms | 33 | 67 | 50 |
| tempo_ratio | 0.60 | 1.33 | 1.00 |
| follow_through_pct | 20.1 | 14.3 | 15.8 |
| local jitter elbow / wrist (% L, base run) | 2.2 / 1.6 | 1.8 / 1.3 | 1.1 / 0.9 |

Shot count was 1 in every run for all three models; contact_time spread was 1 frame for all. All three FAIL overall. Heavy runs at 1.6 times the runtime of full, inside the backlog's 3 times limit, and lowers jitter and the spread of elbow drop, head lift, finish hold, forward time and tempo. It does not improve backswing, forearm angle or follow-through. This is one shot on one 60 fps clip, so the default stays `full`. Heavy is the model to compare again when a clip with many shots exists. Switching the default changes every number and needs Bruce's approval.

## D25. Contact from the cue ball: reported, opt-in as the contact (accepted, 2026-12-11)
`ball.py` finds the cue ball in the frame before the final stroke (nearest near-white Hough circle ahead of the bridge hand, search window in L), cuts a template, and calls the ball resting while the template still matches at its spot (score 0.6, centre within 0.25 diameters). Contact is one frame after the last resting frame, so a cue crossing the ball for a frame before contact does not end the rest early. It is rejected unless it falls between the start and end of the forward stroke, and the ball must leave within 0.3 s after the stroke.

`analyze_video` always looks for it and every shot reports `contact_proxy_frame`, `contact_ball_frame` and `proxy_minus_ball_ms`. `Config.contact_source` stays `"proxy"` (peak speed) by default; `"ball"` uses the ball contact when it was found and falls back to the proxy when not. Switching the default would move every metric measured at contact (forearm angle, elbow drop, forward and backswing times), so it needs Bruce's approval. `analyze_track` without frames (keypoints CSV) has no ball contact.

Evidence: on `data/clip1.mp4` (60 fps, one shot) the ball contact is frame 346, the manifest label is 345 (+/- 1, annotator not blind) and the proxy is 344, so the proxy is 2 frames (33 ms) early and the ball is 1 frame late against the label. One shot on one clip. Known limits: a cue that hides the ball in the last frame before it leaves makes contact one or two frames early; the ball must be visible and about 0.06 to 0.16 L in radius; the search assumes the ball is ahead of the bridge hand on the stroke side.

## D26. Tracked crop is an option, default stays none (accepted, 2026-12-11)
`Config.crop = "track"` runs the lite model on every 4th frame at 480 px to find the player, fills the landmark box across frames, smooths it with a 0.5 s rolling median, adds a 15% margin on every side and gives the pose model a fixed-size window that follows the player (`trackcrop.py`). The window is sized to contain the player in every frame, so a fast-moving player gets a larger window. Keypoints are mapped back to original-frame pixels through the window and any perturbation (D17), and the crop setting is part of the keypoint cache key. `analyze`, `check` and `reliability` do not take a flag for it yet.

Harness on `data/clip1.mp4` (60 fps, 832x464, one shot, base plus 8 perturbations), crop none then track: the window is 469x447 px, so the crop removes only 44% of the width and almost none of the height, because the player is bent over the table with the whole body in frame. Pose runtime 0.78 then 0.97 s per video s. Worst spread: contact_time 1 then 2 frames, elbow_drop_pre_contact_pct 8.7 then 9.5, forearm_angle_contact_deg 13.3 then 19.0, head_lift_pct 4.6 then 7.8, pause_ms 17 then 17, finish_hold_ms 617 then 667, backswing_ms 67 then 50, forward_ms 67 then 50, tempo_ratio 1.33 then 1.12, follow_through_pct 14.3 then 21.7; local jitter elbow and wrist 1.8 and 1.3 then 1.7 and 1.6. No gain on this clip, so the default does not change. The idea pays off when the player is small in a wide frame; clip1 is not that case. Compare again on a wide, far-away clip.

Known limits: MediaPipe's video mode tracks across frames and a moving window can drop the track; the player box counts all landmarks, so a long reach widens the window; the first pass costs about a quarter of a pose pass.

The keypoint cache key now always carries the crop setting, so every existing cache entry is recomputed once. The window is never smaller than `crop_min_share` (0.25) of the frame in each direction, and invalid crop settings raise ValueError.

## D27. Camera shake correction is not built (accepted, 2026-12-11)
B1-12 would estimate the camera translation from background features outside the player and subtract it from the keypoints. Measured on `data/clip1.mp4` (60 fps, 832x464, one shot, 9.8 s, handheld or table-mounted at an angle, not a tripod): Lucas-Kanade on up to 400 background corners in the right 60% of the frame (away from the player), median translation per frame, cumulative, high-passed with a 1 s moving average (re-measured by a second reviewer with the same result). Per-frame translation std is 0.20 px in x and 0.04 px in y. The camera ends 35 px away in x and 3 px in y (range 41 px and 3.6 px). High-pass shake std is 1.11 px in x (1.9% L) and 0.14 px in y (0.24% L), with L = 58 px.

A constant translation changes no metric: every metric that compares points (forearm angle, forward position `u`, speed, follow-through, all timings) is a difference, and so are the elbow-drop and head-lift windows and the stance mask. What can change them is shake that varies in time and in y between the compared frames. That is 0.24% L as a standard deviation over the clip, against the keypoint jitter on the same clip: 1.84% L (elbow) and 1.29% L (wrist) by the harness estimator (`reliability.jitter`, base run, D19) and 0.85 to 1.09% L by the local estimator near contact (D21). So the vertical shake is about a quarter to a seventh of the jitter, and correcting it could not show a lower jitter or smaller spreads in the harness. The x shake (1.9% L) does not matter for the same reason: it moves wrist and shoulder equally.

The backlog's done-when ("harness on a handheld clip shows lower jitter") cannot be met: `data/` has one clip, and the item is optional by its own wording. This is one clip, so the decision is conditional. Rotation, zoom and rolling-shutter wobble are not covered by a translation anyway. Reopen B1-12 if a handheld clip shows time-varying vertical shake above about 1% L.

## D28. The setup check measures the real frame rate (accepted, 2026-12-11)
`strokelab check` read only the fps in the file header, so a 60 fps clip re-encoded to 240 fps passed the fps check. A file Bruce supplied as a 240 fps clip (`VIDEO-2026-03-25-..._240fps.mp4`, 2357 frames, 832x464, 9.8 s) is the same scene and length as `data/clip1.mp4` with every frame repeated four times: 74% of consecutive frame pairs inside moving stretches were identical, and the difference pattern repeated every 4 frames. Such a file usually comes from a messaging app that re-encodes a Slo-mo clip.

`distinct_frame_rate` reads the first 4 s (`check_probe_s`), shrinks frames to 208x116 gray and takes the mean absolute difference of consecutive pairs. A file that repeats every frame k times has a periodic signature: of every k consecutive pairs one has changed (difference above `check_repeat_diff` = 0.02) and k-1 have not. For k from `check_max_repeat` (6) down to 2 it counts, per phase, the pairs that changed, and reports a repeat factor k when the most changed phase has at least `check_repeat_min_pairs` (10) changed pairs and no other phase has more than `check_repeat_leak` (0.2) of that count. The live phase is compared with the others by count, so quiet stretches in the content (a player standing still at the start, pauses) do not hide the repeats; the largest k wins because a 4x file also looks like a 2x file. The real rate is the header rate divided by k. Slow genuine motion (every pair changes a little, all phases alike) and a still scene (no pair changes) have no such structure, so neither is taken for repeats; a still or unreadable file gives None. With no repeat pattern the header rate is returned. `check_video` runs it before pose; below `check_min_fps` (and, since D30, whenever frames are repeated) the check stops with a `frame_rate` failure and the fix sentence, and pose is not run. Otherwise a passing `frame_rate` line follows the header check.

A first version counted the share of near-identical pairs inside moving stretches. A reviewer showed it reads a genuine 240 fps file with a slow phase before a fast stroke as 86 fps (the mean over the whole frame is diluted by the static background), which would have blocked a good clip. The periodic signature replaces it.

Evidence: the repeated-frame file reads 60 fps (header 240) and `data/clip1.mp4` reads 59.96 fps. A video built from clip1 by interpolating 4 distinct frames per source frame (a stand-in for genuine 240 fps, same noise) reads 240. Synthetic tests cover repeat factors 2, 3, 4 and 6 found exactly, every frame distinct, a genuine 240 fps clip with a slow phase, a still video and an unreadable file. Two later reviewers found that a share-based rule (0.8, then 0.3 of the live phase's own pairs) let a repeated clip with a still lead pass, the second time a clean 3 s or longer still lead inside the 4 s probe; the count-based rule fixes both and is covered by tests (still leads of 45 and 200 content frames, pauses, k=2 to 6, a clip too short to judge) and by repeated x4 clips with a clean 3 s and 3.5 s still lead (60 fps each). Mains flicker at 100 and 120 Hz (3% gain) on slow motion does not fire. Known limit: a codec that pulses every 4 or 8 frames (GOP 4 or 8 with B-frames at a low bitrate, an exotic or messaging re-encode) can make a genuine 240 fps clip read as 120 or 60 and fail the check; phone encoders use a GOP of about one second and were not seen to fire. When no repeat pattern is found the line says so instead of reporting a measurement. Known limit: a perfectly periodic sub-pixel oscillation (period 4 frames, 0.3 px) reads as 120 fps; real strokes and mains flicker are not that regular. Not validated on a genuine 240 fps phone file, because none exists yet. The values are untuned starting values.

The `body_span` question that was left open here is resolved by D29.

## D29. The setup check measures the upper arm in pixels, not the body span (accepted, 2026-12-11)
The `body_span` check measured nose to the lower of wrist and hip as a share of frame height, with a limit of 50%. On `data/clip1.mp4` (player bent over the table, in stance) it read 6.3%, because a bent player's nose is close to hip height, so the check measured posture, not size. Other measures on the same frames were also far below 50%: keypoint box height over frame height 19%, box width over frame width 24%, upper arm over frame height 12.7%. The limit did not fit this view either.

It is replaced by `arm_size`: the median upper arm length L in pixels, times `min(1, max_width / frame width)` (the pose model sees frames shrunk to `max_width`), must be at least `check_min_arm_px` = 60. The 60 comes from the keypoint noise measured on clip1, about 0.9 px (clip1 is 832 px wide, below `max_width`, so its 58 px and this noise are both in the pose model's input pixels) (1.3 to 1.8% L at L = 58 px), divided by the 1.5% L jitter target of the harness: 0.9 / 0.015 = 60 px. Bruce chose this option on 2026-12-11. On clip1, L is 58 px, so it fails by 2 px, in line with its own jitter (1.84% elbow, above the 1.5% target). One clip set the number, so the value needs recalibrating when more clips exist; clips with the player larger in the frame pass it. The `jitter` check still gates the measured noise, so `arm_size` only tells the user early, with a fix sentence (move closer, film at 1080p), that the player is too small.

## D30. 60 fps is the supported frame rate (accepted, 2026-12-12)
Bruce can record at 60 fps at most, so the product targets 60 fps and does not wait for 120 or 240 fps clips. Four changes. `check_min_fps` goes from 120 to 59 (a 59.94 or 59.96 file is a 60 fps file), so the setup check accepts 60 fps. The low-fps warning in `analyze` uses the same limit instead of 100. (D19 said any 1-frame spread fails at 60 fps; D30 supersedes that.) A file whose header rate is higher than its distinct frame rate (repeated frames) now fails `frame_rate` whatever the rate, because analysis would run at the header rate. The harness contact-time limit stays "2 frames and 10 ms" from 100 fps, and below 100 fps (where one frame is already more than 10 ms, 16.7 ms at 60 fps) it is 1 frame and the old rule left no room at 60 fps (only a spread of 0 frames passed). The 240 fps recording advice in RECORDING.md and B0-1 is replaced by 60 fps. Not changed: the other pass thresholds. `backswing_ms` and `forward_ms` (25 ms) cannot pass at 60 fps once the spread is 2 frames (33.3 ms), and `pause_ms` (40 ms) allows 2 frames; whether to keep them is open for Bruce (settled by D32). Metrics that fail on `data/clip1.mp4` at 60 fps (elbow drop, forearm angle, head lift, finish hold) stay experimental. The 1-frame rule is untuned: one clip with one shot. The "stable" criterion in METRICS.md and the Phase 1 exit check in ROADMAP.md now ask for 60 fps sessions instead of 240 fps, on Bruce's instruction to move everything to 60 fps; the thresholds themselves are unchanged.

## D31. Model and filter comparison at 60 fps: measured, defaults unchanged (recorded, 2026-12-12)
Harness on `data/clip1.mp4` (59.96 fps, 1 shot, 9 perturbations, `crop` none, `contact_source` proxy), worst spread per metric (limit in brackets):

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
| contact frames (1) | 1 | 1 | 1 | 1 |

Jitter (elbow, wrist, % L): 1.84, 1.29 (default); 1.68, 2.16 (full+one_euro); 1.10, 0.88 (heavy+savgol); 1.21, 1.19 (heavy+one_euro). `heavy+one_euro` is best on 6 of 10 metrics and would pass head lift and finish hold, but it is worse than the default on pause and follow-through, and no configuration passes elbow drop, forearm angle, backswing or forward. One shot is a measurement, not a validation. No default changes. Bruce decides after a 60 fps clip with many shots; the runtime cost of `heavy` was 1.6x in D24.

## D32. Duration limits of backswing and forward allow 2 frames at low fps (accepted by Bruce, 2026-12-12)
`backswing_ms` and `forward_ms` have a 25 ms limit (RELIABILITY.md). At 59.96 fps one frame is 16.7 ms and two frames are 33.4 ms, so any 2-frame disagreement failed and the metrics could not pass on a 60 fps clip once the spread was 2 frames. The limit is now the larger of 25 ms and 2 frames, (`DURATION_MAX_FRAMES` in `reliability.py`); in practice it changes only clips under 80 fps, because from 80 fps two frames are at most 25 ms. `pause_ms` (40 ms) is unchanged. On `data/clip1.mp4` the default configuration spread was 66.7 ms (4 frames) for both, so they still fail there; the change does not hide that. Untuned: one clip with one shot.
`tempo_ratio` (backswing over forward, limit 0.3) is unchanged, so a clip can still fail it when the forward time moves by 2 frames.

## D33. RTMPose is an optional second pose backend, MediaPipe stays the default (accepted by Bruce for the dependencies, 2026-12-12)
`Config.backend` is `"mediapipe"` (default) or `"rtmpose"`, and `analyze`, `check`, `jitter` and `reliability` take `--backend`. `pose_rtmpose.py` runs rtmlib's YOLOX person detector and RTMPose (body7 weights, COCO-17 keypoints) on ONNX Runtime, CPU. `--model` picks the size: lite, full and heavy are rtmlib's lightweight (RTMPose-s), balanced (RTMPose-m) and performance (RTMPose-x) modes. It yields the same `detect(rgb, ts_ms)` as the MediaPipe model, so `extract_track` writes the same columns and the pipeline does not know which backend ran. The cache key carries the backend, the SHA-256 of both ONNX files, the rtmlib and onnxruntime versions and the module code, so tracks of the two backends never mix.

Licenses: rtmlib 0.0.16 is Apache-2.0 and onnxruntime 1.32.0 is MIT (package metadata); rtmlib pulls tqdm (MPL-2.0 and MIT). No GPL or AGPL. Both are optional, in `requirements-rtmpose.txt`, imported only when the backend is used; without them the backend stops with "pip install -r requirements-rtmpose.txt". The weights download from download.openmmlab.com at first use (rtmlib falls back to a Hugging Face mirror) into `rtmlib/` under `STROKELAB_MODEL_DIR`. The license terms of the weights and of the body7 training datasets are not verified. Before shipping the backend to users, check them. The download is checked against pinned SHA-256 values for the `full` model only (see the pinning follow-up below).

Mapping, COCO to MediaPipe index, sides are the person's own in both: nose 0 to 0, left and right eye 1, 2 to 2, 5, ears 3, 4 to 7, 8, shoulders 5, 6 to 11, 12, elbows 7, 8 to 13, 14, wrists 9, 10 to 15, 16, hips 11, 12 to 23, 24, knees 13, 14 to 25, 26, ankles 15, 16 to 27, 28. Every point the track uses has a COCO counterpart. The MediaPipe points COCO lacks (inner and outer eyes, mouth, hand and foot points) and any non-finite keypoint are NaN with visibility 0.0, never filled. Visibility is the RTMPose SimCC score clipped to [0, 1]; it is a confidence, not a calibrated probability, so `min_visibility` (0.5) means something different here and is untuned for this backend. When the detector finds nobody the frame has no pose (rtmlib would otherwise pose the whole frame). Every detected person is posed and the largest is kept, so `num_poses` does not apply. Each frame is independent: MediaPipe's video mode tracks across frames, RTMPose does not. YOLOX gets BGR as rtmlib feeds it; RTMPose gets RGB, because its SDK `pipeline.json` normalizes with `to_rgb: true` (on 43 frames of clip1 the swap changed the mean score by less than 0.01). The `arm_size` check (D29) still measures pixels at `max_width`, while RTMPose sees a 256x192 crop (lite and full; heavy uses 384x288) around the person, so that check means less for this backend.

Harness on `data/clip1.mp4` (59.96 fps, 589 frames, 1 shot, base plus 8 perturbations, `crop` none, `contact_source` proxy, `filter` savgol, `model` full, fresh cache, this laptop, CPU), worst spread per metric (limit in brackets), against the MediaPipe full+savgol default from D31:

| Metric | MediaPipe full (D31) | RTMPose-m |
|---|---|---|
| elbow drop % L (3) | 8.68 | 8.93 |
| head lift % L (3) | 4.63 | 6.73 |
| finish hold ms (80) | 617 | 917 |
| backswing ms (25, or 2 frames) | 66.7 | 66.7 |
| forward ms (25, or 2 frames) | 66.7 | 33.4 (pass) |
| pause ms (40) | 16.7 | 33.4 |
| forearm deg (3) | 13.3 | 13.2 |
| follow-through % L (5) | 14.3 | 18.1 |
| tempo ratio (0.3) | 1.33 | 1.07 |
| contact frames (1) | 1 | 1 |
| jitter elbow / wrist % L (base run) | 1.84 / 1.29 | 0.69 / 0.81 |
| pose runtime, s per video s | 0.78 (D24) | 12.3 (mean of 9 runs) |

Shot count was 1 in every run. Verdict FAIL, as for MediaPipe. RTMPose lowers the harness jitter to about half and passes forward time, but it is worse on head lift, finish hold, pause and follow-through, no better on elbow drop, forearm angle or backswing, and 16 times slower on this CPU. Lower jitter did not give smaller spreads across perturbations on this clip. One shot on one clip is a measurement, not a validation. No default changes; switching would change every number and needs Bruce's approval.

Review follow-ups for D33: the report header now prints the backend. `crop=track` with `backend=rtmpose` is untested and not reachable from the CLI, so it is not supported. `forward_ms` passes at exactly 2 frames (33.356 against 33.356 with the 1e-6 slack), so it has no margin. Before this backend ships to users: verify the terms of the weights and of the body7 and halpe datasets, and pin the ONNX SHA-256 in code (rtmlib downloads with `check_hash=False` and may fall back to a mirror). Pinning is done for `full` only, see below. The plan asked for a `PoseBackend` protocol; the code uses a duck-typed `detect` callable instead, which is enough for two backends.

Pinning and split follow-up for D33 (2026-12-12). `pose_rtmpose.PINNED_SHA256` holds the SHA-256 of the two `full` files rtmlib extracts: `yolox_m_8xb8-300e_humanart-c2c7a14a.onnx` (3dea6513...5f23) and `rtmpose-m_simcc-body7_pt-body7_420e-256x192-e48f03d0_20230504.onnx` (5c0a4bf6...3e3c). They were computed from the files this laptop downloaded from OpenMMLab; they pin what was downloaded, not an official OpenMMLab checksum, which was not checked. `ensure_models` verifies every file after download or reuse. A mismatch raises `ValueError` naming the file, the expected and the actual hash and says to delete the file; nothing is deleted automatically. `lite` (yolox_tiny, RTMPose-s) and `heavy` (yolox_x, RTMPose-x) are NOT pinned: they were never downloaded here, so no hash is invented, and `ensure_models` warns "not pinned" for them. Pin them after a download whose source is trusted. The license terms of the weights and of the body7 and halpe datasets remain UNVERIFIED.

`pose.py` was split: the MediaPipe code (`ensure_model`, `MODEL_URL`, `POSE_CONFIDENCE`, model building and its cache-key settings) moved to `pose_mediapipe.py`, which has the same `settings(cfg)` and `pose_model(cfg)` as `pose_rtmpose.py`. `pose.py` dispatches once, in `_backend(cfg)`, for both the cache key and the detector. `pose.ensure_model` and `pose.POSE_CONFIDENCE` no longer exist; callers and tests use `pose_mediapipe`. Behavior is unchanged: on a 40-frame cut of `clip1` with MediaPipe full, the CSV of `extract_track` has the same SHA-256 before and after (e36cf579...b37b03). Caches ARE invalidated once: the cache key hashes `pose.py` (`pose_code`) and the moved code changed that file, and the MediaPipe key part now also hashes `pose_mediapipe.py` (`mediapipe_code`, as `rtmpose_code` does for RTMPose). Old keypoint caches miss once and are recomputed; they are not read wrongly.

## D34. Baseline on four more 60 fps clips: defaults fail, one_euro looks best, defaults unchanged (recorded, 2026-12-14)
Bruce supplied 12 clips (`data/VIDEO-2026-03-25-*.mov`, 59.96 fps, 832x464 or 464x832, no hit/miss labels, not in `data/manifest.json`). `check --arm right`: `15-59 2`, `15-59 4`, `15-59 5` and `16-00 4` pass. Seven fail `arm_size` (upper arm 28.7 to 58.4 px, need 60) and `16-00 6` fails `side_view` (24 deg, limit 20). One of the seven, `16-00 5` (58.4 px), has the same sha256 as `clip1.mp4`: the clip1 baseline of D31 was measured on a clip that fails `arm_size`, and six of the seven are new files. The harness ran on the four that pass (7 shots as detected in the base run: one clip of 23.8 s with 4 detected shots, three clips with 1; on the 4-shot clip the default run detects 2 to 4 shots across its perturbations and `shot_count_ok` is false). Reports of the default configuration: `reports/reliability/VIDEO-2026-03-25-*.md`. Verdict FAIL on all four; 0, 2, 5 and 4 of the 10 metrics pass.

Mean of the worst spread over the three one-shot clips, limit in brackets (this is repeatability, not accuracy):

| Metric | full+savgol (default) | full+one_euro | heavy+savgol | heavy+one_euro |
|---|---|---|---|---|
| contact time frames (1) | 0.67 | 0.33 | 1.00 | 1.00 |
| elbow drop % L (3) | 6.59 | 2.31 | 5.59 | 2.73 |
| forearm deg (3) | 11.61 | 6.86 | 11.45 | 14.77 |
| head lift % L (3) | 3.13 | 2.51 | 2.95 | 2.35 |
| pause ms (40) | 44.5 | 38.9 | 50.0 | 27.8 |
| finish hold ms (80) | 662 | 217 | 706 | 122 |
| backswing ms (33.4) | 72.3 | 33.4 | 94.5 | 55.6 |
| forward ms (33.4) | 33.4 | 16.7 | 61.2 | 27.8 |
| tempo ratio (0.3) | 0.88 | 0.53 | 1.17 | 0.58 |
| follow-through % L (5) | 12.7 | 10.0 | 17.4 | 19.2 |

`full+one_euro` has a lower worst spread than the default on all 10 metrics and the lowest of the four on 7 (contact time, elbow drop, forearm angle, backswing, forward, tempo, follow-through); `heavy+one_euro` is lowest on head lift, pause and finish hold; `heavy` alone is lower than the default on elbow drop, forearm angle and head lift and higher on the other six of the nine tabulated metrics. This agrees with D31 on `clip1`. Three cautions:

- The shot count changes with the configuration on the 4-shot clip (4, 3, 2 and 2 shots in the base run), so counts of passing metrics are not comparable across configurations.
- `reliability.jitter()` uses the in-stance frames outside every stroke and hold. With `one_euro` the finish hold of stroke 3 on `15-59 4` runs to the 2 s cap (`hold_end` frame 286, against 185 with savgol), which leaves 14 stance frames to measure jitter on, against 146. The jitter number is therefore not comparable across filters, and a `check` with `one_euro` can fail on too few frames.
- `finish_hold_ms` is set by the 0.3 L/s still threshold and the 2 s cap, not by the player: savgol noise ends the hold early, `one_euro` hits the cap. Its definition needs Bruce's decision before the number means anything.

No default changes. No clip has labels, so nothing here says which configuration is more accurate. RTMPose was not rerun (about 16 times slower, weights licence unverified). Commands: `python -m strokelab reliability <folder> --arm right [--filter one_euro] [--model heavy]`. Only the default-configuration reports are committed. The other three columns, the shot counts per configuration and the `hold_end` and stance-frame numbers come from harness runs on 2026-12-14 on the same four clips (sha256 prefixes in the reports) with the code of main at bcbd867; those runs are not committed, so treat the ranking as tentative. It rests on three one-shot clips, with 8 or 9 perturbations each (`crop_l` skipped on some), and gaps such as 2.31 against 2.73 have no uncertainty estimate.

## D35. Open practice platform first, stroke analysis behind the science gate (accepted by Bruce, 2026-12-14)
**Direction.** strokelab becomes an open-source practice platform for pool players. Track A, the practice platform, ships first: an open drill library, drill sessions scored by hand, and progress over time. It is a free alternative to paid drill apps; yearly plans on the US App Store, in USD, seen 2026-12-14: "WPB: Pool Training & Drills" $59.99, Cueist $95.90, and DrillRoom Pro $39.99 (a 2021 figure; the current listing shows no price). Track B, stroke analysis, keeps the Phase 1 and 2 science work and joins the web app only when its metrics pass the gates in [RELIABILITY.md](RELIABILITY.md). Track A does not depend on any stroke metric. Drill sessions that are filmed can also give Phase 2 its hit and miss labels (#34), because each attempt carries a time from the session start; matching an attempt to a filmed shot is a Phase 2 task, not a Track A promise.

**Stack.** One repository:
- `web/`: Vue 3 + Vite single-page app, TypeScript, built as static files, installable as a PWA and usable offline. Sessions live in IndexedDB on the device (library: Dexie, to be confirmed at install).
- `api/`: FastAPI on Python 3.11 with PostgreSQL 16, SQLAlchemy 2 and Alembic, driver `asyncpg`. It serves the drill library and stores opt-in pseudonymous session summaries (below), and serves the metric status. It never receives video or images; in v1 it also receives no keypoints, and keypoint donation (PRD R10, D11) would need its own decision and channel. It does not import `strokelab/` in v1, which would pull in MediaPipe and OpenCV.
- `drills/`: the drill library as versioned JSON files with a JSON Schema, checked in CI. Drills change only by pull request; `api/` loads them from `drills/` on deploy.
- `strokelab/`: the Python pipeline stays the reference implementation and runs the reliability harness.
Pose in the browser stays as planned in D8 and the Phase 3 target architecture: `@mediapipe/tasks-vision` in a Web Worker, running mode `VIDEO`; the MediaPipe guide states that the web has no `LIVE_STREAM` mode.

**No accounts in v1.** Sessions stay on the device. Accounts and sync are a later decision, taken only after real users ask for them.

**Opt-in pseudonymous statistics (Bruce, 2026-12-14).** Off by default. When a player turns it on, the app sends one summary per finished session with exactly these seven fields: `install_id` (random UUID created on the device), `drill_id`, `drill_version`, ISO `week`, `attempts` (absent for `run_until_miss`), `made` and `score`, where exactly one of `made` and `score` is set (`made` for `made_of_attempts`, `score` for `points` and `run_until_miss`). No name, email, free text, video, image, keypoints or exact time. The install id is a pseudonym, so the app never calls this data anonymous. Turning it off stops sending; a "delete my data" action removes the rows of every install id the app has held (below). Export includes the install ids and the setting. The app keeps a list of every install id it has held: import adds the imported ids to that list, uses the imported id only if this device has never sent statistics, and "delete my data" sends every id in the list, in batches of at most 20 per request, so no row is left that the player cannot delete. This is what makes the Track A return rate and per-drill difficulty measurable, and it is the job PostgreSQL has in v1.

**Statistics: storage and logging.** The statistics table has exactly the seven fields above, a check that exactly one of `made` and `score` is set, and a random UUID key; no server timestamp, serial id or IP column. Access logging is off for `/v1/stats/*`, and request bodies are never logged. Logs of the hosting provider are outside our control; the privacy note says so and names the host.

**Statistics: abuse model for v1.** The routes are unauthenticated, so rows can be forged with fresh install ids. The server checks that the fields set match the drill's scoring (`made` for `made_of_attempts`, `score` for `points` and `run_until_miss`, `attempts` absent only for `run_until_miss`) and checks ranges (all counts at least 0, `made` at most `attempts`, `attempts` and `score` at most 1000, a known `drill_id` and `drill_version`, a week within the last 8), and limits requests per client address in memory only, never stored. Deleting another player's rows needs their UUID, which cannot be guessed. The return rate is therefore indicative, not proof: the stop rule reads it together with the pilot survey.

**Alternatives rejected.**
- Next.js (the earlier Phase 3 plan, #20): a local-first single-page app needs no server rendering, and a static export disables server features anyway. Vue 3 + Vite gives the same static output with less framework surface.
- Next.js full-stack (route handlers and Prisma): needs a Node server for the API and moves the backend away from the language of the science code.
- Flask: also Python, but needs extra packages for request validation and OpenAPI, which FastAPI has built in.
- Java Spring Boot: adds a third language next to Python and TypeScript.
- Server-side video analysis: costs storage and compute, and moves faces off the device, against PRD principle 5.

**Relation to earlier decisions.** D15 recorded closing the FastAPI backend issue (#19) because it conflicted with PRD principle 5 and the Phase 3 plan. That backend was to receive video; the `api/` here never does, and the Phase 3 plan is changed by this decision. D2 calls MediaPipe Apache-2.0: that is the code; the licence of the `.task` model files is unconfirmed (risk below). D8 (pose in the browser) and D11 (shared data is keypoints only, opt-in) are unchanged. D12 still applies: rule flags stay debug output until labelled data sets them.

**Boundaries, enforced in code rather than prose.**
- API surface: the deployed app sets `openapi_url`, `docs_url` and `redoc_url` to None, and CI writes `app.openapi()` to `api/openapi.json`, which is the shared document. A test walks `app.routes` and fails if any route is not a plain `APIRoute` (no mounts, websockets, sub-apps or the default documentation routes); if any method is not GET or HEAD, except `POST /v1/stats/sessions` and `POST /v1/stats/delete`; if any endpoint takes a raw `Request`, a file or form parameter, or a body typed as `dict`, `list` or `Any`; if a GET route accepts a path or query parameter outside its allowlist; if the statistics request model's fields differ from the seven-field allowlist, if the delete request model has any field other than `install_ids` (1 to 20 UUIDs), or if either allows extra fields; or if the statistics table's columns (from SQLAlchemy metadata) differ from the allowlist plus its UUID key. A second test sends a 2 KB + 1 byte body and expects rejection.
- Metric status: one machine-readable file, `docs/metric_status.json`, lists each metric key with its status. A test fails when it disagrees with the status table in [METRICS.md](METRICS.md); a metric with no entry counts as hidden. `api/` serves it at `GET /v1/metric-status` and is deployed separately from `web/`. The web app shows a metric outside the debug view only when its entry is `stable`, and on each start with a network it fetches that route, so a metric demoted after release disappears without a new web release. Until Phase 3 no metric is shown at all (#93).
- Couplings that exist on purpose: `web/` bundles `drills/` at build time for offline use. `web/` and `api/` share only the OpenAPI document and the drill JSON Schema.

**Risks found before writing code (2026-12-14).**
- Safari can delete script-written storage, IndexedDB included, when a site has not been used for 7 days of Safari use; web apps added to the Home Screen are reported to be exempt, with no formal WebKit guarantee. v1 therefore must ask for persistent storage (`navigator.storage.persist()`) on each start, suggest installing to the Home Screen, and offer export and import of all sessions as a JSON file.
- Psycopg 3 is LGPL-3.0 according to its package metadata. D3 bans GPL and AGPL; LGPL is not banned but is avoided to keep the dependency set permissive: use `asyncpg` (Apache-2.0). Record both licences from package metadata when `api/` is created.
- Drill content can be copyrighted. Billiard University exams, the Video Encyclopedia of Pool Practice and the drills inside paid apps are not reusable without permission. The library accepts only original drills (CC BY 4.0) or drills from a CC0 source; each drill file names its author, source and licence, and a contribution statement confirms originality.
- The drill data needs its own licence, separate from Apache-2.0 for code. Decided: CC BY 4.0, accepted by Bruce on 2026-12-17, text in `drills/LICENSE`; a drill taken from a CC0 source keeps CC0 (#91, `drills/README.md`).
- The licence of the MediaPipe `.task` model files is not stated where we looked (code and samples are Apache-2.0). The web app loads the model from Google's published URL at run time and does not redistribute it until the terms are confirmed.
- caniuse lists Safari support for `VideoDecoder` from iOS 16.4 and `requestVideoFrameCallback` from 15.4, and WebKit bug reports describe frames out of order with B-frames and inexact `mediaTime` on iOS. Timing metrics depend on exact frame times, so Track B must measure this on real devices before trusting browser timing (part of the D8 benchmark, #37).
- Opt-in statistics are personal data in some laws because the install id is a pseudonym. Keep the field list above, publish a short privacy note in the app before the toggle ships, and keep deletion working.
- On iOS, a Home Screen web app is reported to keep storage separate from Safari, so a player who installs after using the site in Safari starts with an empty app. The app shows the Home Screen prompt before the first session, and export and import carry the sessions, the install ids and the statistics setting across.

**Licences to check when each package is added** (CLAUDE.md): Vue, Vite, vite-plugin-pwa, Dexie, Vitest, Playwright, FastAPI, Pydantic, SQLAlchemy, Alembic, asyncpg, PostgreSQL, the JSON Schema validators. Record each in this file. No GPL or AGPL.

**What changes in the docs.** PRD gains the practice-platform requirements (R11 to R17) and principles 7 and 8. ROADMAP gains Track A with its own exit checks; Phase 3 becomes stroke analysis inside the same Vue app; Phases 4 and 5 serve both tracks. ARCHITECTURE gets the repository layout and the drill and session contracts. BACKLOG gets a Track A section.

## D36. Drill contract version 1: schemas in schemas/, cross-field rules in tools/drillcheck.py (accepted with A1-1, 2026-12-17)
The drill, session and export contracts from [ARCHITECTURE.md](ARCHITECTURE.md) are JSON Schemas (draft 2020-12) in `schemas/`, not in `drills/`: they are code under Apache-2.0, while `drills/` holds only data under CC BY 4.0 or CC0, so one folder has one licence. A JSON Schema cannot check references between fields, so `tools/drillcheck.py` adds them: unique ball and zone ids, zones inside the 8 by 4 surface and not empty, `frozen_to` naming a rail or another ball, the cue ball listed only when its placement is `fixed`, targets and `cue_targets` and the points table naming known balls and zones, `order` without repeats or unknown balls, `attempts` and `reset` per scoring mode, and in a library the file name (`<id>.json`, `archive/<id>@v<version>.json`), unique id and version, and no archived version newer than the current one. Schema errors are reported first; the cross-field rules run only on a drill that passes the schema, so they never see a malformed shape. `tests/test_drills.py` has a broken example per rule and runs in the existing CI baseline through pytest, so no workflow change is needed. Each of 35 single-rule mutations of `tools/drillcheck.py` makes a test fail, and the drill tests pass on Python 3.10 and 3.12 (checked 2026-12-17). Times are checked by a pattern (ISO 8601 with valid month, day, hour, minute, optional milliseconds as written by `toISOString`, and a UTC offset) and then parsed, so a day that does not exist in its month, such as 30 February, is an error. Ids are checked as UUID version 4. No format plugin is needed.

Python and the browser must agree on what is valid, so the checker departs from plain JSON Schema in three places: a pattern must match the whole string (Python's `$` also matches before a final newline, ECMAScript's does not); an integer must not be written as a float such as `2.0` (stricter than the browser on purpose, since `JSON.parse` cannot tell `2.0` from `2`, but file names need a real integer); and `NaN` and `Infinity` are rejected because they are not JSON.

Contract details settled while fixing the A1-1 review (2026-12-17), following the wording of ARCHITECTURE.md: a zone id may not equal a ball id or a placement name, so every reference has one meaning; `frozen_to` is a rail (`head`, `foot`, `left`, `right`) or another ball, and no distance check is made yet because it needs a tolerance; each object ball has at most one target; a drill may have no target ball if it has a cue target, which allows lag and position drills with no object ball at all; `each_run` is only for `run_until_miss`; a session's `score` and `ended_at` are absent while it is unfinished; the export names the current install id; versions that were never published need no archive file. Bruce can change any of these before the first drill is published, without a schema version bump.

Added before any drill was published (2026-12-18, Bruce): a fourth scoring mode, `progressive`, from the progressive practice method of Bob Jewett (Billiards Digest, December 1992; credited in ARCHITECTURE.md). Drill research for A1-2 found it in Billiard University Exam I and in the PBIA drill guide, and an app can run it better than paper: it moves the level, records it and shows the player's 50% point over time. A level needs to list only what differs from the base layout, so a ladder of ten distances stays short. A level entry replaces the base entry with the same id, and a level with no entries plays the base layout. The checker rejects levels or a progression on other modes, a missing or out-of-range start, steps outside 1 to 3, a reset other than `each_attempt`, duplicate labels, two levels that play the same layout, a level that changes an id twice, unknown balls or zones, `frozen_to` in a level naming itself or an unknown ball, and level zones that are empty or off the surface. Each of 31 single-rule mutations is caught: 21 of these rules in the checker and 10 of the level, start, step and session level bounds in the schemas (2026-12-18). Known v1 limits: a level cannot change the cue ball placement, a target pocket or the set of balls; the web import checks the session rules that need the drill (ARCHITECTURE.md).

Dependency: `jsonschema` 4.26.0 (MIT) with `referencing` (MIT, imported directly, so also named in `requirements.txt`), `jsonschema-specifications` (MIT), `rpds-py` (MIT) and `attrs` (MIT), from PyPI metadata on 2026-12-17. It was already installed through Streamlit's Altair; `requirements.txt` now names it.

## D37. The web app shell: Vue 3, Vite, PWA, pinned versions (accepted with A1-3, 2026-12-17)
`web/` is a Vue 3 single-page app built by Vite into static files, with a service worker from `vite-plugin-pwa` that precaches the app and the drills bundled from `../drills` at build time, so it loads offline after the first visit. Versions are pinned exactly in `web/package.json`: vue 3.5.47, vite 8.4.4, @vitejs/plugin-vue 6.1.1, vite-plugin-pwa 2.0.0, typescript 6.0.3, vue-tsc 3.4.3, vitest 5.1.2, @playwright/test 1.66.0, @types/node 24.19.5 (Node 22.12 or newer).

TypeScript 6.0.3, not 7.1.2: TypeScript 7 is the native compiler, and `vue-tsc` reaches it only through a TypeScript 6 API bridge (vuejs/language-tools docs, checked 2026-12-17). TypeScript 6 is inside `vue-tsc`'s supported range with no bridge.

Not added yet, because nothing uses them: Dexie (A1-4 stores sessions), jsdom and @vue/test-utils (component tests come with A1-4; jsdom 31 also needs Node 24.15 or newer).

Licences, from npm registry metadata and `package-lock.json` on 2026-12-17: all direct packages are MIT or Apache-2.0 (TypeScript and Playwright). The lock has 442 packages, including optional binaries for other platforms: 385 MIT, 13 ISC, 12 MPL-2.0 (lightningcss and its platform binaries, a build tool; file-level copyleft, as for Hypothesis in D14), 11 Apache-2.0, 9 BlueOak-1.0.0, 5 BSD-2-Clause, 5 BSD-3-Clause, 1 CC-BY-4.0 data package and 1 `(MIT OR CC0-1.0)`. `npm run licences` (`web/scripts/check-licences.mjs`) reads every lock entry, installed or not, and fails on a GPL or AGPL licence (SPDX ids and the GNU names), on `UNLICENSED` or `SEE LICENSE IN`, or on a missing licence; it runs in CI. An allowlist would be stricter than D3 and is left to Bruce. `workbox-build` pulls a deprecated `glob` 11.1.0; it runs only at build time.

Checks: Vitest unit tests (drill sorting; the bundled drills equal the files in `drills/`; the licence rule; a boundary test that resolves every quoted relative path in a `web/src` file, whatever the import syntax, and fails when one lands in `api/` or `strokelab/`, except the shared `api/openapi.json`; local paths such as `./api` stay allowed); `vue-tsc` type check; and Playwright on a Pixel 7 viewport: with the network off after the first visit the app loads and shows every bundled drill (or the empty state when there are none), and the page links its manifest. With the PWA plugin disabled both browser tests fail; with one drill added, the offline reload lists it (both checked 2026-12-17). The dev server may read only `web/` and `drills/`, so `vite dev` never serves `data/`, keypoints or evidence. CI runs these in a separate `web` job of the workflow, added with Bruce's approval on 2026-12-17; the Python baseline job is unchanged.

## D38. Drill sessions in the web app: plain IndexedDB, hash routes, schema-checked records (accepted by Bruce with A1-4, 2026-12-18)
Sessions live in one IndexedDB object store, `sessions`, keyed by session id, behind about 40 lines in `web/src/store.ts`. Bruce chose this over Dexie, which D35 left to be confirmed: the app needs one store, a put after each attempt and a full read on start, so a library adds a dependency without removing code. Navigation uses `location.hash` (`#/`, `#/drill/<id>`, `#/session`) so the phone's back button works; a router library would add a dependency for three views.

Each attempt shows only after its IndexedDB transaction commits (an aborted write is reported, not shown), which answers the A1-3 review risk that `registerType: autoUpdate` reloads the page when a new service worker activates. Taps while a write is in flight are ignored, so a fast second tap never builds on a stale session. A session with no attempts is held in memory only. At most one session is open at a time; another drill cannot start until it is ended or discarded, and no session starts before the stored ones are read. Discarding a session with attempts asks first. The diagram draws a ball frozen to a rail touching that rail. `web/` bundles `drills/archive/*.json` with the current drills, so a session of an older drill version can still be drawn and scored. Score rules are in ARCHITECTURE.md (Session scores).

Checks: `web/src/scoring.ts` is pure and unit tested for each scoring mode and the edge cases in #87 (no attempts, undo before the first attempt, a run of 0, another drill version, points out of range). Sessions built from every bundled drill, unfinished and finished, are validated against `schemas/session.schema.json` with Ajv in Vitest; the Playwright journey reads the stored rows back from IndexedDB and validates them the same way. The journey runs on a Pixel 7 viewport: with the network off, start, tap, undo, reload, resume, save, see progress; then one session each for progressive, points and run until miss; discard and end with no attempts; taps during a write; an aborted write; undo to no attempts and reload; a stored session of a drill version the app lacks. Removing the in-flight guard, the wait for commit or the discard question each makes a journey test fail (checked 2026-12-18).

Dependency: `ajv` 8.20.0 (MIT), devDependency only, with `fast-deep-equal` (MIT), `fast-uri` (BSD-3-Clause), `json-schema-traverse` (MIT) and `require-from-string` (MIT), from `package-lock.json` on 2026-12-18. It is not in the app bundle.
