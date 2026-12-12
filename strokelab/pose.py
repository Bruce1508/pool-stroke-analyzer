"""Video -> per-frame keypoints with MediaPipe Pose Landmarker, or RTMPose (pose_rtmpose.py, D33)."""

from __future__ import annotations

import hashlib
import json
import os
import urllib.request
import warnings
from contextlib import contextmanager
from dataclasses import dataclass, field
from functools import lru_cache
from importlib.metadata import version
from pathlib import Path
from typing import Callable, Iterator

import numpy as np
import pandas as pd

from . import perturb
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

CACHE_DIR = Path("cache")  # keypoint cache, gitignored
POSE_CONFIDENCE = 0.5  # MediaPipe detection, presence and tracking confidence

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
    frame_offset: int = 0  # frames dropped from the start by the perturbation; track frames count from 0
    from_cache: bool = field(default=False, compare=False)  # keypoints were read from the cache, not computed


def landmark_indices(arm: str) -> dict[str, int]:
    """Map track point names to MediaPipe indices for a right- or left-armed player."""
    if arm not in ("right", "left"):
        raise ValueError("arm must be 'right' or 'left'")
    stroke, bridge = (1, 0) if arm == "right" else (0, 1)
    idx = {name: pair[stroke] for name, pair in _LANDMARKS.items()}
    idx["bridge_wrist"] = _LANDMARKS["wrist"][bridge]
    idx["nose"] = NOSE
    return idx


def model_dir() -> Path:
    return Path(os.environ.get("STROKELAB_MODEL_DIR", Path.home() / ".cache" / "strokelab"))


def ensure_model(name: str = "full", cache_dir: str | Path | None = None) -> Path:
    """Return the path of the MediaPipe pose model, downloading it on first use."""
    if name not in ("lite", "full", "heavy"):
        raise ValueError("model must be lite, full or heavy")
    cache = Path(cache_dir or model_dir())
    path = cache / f"pose_landmarker_{name}.task"
    if not path.exists():
        cache.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".part")
        urllib.request.urlretrieve(MODEL_URL.format(name=name), tmp)
        tmp.replace(path)
    return path


def _file_sha256(path: str | Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


@lru_cache(maxsize=8)
def _clip_hash(path: str, mtime_ns: int, size: int) -> str:
    return _file_sha256(path)


def clip_sha256(path: str | Path) -> str:
    """Hash of the clip bytes, computed once per file version."""
    st = os.stat(path)
    return _clip_hash(str(path), st.st_mtime_ns, st.st_size)


def cache_path(
    video_path: str | Path, cfg: Config, cache_dir: str | Path = CACHE_DIR, perturbation: str = "base"
) -> Path:
    """Cache file for a clip's keypoints.

    A change to the clip, perturbation, backend, model file, pose settings, this module, perturb.py or the
    backend and OpenCV versions changes it.
    """
    import cv2

    settings = {
        "arm": cfg.arm, "model": cfg.model, "max_width": cfg.max_width, "num_poses": cfg.num_poses,
        "opencv": cv2.__version__, "pose_code": _file_sha256(__file__),
        "perturb_code": _file_sha256(perturb.__file__), "crop": cfg.crop,
    }
    if cfg.backend == "mediapipe":
        settings |= {
            "confidence": POSE_CONFIDENCE, "mediapipe": version("mediapipe"),
            "model_file": _file_sha256(ensure_model(cfg.model)),
        }
    elif cfg.backend == "rtmpose":
        from . import pose_rtmpose

        settings |= pose_rtmpose.settings(cfg)
    else:
        raise ValueError(f"backend must be 'mediapipe' or 'rtmpose', not {cfg.backend!r}")
    if cfg.crop == "track":
        from . import trackcrop

        settings |= {
            "crop_code": _file_sha256(trackcrop.__file__), "crop_step": cfg.crop_step, "crop_margin": cfg.crop_margin,
            "crop_detect_width": cfg.crop_detect_width, "crop_smooth_s": cfg.crop_smooth_s,
            "crop_min_share": cfg.crop_min_share,
        }
    key = hashlib.sha256(json.dumps(settings, sort_keys=True).encode()).hexdigest()[:12]
    return Path(cache_dir) / clip_sha256(video_path)[:16] / f"{perturbation}_{cfg.model}_{key}.csv"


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
        area = (np.nanmax(xs) - np.nanmin(xs)) * (np.nanmax(ys) - np.nanmin(ys))  # RTMPose leaves points NaN
        if area > best_area:
            best, best_area = lms, area
    return best


@contextmanager
def _pose_model(cfg: Config) -> Iterator[Callable[[np.ndarray, int], list]]:
    """Build the pose model. Yields detect(rgb frame, timestamp ms) -> detected poses."""
    if cfg.backend == "rtmpose":
        from .pose_rtmpose import pose_model

        with pose_model(cfg) as detect:
            yield detect
        return
    import mediapipe as mp
    from mediapipe.tasks import python as mp_python
    from mediapipe.tasks.python import vision

    options = vision.PoseLandmarkerOptions(
        base_options=mp_python.BaseOptions(model_asset_path=str(ensure_model(cfg.model))),
        running_mode=vision.RunningMode.VIDEO,
        num_poses=cfg.num_poses,
        min_pose_detection_confidence=POSE_CONFIDENCE,
        min_pose_presence_confidence=POSE_CONFIDENCE,
        min_tracking_confidence=POSE_CONFIDENCE,
    )
    with vision.PoseLandmarker.create_from_options(options) as landmarker:
        yield lambda rgb, ts: landmarker.detect_for_video(
            mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb), ts
        ).pose_landmarks


