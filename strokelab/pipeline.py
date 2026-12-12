"""End-to-end analysis: video or raw keypoints -> shots and metrics."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

import pandas as pd

from .config import Config
from .ball import ReadGray, ball_contact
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


def analyze_track(raw: pd.DataFrame, meta: VideoMeta, cfg: Config, read_gray: ReadGray | None = None) -> Analysis:
    """Shots and metrics from a raw track. `read_gray(frame)` gives video frames for the cue-ball contact (D25)."""
    if cfg.contact_source not in ("proxy", "ball"):
        raise ValueError(f"contact_source must be 'proxy' or 'ball', not {cfg.contact_source!r}")
    warnings: list[str] = []
    if meta.fps < cfg.check_min_fps:
        warnings.append(
            f"Video is {meta.fps:.0f} fps. Contact timing and pause length are too coarse below "
            f"{cfg.check_min_fps:.0f} fps. Film at 60 fps or more for usable numbers."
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
    for shot in shots:
        shot.proxy_contact = shot.final.contact
        if read_gray is not None:
            shot.ball_contact = ball_contact(read_gray, shot.final, track, kin, cfg)
        if cfg.contact_source == "ball":
            if shot.ball_contact is None:
                warnings.append(
                    f"Shot {shot.index}: cue ball contact "
                    + ("needs the video" if read_gray is None else "not found")
                    + ", using the speed proxy."
                )
            else:
                shot.final.contact = shot.ball_contact
    rows = [shot_metrics(track, kin, shot, cfg, raw) for shot in shots]
    metrics = pd.DataFrame(rows)
    return Analysis(meta, cfg, raw, track, kin, shots, metrics, warnings)


def analyze_video(
    path: str | Path,
    cfg: Config,
    progress: Callable[[int, int], None] | None = None,
) -> Analysis:
    raw, meta = extract_track(path, cfg, progress)
    with VideoGray(path) as read_gray:
        return analyze_track(raw, meta, cfg, read_gray)


class VideoGray:
    """Gray frames of a video by index. Keeps only the last frame read, so memory does not grow with the clip."""

    def __init__(self, path: str | Path):
        import cv2

        self._cv2, self._cap, self._last, self._next = cv2, cv2.VideoCapture(str(path)), (None, None), 0

    def __call__(self, i: int):
        if self._last[0] != i:
            if i != self._next:
                self._cap.set(self._cv2.CAP_PROP_POS_FRAMES, i)
            ok, frame = self._cap.read()
            self._next = i + 1
            self._last = (i, self._cv2.cvtColor(frame, self._cv2.COLOR_BGR2GRAY) if ok else None)
        return self._last[1]

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self._cap.release()
