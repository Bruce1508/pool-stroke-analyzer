# Architecture

## Pipeline today (Python)

```
video ─► pose.extract_track ─► raw track (DataFrame, pixels)
        signals.clean_track ─► drop low-visibility points, fill gaps ≤ 0.2 s, Savitzky-Golay
        signals.kinematics  ─► L, stroke axis, u (forward position), v, v_still, head_y, down
        segment.find_strokes ─► Stroke list (speed peaks along the axis)
        segment.group_shots  ─► Shot list (strokes in one stretch of stance; final = fastest)
        metrics.shot_metrics ─► one row per shot + flags
        render / store / app ─► overlay mp4, charts, SQLite, Streamlit
```

`pipeline.analyze_track(raw, meta, cfg)` runs everything after pose. Use it in tests and for cached keypoints.

## Modules

| File | Job | Notes |
|---|---|---|
| `config.py` | Every tunable number | Thresholds are untuned guesses |
| `pose.py` | Video to keypoints; picks the backend, runs it per frame, caches tracks in `cache/` | Keeps the largest of up to 2 detected people |
| `pose_mediapipe.py` | Default MediaPipe backend: model download, settings for the cache key, detector | `POSE_CONFIDENCE` lives here |
| `pose_rtmpose.py` | Optional RTMPose backend (`--backend rtmpose`, D33) | COCO-17 mapped to MediaPipe indices; points it lacks are NaN with visibility 0 |
| `perturb.py` | Pixel perturbations for the reliability harness | Returns the frame and its box in original pixels |
| `trackio.py` | Load a saved keypoint CSV | Rejects missing columns and bad values, recovers fps from `t` |
| `signals.py` | Cleaning, smoothing, derived signals | All lengths divided by L |
| `segment.py` | Strokes and shots | Contact is a proxy, see below |
| `metrics.py` | Per-shot metrics, rule flags | Definitions in [METRICS.md](METRICS.md) |
| `pipeline.py` | Glue, warnings | |
| `render.py` | Overlay video (H.264 via ffmpeg), charts | Overlay defaults to 30 fps playback |
| `store.py` | SQLite history, hit vs miss statistics | Point-biserial r per metric |
| `synthetic.py` | Stick-figure strokes with ground truth | Basis of all unit tests |
| `cli.py` | `analyze` (video or `--keypoints`), `demo`, `insights`, `jitter` | |
| `app.py` | Streamlit UI | |

## Data contracts

**Raw track** (one row per frame): `frame`, `t`, then `{p}_x`, `{p}_y`, `{p}_vis` for p in `nose, ear, shoulder, elbow, wrist, hip, bridge_wrist`. Pixels in the original video frame. `ear`, `shoulder`, `elbow`, `wrist`, `hip` are on the stroking-arm side. Missing detection: NaN coordinates, visibility 0.

This CSV is the contract between any pose backend and the analysis. The web app will produce the same columns.

**Kinematics**: `L` (median shoulder to elbow, px), `axis` (unit vector of stroke direction), `u` (wrist position along the axis relative to the shoulder, in L), `v` (du/dt, L/s, 0.08 s window), `v_still` (same, 0.15 s window, used for stillness), `head_y`, `down` (in stance).

**Stroke** (frame indices): `backswing_start, pause_start, pause_end, start, contact, end, hold_end`, plus `peak_speed`, `amplitude`.

**Shot**: `index`, `strokes` (practice strokes then the final one), `ignored_after`.

**SQLite**: `sessions(id, created_at, video_name, fps, arm, notes)`, `shots(id, session_id, shot_index, time_s, outcome, flags JSON, metrics JSON)`.

## Key algorithms

- **Stroke axis:** first principal component of wrist minus shoulder over stance frames, pointed toward the bridge hand. Handles camera angles that are not exactly side-on.
- **Stance (`down`):** shoulder within 0.5 L of its lowest level (90th percentile of image y).
- **Strokes:** `find_peaks` on v. Start: walk back while v > 0.15 L/s. End: walk forward while v > 0.3 L/s.
- **Pause:** still frames (|v_still| < 0.3 L/s) around the most backward wrist position in the 2 s before the forward motion.
- **Contact proxy:** speed-weighted centre of frames with v ≥ 90% of peak. Pose cannot see the ball.
- **Final stroke:** fastest stroke in the shot. Wrong on very soft shots where a practice stroke is as fast.

## Known weak points

1. Keypoint jitter dominates every position metric (see README Limitations).
2. Contact proxy error moves forearm angle several degrees per frame of error.
3. `down` assumes the camera is level. A tilted camera skews it.
4. The largest-person rule can switch people when someone walks behind the player.
5. Pose runs on every frame at up to 960 px wide. A 4K clip takes minutes on a laptop CPU.

## Repository layout and boundaries (D35)

