"""Tracked crop: find the player cheaply, then run the pose model on a window that follows them (B1-7, D26)."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd

from .config import Config


def player_boxes(video_path: str | Path, cfg: Config) -> np.ndarray:
    """One (x0, y0, x1, y1) crop window per frame, in original pixels, all of the same size.

    Pass 1 runs the lite model on every `crop_step`-th frame at `crop_detect_width`. The landmark box is
    filled across frames without a detection, smoothed with a rolling median, widened by `crop_margin`
    on every side (at least `crop_min_share` of the frame) and turned into a fixed-size window centred on the player and kept inside the frame.
    The window is sized to contain the player in every frame, so a fast-moving player gets a larger window."""
    import cv2

    from . import pose
    from .pose_mediapipe import POSE_CONFIDENCE

    if cfg.crop_step < 1 or cfg.crop_margin < 0 or cfg.crop_smooth_s <= 0 or cfg.crop_detect_width < 1 or not 0 < cfg.crop_min_share <= 1:
        raise ValueError(
            "crop_step must be 1 or more, crop_margin 0 or more, crop_smooth_s above 0, "
            "crop_detect_width 1 or more and crop_min_share in (0, 1]"
        )
    detect_cfg = replace(cfg, model="lite", max_width=cfg.crop_detect_width, crop="none")
    cap = cv2.VideoCapture(str(video_path))
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    found: dict[int, tuple[float, float, float, float]] = {}
    n = 0
    width = height = 0
    with pose._pose_model(detect_cfg) as detect:
        while True:
            ok, frame = cap.read()
            if not ok:
                break
            height, width = frame.shape[:2]
            if n % cfg.crop_step == 0:
                small = frame
                if width > cfg.crop_detect_width:
                    small = cv2.resize(frame, (cfg.crop_detect_width, round(height * cfg.crop_detect_width / width)))
                poses = detect(cv2.cvtColor(small, cv2.COLOR_BGR2RGB), int(round(n * 1000.0 / fps)))
                lms = pose._pick_largest(poses) if poses else None
                if lms is not None:
                    seen = [p for p in lms if getattr(p, "visibility", None) is None or p.visibility >= POSE_CONFIDENCE]
                    xs, ys = [p.x * width for p in seen], [p.y * height for p in seen]
                    if xs:
                        found[n] = (min(xs), min(ys), max(xs), max(ys))
            n += 1
    cap.release()
    if not found:
        raise pose.VideoError("No player was found to crop to. Check the camera angle or use crop=none.")

    idx = np.arange(n)
    known = np.array(sorted(found))
    box = np.column_stack([np.interp(idx, known, [found[k][c] for k in known]) for c in range(4)])
    window = max(1, int(round(cfg.crop_smooth_s * fps)) | 1)
    raw = box
    box = pd.DataFrame(box).rolling(window, center=True, min_periods=1).median().to_numpy()

    cx, cy = (box[:, 0] + box[:, 2]) / 2, (box[:, 1] + box[:, 3]) / 2
    # The window is centred on the smoothed box, so it must reach the unsmoothed box in every frame, lag included.
    reach_x = np.maximum(cx - raw[:, 0], raw[:, 2] - cx).max()
    reach_y = np.maximum(cy - raw[:, 1], raw[:, 3] - cy).max()
    size_x = min(width, max(2 * reach_x * (1 + 2 * cfg.crop_margin), cfg.crop_min_share * width))
    size_y = min(height, max(2 * reach_y * (1 + 2 * cfg.crop_margin), cfg.crop_min_share * height))
    x0 = np.clip(np.round(cx - size_x / 2), 0, width - size_x).astype(int)
    y0 = np.clip(np.round(cy - size_y / 2), 0, height - size_y).astype(int)
    sx, sy = int(round(size_x)), int(round(size_y))
    return np.column_stack([x0, y0, x0 + sx, y0 + sy])