def extract_track(
    video_path: str | Path,
    cfg: Config,
    progress: Callable[[int, int], None] | None = None,
    cache_dir: str | Path = CACHE_DIR,
    perturbation: str = "base",
) -> tuple[pd.DataFrame, VideoMeta]:
    """Run pose estimation on every frame, or read the cached run.

    The perturbation changes only what the model sees. Coordinates are in original video pixels and
    frames count from 0 after the skipped ones (D17).
    """
    import cv2

    skip = perturb.skipped_frames(perturbation)
    if cfg.crop not in ("none", "track"):
        raise ValueError(f"crop must be 'none' or 'track', not {cfg.crop!r}")

    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        raise VideoError(f"Cannot open video: {video_path}")
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    n_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    from .trackio import load_track, write_track

    cached = cache_path(video_path, cfg, cache_dir, perturbation)
    if cached.exists():
        try:
            raw, _ = load_track(cached)
        except VideoError as e:
            warnings.warn(f"Ignoring bad keypoint cache, running pose again: {e}")
        else:
            ok, frame = cap.read()
            cap.release()
            if not ok:
                raise VideoError("Video has no readable frames")
            if progress:
                progress(len(raw), len(raw))
            height, width = frame.shape[:2]
            return raw, VideoMeta(str(video_path), float(fps), width, height, len(raw), skip, from_cache=True)

    idx = landmark_indices(cfg.arm)
    windows = None
    if cfg.crop == "track":
        from .trackcrop import player_boxes

        windows = player_boxes(video_path, cfg)
    rows: list[dict] = []
    width = height = 0
    last_ts = -1
    with _pose_model(cfg) as detect:
        i = 0
        for _ in range(skip):
            cap.read()
        while True:
            ok, frame = cap.read()
            if not ok:
                break
            height, width = frame.shape[:2]
            ox = oy = 0
            if windows is not None:
                ox, oy, x1, y1 = windows[min(skip + i, len(windows) - 1)]
                frame = frame[oy:y1, ox:x1]
            seen, box = perturb.apply(perturbation, frame, cfg.max_width)
            box = (box[0] + ox, box[1] + oy, box[2] + ox, box[3] + oy)
            if seen.shape[1] > cfg.max_width:
                small = cv2.resize(seen, (cfg.max_width, round(seen.shape[0] * cfg.max_width / seen.shape[1])))
            else:
                small = seen
            rgb = cv2.cvtColor(small, cv2.COLOR_BGR2RGB)
            ts = max(int(round(i * 1000.0 / fps)), last_ts + 1)
            last_ts = ts
            poses = detect(rgb, ts)
            row = empty_row(i, i / fps)
            pose = _pick_largest(poses) if poses else None
            if pose is not None:
                for name, k in idx.items():
                    lm = pose[k]
                    row[f"{name}_x"], row[f"{name}_y"] = perturb.to_original(lm.x, lm.y, box)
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
    raw = pd.DataFrame(rows)
    write_track(raw, cached)
    return raw, VideoMeta(str(video_path), float(fps), width, height, len(rows), skip)