```
strokelab/   Python reference pipeline, harness, CLI, Streamlit app (Track B science)
web/         Vue 3 + Vite PWA, TypeScript. Drill sessions in IndexedDB. Later: browser pose and analysis
api/         FastAPI, PostgreSQL 16, SQLAlchemy 2, Alembic, asyncpg. Drill library, metric status, opt-in pseudonymous stats
drills/      Drill JSON files only. Data licence CC BY 4.0 (or CC0), separate from code
schemas/     drill, session and export JSON Schemas (code, Apache-2.0)
tools/       drillcheck.py: checks drills/ against schemas/ and the cross-field rules
```

- `api/` serves no documentation routes; CI exports `api/openapi.json`. Its routes are GET or HEAD, except `POST /v1/stats/sessions` and `POST /v1/stats/delete`. The API surface test in D35 checks route types, methods, body types, field allowlists, table columns and the 2 KB body limit.
- `api/` does not import `strokelab/` in v1.
- `web/` bundles `drills/` at build time. It shows a stroke metric outside the debug view only when `GET /v1/metric-status` (serving `docs/metric_status.json`) says `stable`, and fetches it on each start when online. No metric is shown before Phase 3.
- `web/` and `api/` share only the OpenAPI document and `schemas/drill.schema.json`.
- Sessions stay on the device in v1. No accounts. Statistics are opt-in and pseudonymous (D35).

## Drill contract (draft, Track A)

**Coordinates.** Diamond units on the playing surface, measured from the nose of the cushions. `x` runs along the long axis from the head rail (0) to the foot rail (8); `y` runs from the left long rail (0) to the right long rail (4), as seen standing behind the head rail facing the foot rail. The playing surface is 8 by 4 diamonds on every regulation table, so a layout keeps its shape on 7, 8 and 9 ft tables. Ball size does not scale with the table, so a ball touching a rail or another ball also carries `frozen_to` (a rail name or a ball id); its coordinates stay approximate. The web diagram draws a ball frozen to a rail touching that rail; a ball frozen to another ball keeps its coordinates for now. Rail names: `head`, `foot`, `left`, `right`.

**Pockets.** `head_left`, `head_right`, `side_left`, `side_right`, `foot_left`, `foot_right`.

**Drill file.** `schema_version`; `id` (stable slug); `version` (integer, raised when the layout, targets or scoring change, so old sessions keep their meaning; older versions move to `drills/archive/` and stay loadable); `title`; `level` (beginner, intermediate, advanced); `tables` (list of sizes the drill suits, from 7, 8, 9 ft); `zones` (list, each with an `id` that is not a ball id or a cue ball placement name, and an axis-aligned rectangle in diamond units); `balls` (each with `id`: `1` to `15`, or `cue` only when the cue ball placement is `fixed`; `x` and `y`; optional `frozen_to`, a rail or ball id, which tells the drawing to place the ball touching it); `cue_ball` placement (`fixed`, `ball_in_hand`, `behind_head_string`, or a zone id); `targets` (at most one per object ball: a pocket, `any_pocket`, or a zone id; may be empty for a cue-ball-only drill); `cue_targets` (optional list of zone ids for position play; a drill needs at least one target or cue target); `order` (`any`, or a list of ball ids); `reset` (`each_attempt`, `each_run` only with `run_until_miss`, or `never`); `attempts` (number per session; required for `made_of_attempts`, `points` and `progressive`, absent for `run_until_miss`); `scoring` (`made_of_attempts`; `points` with a table keyed by ball or zone id; `run_until_miss`, where `reset` is `each_run`: the layout is set up again at the start of each run, a session holds one or more runs, and the session score is the best run; or `progressive`, see below); `instructions`; `author`, `source`, and `licence` (`CC-BY-4.0` for drills written for this project, or `CC0-1.0` for a drill from a public-domain source; see `drills/README.md`).

**Session record.** `schema_version`; `id` (UUID v4, created on the device, used to merge imports without duplicates); `drill_id`; `drill_version`; `started_at` (ISO 8601 with a UTC offset and optional milliseconds, as `toISOString` writes them; more fraction digits are rejected); `attempts` (each: `t_ms` from the session start, `made` true or false, optional `points`, optional `run` number for `run_until_miss`, optional `level` for `progressive`, optional note); `score` (derived, stored for display) and `ended_at` (not earlier than `started_at`), both absent while a session is unfinished. Progress trends group sessions by drill id and version and mark where the version changes. Export is a JSON object with `schema_version`, `exported_at`, the current `install_id`, the list `install_ids` of every id the app has held (including the current one), the statistics setting `stats_enabled`, and the session array (session ids unique).

