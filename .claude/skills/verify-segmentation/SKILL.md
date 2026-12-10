---
name: verify-segmentation
description: "Check stroke segmentation against its phase-order promise on generated inputs. Use when a change touches strokelab/segment.py, the kinematics or clean_track code in strokelab/signals.py, segmentation settings in strokelab/config.py, or strokelab/synthetic.py."
---
# verify-segmentation

## The promise
Every stroke that `find_strokes` reports has its phases in time order inside the clip, and strokes never overlap:
`0 <= backswing_start <= pause_start <= pause_end <= start <= contact <= end <= hold_end < n_frames`, and each stroke starts after the previous one ends. `group_shots` keeps strokes up to the fastest one, so the final stroke is the fastest in its shot.

Harm when broken: `pause_ms`, `backswing_ms`, `forward_ms`, `finish_hold_ms` and the "no pause" / "finish not held" flags come straight from these indices (`strokelab/metrics.py`), and `strokelab/render.py` colors phases from them. A broken order gives wrong or negative durations with no error.

## How it is checked
Tool: Hypothesis property tests on the real code (`tests/test_segment_properties.py`). No practical verifier runs on Python code that calls numpy and scipy, so this is bounded generated testing, not proof.

Each example builds a track with `strokelab.synthetic.make_session` from 1 to 3 random `ShotSpec`s (0 to 4 practice strokes, pause 0 to 0.8 s, forward 0.08 to 0.6 s, hold 0 to 1.5 s), at 30, 60, 120 or 240 fps, pixel noise 0 to 6, mirrored or not, with up to 3 spans where the stroking arm's visibility is 0. It then runs `strokelab.pipeline.analyze_track` with the default `Config`. A `VideoError` is an accepted outcome. 100 examples per test. The main test also re-runs `find_strokes` and checks that `group_shots` keeps every stroke in order and picks the fastest as final. On 2026-12-10, `--hypothesis-show-statistics` showed about 94% of examples with at least one stroke, 23% with five or more, and 24% with three shots.

Not covered: real MediaPipe tracks, camera angles other than the synthetic side view, non-default `Config` values, and anything past `group_shots` except the four duration columns. Whether examples reach the branch that merges two speed peaks inside one forward motion is not measured; the synthetic forward motion has one peak, so assume it is not covered.

## Run
```bash
python -m pytest tests/test_segment_properties.py -q
```
Under a minute. Expected today: `1 passed, 1 xfailed`. Add `--hypothesis-show-statistics` to see how many examples found strokes.

## Known finding (2026-12-10)
`test_pause_ends_before_forward_motion_starts` is `xfail(strict=True, raises=AssertionError)` and always runs the pinned counterexample `KNOWN`: one shot, zero pause, 30 fps, no noise, seed 0. Mechanism: the pause walk in `find_strokes` (`while pe < s and abs(vs[pe + 1]) < still`) stops at `pe == s` whenever the still-speed at `start` is below `still_speed`, and the stroke stores `pause_end = pe + 1 = start + 1`. Effect: `pause_ms` (`(pause_end - pause_start) * ms` in `strokelab/metrics.py`) is one frame too long, and the pause overlaps the first forward frame. The main test bounds the overshoot to one frame, so a larger regression still fails there. Fixing it is a product change that needs Bruce. When it is fixed the xfail turns into a failure (XPASS strict): remove the marker and fold the assertion back into the main test.

## Reading a failure
Hypothesis prints the smallest failing `session` tuple: `(shot specs, fps, noise, mirror, seed, dropout spans)`. Rebuild it in a REPL with `analyses(*session)` from the test module and print the strokes.
- A real bug: the strokes violate the promise on a track that `make_session` can produce. Report it with the counterexample. Do not loosen the property.
- A modeling error: the failure needs an input the pipeline never gets (for example a `ShotSpec` range outside anything a player films), or the test misreads a field. Fix the generator or the test, and say why.

## Coverage and sync
Covers `strokelab/segment.py` (`find_strokes`, `group_shots`), `strokelab/signals.py` (`clean_track`, `kinematics`, `upper_arm_length`) and the generator `strokelab/synthetic.py`, with segmentation settings from `strokelab/config.py`.
Sync commit: 6253d5e. After a change to the covered code, run the check and confirm the promise and the generator still describe the code. Only then move the sync commit forward. `git diff 6253d5e -- strokelab/segment.py strokelab/signals.py strokelab/synthetic.py strokelab/config.py` shows what changed since.
