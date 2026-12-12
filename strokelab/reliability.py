"""Reliability harness: how much do the metrics move when only the pixels change? (docs/RELIABILITY.md, D19)"""

from __future__ import annotations

import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import numpy as np
import pandas as pd

from . import perturb
from .config import Config
from .pipeline import Analysis, analyze_track
from .pose import CACHE_DIR, VideoError, clip_sha256, extract_track
from .segment import find_strokes

# Pass thresholds from docs/RELIABILITY.md. Protected: change only with a written reason in DECISIONS.md.
THRESHOLDS = {
    "elbow_drop_pre_contact_pct": 3.0,
    "forearm_angle_contact_deg": 3.0,
    "head_lift_pct": 3.0,
    "pause_ms": 40.0,
    "finish_hold_ms": 80.0,
    "backswing_ms": 25.0,
    "forward_ms": 25.0,
    "tempo_ratio": 0.3,
    "follow_through_pct": 5.0,
}
CONTACT_MAX_FRAMES = 2
CONTACT_MAX_MS = 10.0
CONTACT_LOW_FPS_MAX_FRAMES = 1
DURATION_METRICS = ("backswing_ms", "forward_ms")
DURATION_MAX_FRAMES = 2  # below 80 fps two frames are longer than the 25 ms limit, so the limit becomes 2 frames (D32)
JITTER_TARGET_PCT = 1.5
JITTER_WINDOW = 15  # frames of the rolling median


@dataclass
class Run:
    perturbation: str
    offset: int  # frames dropped from the start of the clip
    fps: float
    metrics: pd.DataFrame

    def times(self) -> list[float]:
        return [(c + self.offset) / self.fps for c in self.metrics["contact_frame"]]


def match(base: list[float], other: list[float], window: float) -> tuple[list[tuple[int, int]], list[int], list[int]]:
    """Pair shots by nearest contact time. Returns pairs, vanished base indices, appeared indices."""
    free = set(range(len(other)))
    pairs, vanished = [], []
    for i, t in enumerate(base):
        j = min(free, key=lambda k: abs(other[k] - t), default=None)
        if j is not None and abs(other[j] - t) <= window:
            pairs.append((i, j))
            free.discard(j)
        else:
            vanished.append(i)
    return pairs, vanished, sorted(free)


def _metric_result(spreads: dict[int, float], inconsistent: int, threshold: float, total: int) -> dict:
    """`spreads` maps the 1-based base shot number to its spread. `shots_measured` counts shots with a spread."""
    counts = {"shots_measured": len(spreads), "shots_total": total}
    if not spreads and not inconsistent:
        return {"status": "not_measured", "threshold": threshold, **counts}
    worst_shot = max(spreads, key=spreads.get) if spreads else None
    ok = inconsistent == 0 and spreads[worst_shot] <= threshold if spreads else False
    return {
        "status": "pass" if ok else "fail", "threshold": threshold,
        "median_spread": float(np.median(list(spreads.values()))) if spreads else None,
        "worst_spread": spreads[worst_shot] if spreads else None, "worst_shot": worst_shot,
        "shots_inconsistent": inconsistent, **counts,
    }


def compare(runs: dict[str, Run], cfg: Config) -> dict:
    """Spread of every metric across runs. `runs["base"]` is the reference."""
    base = runs["base"]
    base_times = base.times()
    matched: dict[str, dict[int, int]] = {"base": {i: i for i in range(len(base_times))}}
    unmatched = []
    for pid, run in runs.items():
        if pid == "base":
            continue
        pairs, vanished, appeared = match(base_times, run.times(), cfg.reliability_match_window_s)
        matched[pid] = dict(pairs)
        unmatched += [{"perturbation": pid, "shot_time_s": round(base_times[i], 3), "what": "vanished"} for i in vanished]
        unmatched += [{"perturbation": pid, "shot_time_s": round(run.times()[j], 3), "what": "appeared"} for j in appeared]

    def values(column: str, shot: int, shift: bool = False) -> list[float]:
        out = []
        for pid, run in runs.items():
            j = matched[pid].get(shot)
            if j is not None:
                out.append(float(run.metrics[column].iloc[j]) + (run.offset if shift else 0))
        return out

    n_shots = len(base_times)
    metrics = {}
    contact_frames = [max(v) - min(v) for v in (values("contact_frame", i, shift=True) for i in range(n_shots))]
    ms = [f * 1000.0 / base.fps for f in contact_frames]
    low_fps = 1000.0 / base.fps > CONTACT_MAX_MS  # one frame is already over the ms limit, so only frames count (D30)
    limit_frames, limit_ms = (CONTACT_LOW_FPS_MAX_FRAMES, None) if low_fps else (CONTACT_MAX_FRAMES, CONTACT_MAX_MS)
    ok = bool(contact_frames) and max(contact_frames) <= limit_frames and (limit_ms is None or max(ms) <= limit_ms)
    metrics["contact_time"] = {
        "status": "pass" if ok else ("fail" if contact_frames else "not_measured"),
        "threshold": {"frames": limit_frames, "ms": limit_ms},
        "median_spread": {"frames": float(np.median(contact_frames)), "ms": float(np.median(ms))} if contact_frames else None,
        "worst_spread": {"frames": max(contact_frames), "ms": max(ms)} if contact_frames else None,
        "shots_measured": len(contact_frames), "shots_total": n_shots,
    }
    for name, threshold in THRESHOLDS.items():
        if name in DURATION_METRICS:
            threshold = max(threshold, DURATION_MAX_FRAMES * 1000.0 / base.fps + 1e-6)  # slack for a*ms - b*ms rounding
        spreads, inconsistent = {}, 0
        for shot in range(n_shots):
            v = values(name, shot)
            nan = [np.isnan(x) for x in v]
            if all(nan):
                continue
            if any(nan):
                inconsistent += 1
                continue
            spreads[shot + 1] = max(v) - min(v)
        metrics[name] = _metric_result(spreads, inconsistent, threshold, n_shots)

    counts = {pid: len(run.metrics) for pid, run in runs.items()}
    count_ok = len(set(counts.values())) == 1 and not unmatched and n_shots > 0
    failed = not count_ok or any(m["status"] == "fail" for m in metrics.values())
    incomplete = any(m["status"] == "not_measured" for m in metrics.values())
    return {
        "shot_counts": counts, "shot_count_ok": count_ok, "unmatched_shots": unmatched, "metrics": metrics,
        "verdict": "FAIL" if failed else ("INCOMPLETE" if incomplete else "PASS"),
    }


