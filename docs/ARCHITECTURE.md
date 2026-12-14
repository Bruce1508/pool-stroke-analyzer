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
api/         FastAPI, PostgreSQL 16, SQLAlchemy 2, Alembic, asyncpg. Public drill library
drills/      Drill JSON files and drill.schema.json. Data licence separate from code (CC BY 4.0 proposed)
```

- `web/` and `api/` do not import each other. The contracts are the OpenAPI document of `api/` and `drills/drill.schema.json`.
- `api/` accepts no file uploads (no video, no images). A test checks every route.
- The web app reads metric status from [METRICS.md](METRICS.md) at build time and shows only `stable` metrics outside the debug view.
- Sessions stay on the device in v1. No accounts.

## Drill contract (draft, Track A)

A drill file holds: `schema_version`, `id` (stable slug), `title`, `level` (beginner, intermediate, advanced), `table` (7, 8 or 9 ft; ball positions are in diamond units from the bottom-left corner of the playing surface; the surface is 8 by 4 diamonds on every regulation size, so positions do not depend on table size), `balls` (cue ball and object balls with positions), `targets` (pocket or zone per object ball), `attempts` (number per session), `scoring` (one of: made out of attempts, points per ball, run until miss), `instructions`, and `author`, `source`, `licence`.

A drill session holds: `drill_id`, `drill_version`, `started_at`, one entry per attempt (`made` true or false, optional note) or a final score, and the device-local id. Sessions are exported as a JSON array with the same fields.

The schema is a draft: it is fixed by the first Track A task (PRD R11) with tests, and changed only with a new `schema_version`.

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
