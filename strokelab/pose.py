"""Video -> per-frame keypoints with MediaPipe Pose Landmarker."""

from __future__ import annotations

import os
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import numpy as np
import pandas as pd

from .config import Config

# MediaPipe landmark indices as (left, right). Left/right are the player's own sides.
_LANDMARKS = {
    "ear": (7, 8),
    "shoulder": (11, 12),
    "elbow": (13, 14),
    "wrist": (15, 16),
    "hip": (23, 24),
}
NOSE = 0

# Points stored in a track. "bridge_wrist" is the wrist of the front (bridge) hand.
POINTS = ("nose", "ear", "shoulder", "elbow", "wrist", "hip", "bridge_wrist")

MODEL_URL = (
    "https://storage.googleapis.com/mediapipe-models/pose_landmarker/"
    "pose_landmarker_{name}/float16/latest/pose_landmarker_{name}.task"
)


class VideoError(ValueError):
    """The video cannot be analyzed. The message is written for the user."""


@dataclass
class VideoMeta:
    path: str
    fps: float
    width: int
    height: int
    n_frames: int


def landmark_indices(arm: str) -> dict[str, int]:
    """Map track point names to MediaPipe indices for a right- or left-armed player."""
    if arm not in ("right", "left"):
        raise ValueError("arm must be 'right' or 'left'")
    stroke, bridge = (1, 0) if arm == "right" else (0, 1)
    idx = {name: pair[stroke] for name, pair in _LANDMARKS.items()}
    idx["bridge_wrist"] = _LANDMARKS["wrist"][bridge]
    idx["nose"] = NOSE
    return idx


def ensure_model(name: str = "full", cache_dir: str | Path | None = None) -> Path:
    """Return the path of the pose model, downloading it on first use."""
    if name not in ("lite", "full", "heavy"):
        raise ValueError("model must be lite, full or heavy")
    default_dir = Path.home() / ".cache" / "strokelab"
    cache = Path(cache_dir or os.environ.get("STROKELAB_MODEL_DIR", default_dir))
    path = cache / f"pose_landmarker_{name}.task"
    if not path.exists():
        cache.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".part")
        urllib.request.urlretrieve(MODEL_URL.format(name=name), tmp)
        tmp.replace(path)
    return path


def empty_row(frame: int, t: float) -> dict:
    row = {"frame": frame, "t": t}
    for p in POINTS:
        row[f"{p}_x"] = np.nan
        row[f"{p}_y"] = np.nan
        row[f"{p}_vis"] = 0.0
    return row


def _pick_largest(poses) -> list | None:
    best, best_area = None, -1.0
    for lms in poses:
        xs = [p.x for p in lms]
        ys = [p.y for p in lms]
        area = (max(xs) - min(xs)) * (max(ys) - min(ys))
        if area > best_area:
            best, best_area = lms, area
    return best


def extract_track(
    video_path: str | Path,
    cfg: Config,
    progress: Callable[[int, int], None] | None = None,
) -> tuple[pd.DataFrame, VideoMeta]:
    """Run pose estimation on every frame. Coordinates are in original video pixels."""
    import cv2
    import mediapipe as mp
    from mediapipe.tasks import python as mp_python
    from mediapipe.tasks.python import vision

    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        raise VideoError(f"Cannot open video: {video_path}")
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    n_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)

    options = vision.PoseLandmarkerOptions(
        base_options=mp_python.BaseOptions(model_asset_path=str(ensure_model(cfg.model))),
        running_mode=vision.RunningMode.VIDEO,
        num_poses=cfg.num_poses,
        min_pose_detection_confidence=0.5,
        min_pose_presence_confidence=0.5,
        min_tracking_confidence=0.5,
    )
    idx = landmark_indices(cfg.arm)
    rows: list[dict] = []
    width = height = 0
    last_ts = -1
    with vision.PoseLandmarker.create_from_options(options) as landmarker:
        i = 0
        while True:
            ok, frame = cap.read()
            if not ok:
                break
            height, width = frame.shape[:2]
            if width > cfg.max_width:
                small = cv2.resize(frame, (cfg.max_width, round(height * cfg.max_width / width)))
            else:
                small = frame
            rgb = cv2.cvtColor(small, cv2.COLOR_BGR2RGB)
            ts = max(int(round(i * 1000.0 / fps)), last_ts + 1)
            last_ts = ts
            result = landmarker.detect_for_video(
                mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb), ts
            )
            row = empty_row(i, i / fps)
            pose = _pick_largest(result.pose_landmarks) if result.pose_landmarks else None
            if pose is not None:
                for name, k in idx.items():
                    lm = pose[k]
                    row[f"{name}_x"] = lm.x * width
                    row[f"{name}_y"] = lm.y * height
                    vis = getattr(lm, "visibility", None)
                    row[f"{name}_vis"] = 1.0 if vis is None else float(vis)
            rows.append(row)
            i += 1
            if progress and i % 10 == 0:
                progress(i, max(n_frames, i))
    cap.release()
    if not rows:
        raise VideoError("Video has no readable frames")
    if progress:
        progress(i, i)
    meta = VideoMeta(str(video_path), float(fps), width, height, len(rows))
    return pd.DataFrame(rows), meta
