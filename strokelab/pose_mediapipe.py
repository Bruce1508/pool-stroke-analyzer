"""Default pose backend: MediaPipe Pose Landmarker (33 landmarks). Mirrors pose_rtmpose.py for the dispatch in pose.py."""

from __future__ import annotations

import urllib.request
from contextlib import contextmanager
from importlib.metadata import version
from pathlib import Path
from typing import Callable, Iterator

import numpy as np

from .config import Config

POSE_CONFIDENCE = 0.5  # MediaPipe detection, presence and tracking confidence

MODEL_URL = (
    "https://storage.googleapis.com/mediapipe-models/pose_landmarker/"
    "pose_landmarker_{name}/float16/latest/pose_landmarker_{name}.task"
)


def ensure_model(name: str = "full", cache_dir: str | Path | None = None) -> Path:
    """Return the path of the MediaPipe pose model, downloading it on first use."""
    if name not in ("lite", "full", "heavy"):
        raise ValueError("model must be lite, full or heavy")
    from .pose import model_dir

    cache = Path(cache_dir or model_dir())
    path = cache / f"pose_landmarker_{name}.task"
    if not path.exists():
        cache.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".part")
        urllib.request.urlretrieve(MODEL_URL.format(name=name), tmp)
        tmp.replace(path)
    return path


def settings(cfg: Config) -> dict:
    """Cache key part: confidence, package version, model file and this module."""
    from .pose import _file_sha256

    return {
        "confidence": POSE_CONFIDENCE, "mediapipe": version("mediapipe"),
        "model_file": _file_sha256(ensure_model(cfg.model)), "mediapipe_code": _file_sha256(__file__),
    }


@contextmanager
def pose_model(cfg: Config) -> Iterator[Callable[[np.ndarray, int], list]]:
    """Yields detect(rgb frame, timestamp ms) -> detected poses."""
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