def jitter(a: Analysis) -> dict:
    """Median distance of elbow and wrist from a 15-frame rolling median, on in-stance frames outside every stroke, in % L."""
    keep = a.kin.down.copy()
    for st in find_strokes(a.kin, a.cfg):
        keep[st.backswing_start : st.hold_end + 1] = False
    out = {"frames": int(keep.sum()), "target_pct": JITTER_TARGET_PCT}
    for p in ("elbow", "wrist"):
        xy = a.raw[[f"{p}_x", f"{p}_y"]].where(a.raw[f"{p}_vis"] >= a.cfg.min_visibility)
        d = np.hypot(*(xy - xy.rolling(JITTER_WINDOW, center=True, min_periods=1).median()).to_numpy().T)
        d = d[keep]
        out[f"{p}_pct"] = float(np.nanmedian(d) / a.kin.L * 100) if keep.sum() and not np.all(np.isnan(d)) else None
    vals = [out["elbow_pct"], out["wrist_pct"]]
    out["ok"] = None if None in vals else max(vals) <= JITTER_TARGET_PCT
    return out


def crop_skip_reason(pid: str, raw: pd.DataFrame, frame_w: int, frame_h: int, cfg: Config) -> str | None:
    """A crop must keep the whole player in frame: the base keypoint box has to lie inside the cropped frame."""
    if not pid.startswith("crop_"):
        return None
    _, (x0, y0, x1, y1) = perturb.apply(pid, np.zeros((frame_h, frame_w, 3), np.uint8), cfg.max_width)
    xs, ys = [], []
    for p in ("nose", "ear", "shoulder", "elbow", "wrist", "hip", "bridge_wrist"):
        seen = raw[f"{p}_vis"] >= cfg.min_visibility
        xs += list(raw.loc[seen, f"{p}_x"].dropna())
        ys += list(raw.loc[seen, f"{p}_y"].dropna())
    if not xs:
        return "no visible keypoints in the base run"
    if min(xs) < x0 or max(xs) > x1 or min(ys) < y0 or max(ys) > y1:
        return "player keypoints reach the cropped edge"
    return None


def run_clip(
    video: Path, cfg: Config, cache_dir: Path = CACHE_DIR, progress: Callable[[str], None] | None = None,
    perturbations: tuple[str, ...] = perturb.PERTURBATIONS,
) -> dict:
    """Run every perturbation on one clip and return the report as a plain dict (numbers only)."""
    if not video.is_file():
        raise VideoError(f"Cannot open video: {video}")
    runs: dict[str, Run] = {}
    info: dict[str, dict] = {}
    base_analysis: Analysis | None = None
    frame_w = frame_h = 0
    video_s = 0.0
    for pid in ("base", *[p for p in perturbations if p != "base"]):
        if pid != "base":
            reason = crop_skip_reason(pid, base_analysis.raw, frame_w, frame_h, cfg)
            if reason:
                info[pid] = {"status": "skipped", "reason": reason}
                continue
        if progress:
            progress(pid)
        t0 = time.perf_counter()
        raw, meta = extract_track(video, cfg, cache_dir=cache_dir, perturbation=pid)
        elapsed = time.perf_counter() - t0
        try:
            a = analyze_track(raw, meta, cfg)
        except VideoError as e:
            if pid == "base":
                raise
            info[pid] = {"status": "failed", "reason": str(e)}
            runs[pid] = Run(pid, meta.frame_offset, meta.fps, pd.DataFrame(columns=["contact_frame"]))
            continue
        if pid == "base":
            base_analysis, frame_w, frame_h = a, meta.width, meta.height
            video_s = (len(raw) + meta.frame_offset) / meta.fps
        runs[pid] = Run(pid, meta.frame_offset, meta.fps, a.metrics if len(a.metrics) else pd.DataFrame(columns=["contact_frame"]))
        info[pid] = {
            "status": "run", "shots": len(a.metrics), "frame_offset": meta.frame_offset, "cached": meta.from_cache,
            "pose_s_per_video_s": None if meta.from_cache else round(elapsed / video_s, 3),
        }
    report = compare(runs, cfg)
    report.update({
        "clip": video.stem, "clip_sha256": clip_sha256(video)[:16], "fps": runs["base"].fps,
        "frames": len(base_analysis.raw), "video_s": round(video_s, 3),
        "settings": {"arm": cfg.arm, "backend": cfg.backend, "model": cfg.model, "max_width": cfg.max_width, "filter": cfg.filter},
        "perturbations": info, "jitter": jitter(base_analysis),
    })
    return report
