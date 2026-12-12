"""Command line entry points.

    python -m strokelab analyze clip.mp4 --arm right --out out/
    python -m strokelab analyze --keypoints out/keypoints_raw.csv --out out_rerun/   (no pose, no overlay)
    python -m strokelab demo --out out/            (synthetic clip, no camera needed)
    python -m strokelab insights strokes.db
    python -m strokelab jitter still.mp4 --arm right   (hold still in stance for 5 s)
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import pandas as pd

from .config import Config
from .metrics import FLAG_TEXT, NOT_MEASURED
from .pipeline import Analysis, analyze_track, analyze_video
from .pose import VideoMeta
from .trackio import load_track
from .store import load_shots, metric_vs_outcome, save_session

VIDEO_SUFFIXES = {".mp4", ".mov", ".m4v"}


def _progress(label: str):
    def cb(i: int, n: int) -> None:
        sys.stderr.write(f"\r{label}: {i}/{n} frames")
        if i >= n:
            sys.stderr.write("\n")
    return cb


def write_outputs(a: Analysis, video: Path | None, out: Path, playback_fps: float | None) -> None:
    from .render import plot_shot, render_overlay

    out.mkdir(parents=True, exist_ok=True)
    a.raw.to_csv(out / "keypoints_raw.csv", index=False)
    a.metrics.to_csv(out / "shots.csv", index=False)
    (out / "config.json").write_text(json.dumps(a.cfg.to_dict(), indent=2))
    for shot in a.shots:
        fig = plot_shot(a, shot.index)
        fig.savefig(out / f"shot_{shot.index:02d}.png", dpi=120)
    if video is not None:
        render_overlay(a, video, out / "overlay.mp4", playback_fps, progress=_progress("Rendering"))


def print_summary(a: Analysis) -> None:
    for w in a.warnings:
        print(f"WARNING: {w}")
    print(f"{len(a.shots)} shot(s) found. Upper arm = {a.kin.L:.0f} px.")
    cols = ["shot", "practice_strokes", "elbow_drop_pre_contact_pct", "forearm_angle_contact_deg",
            "head_lift_pct", "pause_ms", "finish_hold_ms", "tempo_ratio"]
    if not a.metrics.empty:
        with pd.option_context("display.width", 200, "display.max_columns", 20):
            print(a.metrics[cols].round(1).astype(object).where(a.metrics[cols].notna(), NOT_MEASURED).to_string(index=False))
        for _, m in a.metrics.iterrows():
            text = ", ".join(FLAG_TEXT[f] for f in m["flags"]) or "no flags"
            print(f"  shot {m['shot']}: {text}")
            for reason in m["not_measured"]:
                print(f"    {NOT_MEASURED}: {reason}")


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="strokelab")
    sub = ap.add_subparsers(dest="cmd", required=True)

    an = sub.add_parser("analyze", help="analyze a side-view video")
    an.add_argument("video", type=Path, nargs="?")
    an.add_argument("--keypoints", type=Path, help="raw track CSV from an earlier run; skips pose")
    an.add_argument("--arm", choices=["right", "left"], default="right")
    an.add_argument("--model", choices=["lite", "full", "heavy"], default="full")
    an.add_argument("--backend", choices=["mediapipe", "rtmpose"], default="mediapipe", help="pose backend (D33)")
    an.add_argument("--filter", choices=["savgol", "one_euro"], default="savgol", help="keypoint smoothing (D23)")
    an.add_argument("--contact-source", choices=["proxy", "ball"], default="proxy",
                    help="contact from peak speed (default) or from the cue ball leaving its spot (D25)")
    an.add_argument("--out", type=Path, default=Path("out"))
    an.add_argument("--playback-fps", type=float, default=30.0,
                    help="fps of the overlay video; 30 on a 240 fps clip = 8x slow motion")
    an.add_argument("--db", type=Path, help="also save shots to this SQLite file")
    an.add_argument("--outcomes", help="comma list of hit/miss per shot, e.g. hit,miss,hit")

    de = sub.add_parser("demo", help="run on a synthetic clip, no camera needed")
    de.add_argument("--out", type=Path, default=Path("out_demo"))

    ins = sub.add_parser("insights", help="which metrics separate hits from misses")
    ins.add_argument("db", type=Path)

    ji = sub.add_parser("jitter", help="measure keypoint noise on a clip where you hold still")
    ji.add_argument("video", type=Path)
    ji.add_argument("--arm", choices=["right", "left"], default="right")
    ji.add_argument("--model", choices=["lite", "full", "heavy"], default="full")
    ji.add_argument("--backend", choices=["mediapipe", "rtmpose"], default="mediapipe", help="pose backend (D33)")

    rel = sub.add_parser("reliability", help="how much do the metrics move when only the pixels change?")
    rel.add_argument("path", type=Path, help="a clip, or a folder of clips")
    rel.add_argument("--arm", choices=["right", "left"], default="right")
    rel.add_argument("--model", choices=["lite", "full", "heavy"], default="full")
    rel.add_argument("--backend", choices=["mediapipe", "rtmpose"], default="mediapipe", help="pose backend (D33)")
    rel.add_argument("--filter", choices=["savgol", "one_euro"], default="savgol", help="keypoint smoothing (D23)")
    rel.add_argument("--out", type=Path, default=Path("reports/reliability"))
    rel.add_argument("--cache", type=Path, default=Path("cache"))

    ck = sub.add_parser("check", help="is this clip good enough to measure?")
    ck.add_argument("video", type=Path)
    ck.add_argument("--arm", choices=["right", "left"], default="right")
    ck.add_argument("--model", choices=["lite", "full", "heavy"], default="full")
    ck.add_argument("--backend", choices=["mediapipe", "rtmpose"], default="mediapipe", help="pose backend (D33)")
    ck.add_argument("--filter", choices=["savgol", "one_euro"], default="savgol", help="keypoint smoothing (D23)")

    args = ap.parse_args(argv)

    if args.cmd == "analyze":
        if (args.video is None) == (args.keypoints is None):
            an.error("give exactly one of: a video, --keypoints")
        cfg = Config(arm=args.arm, backend=args.backend, model=args.model, filter=args.filter, contact_source=args.contact_source)
        if args.keypoints:
            raw, fps = load_track(args.keypoints)
            # Frame size is only used by the overlay, which needs the video.
            a = analyze_track(raw, VideoMeta(str(args.keypoints), fps, 0, 0, len(raw)), cfg)
        else:
            a = analyze_video(args.video, cfg, _progress("Pose"))
        print_summary(a)
        write_outputs(a, args.video, args.out, args.playback_fps)
        if args.db:
            outcomes = args.outcomes.split(",") if args.outcomes else None
            source = args.video or args.keypoints
            sid = save_session(args.db, a.metrics, source.name, a.meta.fps, cfg.arm, outcomes)
            print(f"Saved as session {sid} in {args.db}")
        print(f"Outputs in {args.out}/")

    elif args.cmd == "demo":
        from .synthetic import ShotSpec, make_session, render_video

        good = ShotSpec(practice_strokes=2)
        bad = ShotSpec(practice_strokes=3, pause_s=0.0, elbow_drop_pre_px=15, head_lift_px=12, hold_s=0.1)
        raw, meta, _ = make_session([good, bad], fps=120, noise_px=1.5)
        args.out.mkdir(parents=True, exist_ok=True)
        video = args.out / "synthetic.mp4"
        render_video(raw, meta, str(video))
        meta.path = str(video)
        a = analyze_track(raw, meta, Config())
        print_summary(a)
        write_outputs(a, video, args.out, 30.0)
        print(f"Outputs in {args.out}/")

    elif args.cmd == "insights":
        res = metric_vs_outcome(load_shots(args.db))
        if res.empty:
            print("No labeled shots yet.")
        else:
            print(res.round(3).to_string(index=False))
            print("\nPositive r: larger values go with hits. Under ~30 shots per group, treat as hints.")

    elif args.cmd == "jitter":
        jitter_report(args.video, Config(arm=args.arm, backend=args.backend, model=args.model))

    elif args.cmd == "check":
        from .check import check_video

        results = check_video(args.video, Config(arm=args.arm, backend=args.backend, model=args.model, filter=args.filter), _progress("Pose"))
        for r in results:
            print(f"{'ok  ' if r.ok else 'FAIL'} {r.name}: {r.detail}")
        if results[-1].ok:
            print("PASS")
        else:
            print(f"Fix: {results[-1].fix}")
            raise SystemExit(1)

    elif args.cmd == "reliability":
        reliability_cmd(args.path, Config(arm=args.arm, backend=args.backend, model=args.model, filter=args.filter), args.out, args.cache)


def reliability_cmd(path: Path, cfg: Config, out: Path, cache: Path) -> None:
    from .pose import VideoError
    from .reliability import run_clip
    from .reliability_report import write_report

    if path.is_dir():
        clips = sorted(p for p in path.iterdir() if p.suffix.lower() in VIDEO_SUFFIXES and not p.name.startswith("."))
    else:
        clips = [path]
    if not clips:
        raise SystemExit(f"No video files in {path}")
    stems = [c.stem for c in clips]
    if len(set(stems)) != len(stems):
        raise SystemExit("Two clips share a name apart from the extension; their reports would overwrite each other")
    failed = False
    for clip in clips:
        try:
            r = run_clip(clip, cfg, cache, progress=lambda pid, c=clip: print(f"{c.name}: {pid}"))
        except VideoError as e:
            print(f"{clip.name}: ERROR {e}")
            failed = True
            continue
        md = write_report(r, out)[1]
        failed |= r["verdict"] != "PASS"
        print(f"{clip.name}: {r['verdict']} -> {md}")
    if failed:
        raise SystemExit(1)


def jitter_report(video: Path, cfg: Config) -> None:
    """Keypoint noise while the player holds still. This sets the floor for every metric."""
    import numpy as np

    from .pose import extract_track
    from .signals import upper_arm_length

    raw, meta = extract_track(video, cfg, _progress("Pose"))
    L = upper_arm_length(raw)
    print(f"{meta.n_frames} frames at {meta.fps:.0f} fps, upper arm = {L:.0f} px")
    print(f"{'point':<14}{'seen':>6}{'std px':>9}{'std % L':>9}")
    for p in ("shoulder", "elbow", "wrist", "nose", "ear"):
        ok = raw[f"{p}_vis"] >= cfg.min_visibility
        xy = raw.loc[ok, [f"{p}_x", f"{p}_y"]].to_numpy()
        sd = float(np.sqrt(np.nanmean(np.nanvar(xy, axis=0)))) if len(xy) > 1 else float("nan")
        print(f"{p:<14}{ok.mean():>6.0%}{sd:>9.1f}{sd / L * 100:>9.1f}")
    print("Rule of thumb: elbow and wrist under ~1.5% L is good. Over ~3% L, timing metrics get unreliable.")