**Progressive drills.** The progressive practice method of Bob Jewett (Billiards Digest, December 1992): after a make the next shot is harder, after a miss easier, so the level a session settles at is near the player's 50% point and needs no bookkeeping. A progressive drill has `levels` (2 to 20, easiest first, numbered from 1; each has a unique `label` and lists balls and zones by id; a level entry replaces the base entry with the same id, and a level with no entries plays the base layout; no two levels may play the same layout) and `progression` (`start` level, `up_on_make` and `down_on_miss` steps of 1 to 3, the level staying between 1 and the last; equal steps settle near 50%, 1 up and 2 down near 67%). It needs `attempts` and `reset: each_attempt`. Each session attempt records the `level` it was shot at; the session score is the level after the last attempt, absent while no attempt is made, and the statistics summary sends it as `score`. A level can move balls and zones but cannot change the cue ball placement, a target pocket, or which balls are on the table; that needs a new `schema_version` once drills are published.

The session schema cannot see the drill, so the web app checks on import what depends on it: `level` present exactly for progressive drills and within its levels, the first level equal to `start`, each step following the progression, `run` only for `run_until_miss`, `points` only for `points`, and the derived `score`.

**Points (D41).** Drill schema 2 requires a points table and `scoring.outcomes`. Each outcome lists a legal set of keys. Order is immaterial. Each set must be reachable one key at a time through legal sets. An empty selection scores zero. With `rotate_cue_targets: true`, only the zone at the zero-based attempt index modulo the length of `cue_targets` can score. The maximum is the sum of the highest legal totals for the individual attempts. A saved total must be attainable on that attempt. Archived schema 1 points drills keep the old integer range from zero through the table sum for replay. Resuming keeps the original version and totals and uses the corresponding v2 choices for new taps. The app checks stored points again when a drill becomes known. It excludes invalid scores from progress, blocks resuming them and retains the original records in exports with a warning.

**Session scores (web app, D38, D41).** `made_of_attempts`: the number made. `points`: the sum of each attempt's `points`, where `made` is true when they are above 0. `run_until_miss`: each attempt is one shot with its `run` number; a run ends at a miss or when every target ball is down, and the score is the most balls made in one run (a miss on the first shot is a run of 0). `progressive`: the level after the last attempt. A session is complete when it has `attempts` attempts, or 1000 for `run_until_miss` (the session schema's limit); the player can end it earlier. A session ended with no attempts is not kept, so a stored session always has a score once it ends. The app writes the session to the device after every attempt, so a reload or an app update loses nothing; a session with no attempts yet is not written.

**Export and import (web app, D39).** Export writes the export object above as compact JSON with every session on the device, oldest first, to `strokelab-sessions-<local date>.json`. Import refuses the whole file, and changes nothing, when it is over 10 MB, not JSON (a truncated file), from a newer `schema_version` (the file or any session), invalid against `schemas/export.schema.json`, has a time on a day that does not exist, its `install_id` outside `install_ids`, more than 1000 install ids, more than 100,000 attempts in all, or a session id twice, or has a session with no attempts, a score while open, an end before its start, a drill id over 60 characters, or attempts or a score that do not follow its drill when replayed under the rules in Session scores (a session of a drill version the app lacks is checked only by the drill-independent rules). Otherwise it merges by session id in one IndexedDB transaction, against the sessions stored at that moment, so a session another tab saved counts: a new id is added; a different drill or version under the same id keeps the local record, otherwise the copy that went further wins (finished over open, then more attempts, a tie keeps the local copy); an open session is skipped while another session is open here. `install_ids` becomes the union of both lists; until a device sends statistics (A2-3) the imported `install_id` is taken; `stats_enabled` stays on only if it is on in both, so a file can turn statistics off but never on.

**Statistics summary (opt-in, pseudonymous).** Seven fields: `install_id` (random UUID on the device), `drill_id`, `drill_version`, ISO `week`, `attempts` (absent for `run_until_miss`), `made`, `score`; exactly one of `made` and `score` is set. Nothing else.

The schemas are `schemas/drill.schema.json`, `schemas/session.schema.json` and `schemas/export.schema.json` (drills v1 and v2, sessions and exports v1, D36 and D41). Rules a JSON Schema cannot express (references between balls, zones, targets and points, the reset and attempts rules of each scoring mode, file names and versions in `drills/` and `drills/archive/`) are in `tools/drillcheck.py`; `tests/test_drills.py` runs them in CI. Until the first drill is published, Bruce can still change contract details (D36) without a new `schema_version`; after that, a change needs a new `schema_version`.

## Target architecture (Phase 3)

```
browser (Vue 3 app from Track A): video file ─► frames (HTMLVideoElement or WebCodecs; Safari timing to be measured, D35)
        Web Worker: @mediapipe/tasks-vision PoseLandmarker, runningMode VIDEO, detectForVideo(frame, ms)
        ─► raw track (same columns as above) ─► TypeScript analysis ─► report UI
        IndexedDB: sessions and keypoints. No video leaves the device.
```

- Python stays the reference implementation and runs the reliability harness.
- Parity: `tests/fixtures/` holds synthetic raw tracks and the expected metrics JSON. Both the Python and TypeScript analysis must match within 1e-6 on them.
- Open: port analysis to TypeScript or run Python in the browser (Pyodide). Decide in Phase 3 by measured load time and speed. Record it in [DECISIONS.md](DECISIONS.md).
