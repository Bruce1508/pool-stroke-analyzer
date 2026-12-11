"""End-to-end analysis: video or raw keypoints -> shots and metrics."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

import pandas as pd

from .config import Config
from .metrics import shot_metrics
from .pose import VideoMeta, extract_track
from .segment import Shot, find_strokes, group_shots
from .signals import Kinematics, clean_track, kinematics


@dataclass
class Analysis:
    meta: VideoMeta
    cfg: Config
    raw: pd.DataFrame
    track: pd.DataFrame
    kin: Kinematics
    shots: list[Shot]
    metrics: pd.DataFrame
    warnings: list[str] = field(default_factory=list)


def analyze_track(raw: pd.DataFrame, meta: VideoMeta, cfg: Config) -> Analysis:
    warnings: list[str] = []
    if meta.fps < 100:
        warnings.append(
            f"Video is {meta.fps:.0f} fps. Contact timing and pause length are coarse below "
            "120 fps. Record in slow motion (120 or 240 fps) for usable numbers."
        )
    detected = (raw["elbow_vis"] >= cfg.min_visibility).mean()
    if detected < 0.5:
        warnings.append(
            f"Stroking elbow was visible in only {detected:.0%} of frames. Film from the side of "
            "your stroking arm, or check the arm setting."
        )

    track = clean_track(raw, meta.fps, cfg)
    kin = kinematics(track, meta.fps, cfg)
    shots = group_shots(find_strokes(kin, cfg), kin, cfg)
    if not shots:
        warnings.append("No strokes found. Check that the whole arm is in frame and the camera is still.")
    rows = [shot_metrics(track, kin, shot, cfg, raw) for shot in shots]
    metrics = pd.DataFrame(rows)
    return Analysis(meta, cfg, raw, track, kin, shots, metrics, warnings)


def analyze_video(
    path: str | Path,
    cfg: Config,
    progress: Callable[[int, int], None] | None = None,
) -> Analysis:
    raw, meta = extract_track(path, cfg, progress)
    return analyze_track(raw, meta, cfg)
