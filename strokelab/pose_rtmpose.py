"""Optional pose backend: RTMPose body (COCO-17) through rtmlib and ONNX Runtime (B1-8, D33).

It yields the same detect(rgb, ts_ms) -> poses as the MediaPipe model in pose.py, with each pose as 33
landmarks in MediaPipe order, so extract_track and the rest of the pipeline do not know which backend ran.
"""

from __future__ import annotations

from contextlib import contextmanager
from importlib.metadata import version
from pathlib import Path
from types import SimpleNamespace
from typing import Callable, Iterator

import numpy as np

from .config import Config

INSTALL_HINT = "The rtmpose backend needs rtmlib and onnxruntime: pip install -r requirements-rtmpose.txt"

# Config.model -> rtmlib Body mode: YOLOX person detector plus RTMPose s, m or x, body7 weights.
MODES = {"lite": "lightweight", "full": "balanced", "heavy": "performance"}

# COCO-17 index -> MediaPipe index. Both name sides from the person's own view.
COCO_TO_MEDIAPIPE = {
    0: 0, 1: 2, 2: 5, 3: 7, 4: 8, 5: 11, 6: 12, 7: 13, 8: 14,
    9: 15, 10: 16, 11: 23, 12: 24, 13: 25, 14: 26, 15: 27, 16: 28,
}
N_MEDIAPIPE = 33


def _rtmlib():
    try:
        import onnxruntime  # noqa: F401
        import rtmlib
        from rtmlib.tools.file import download_checkpoint
    except ImportError as e:
        raise ImportError(INSTALL_HINT) from e
    return rtmlib, download_checkpoint


def ensure_models(name: str) -> tuple[Path, Path]:
    """Paths of the detector and pose ONNX files, downloaded from OpenMMLab on first use."""
    from .pose import model_dir

    rtmlib, download = _rtmlib()
    if name not in MODES:
        raise ValueError("model must be lite, full or heavy")
    mode = rtmlib.Body.MODE[MODES[name]]
    target = str(model_dir() / "rtmlib")
    return Path(download(mode["det"], target)), Path(download(mode["pose"], target))


def settings(cfg: Config) -> dict:
    """Cache key part: backend, weight files, package versions and this module."""
    from .pose import _file_sha256

    det, est = ensure_models(cfg.model)
    return {
        "backend": "rtmpose", "det_file": _file_sha256(det), "pose_file": _file_sha256(est),
        "rtmlib": version("rtmlib"), "onnxruntime": version("onnxruntime"), "rtmpose_code": _file_sha256(__file__),
    }


def _load(name: str) -> tuple[Callable, Callable]:
    """Build detector(bgr) -> boxes and estimator(rgb, bboxes) -> (keypoints px, scores)."""
    rtmlib, _ = _rtmlib()
    det, est = ensure_models(name)
    mode = rtmlib.Body.MODE[MODES[name]]
    detector = rtmlib.YOLOX(str(det), model_input_size=mode["det_input_size"], backend="onnxruntime", device="cpu")
    estimator = rtmlib.RTMPose(str(est), model_input_size=mode["pose_input_size"], backend="onnxruntime", device="cpu")
    return detector, estimator


def to_landmarks(keypoints: np.ndarray, scores: np.ndarray, width: int, height: int) -> list[SimpleNamespace]:
    """One COCO-17 pose in pixels -> 33 MediaPipe-order landmarks, x and y as a share of the frame.

    MediaPipe points COCO lacks, and non-finite keypoints, are NaN with visibility 0. The SimCC score is
    used as visibility, clipped to [0, 1]; it is a confidence, not a calibrated probability."""
    lms = [SimpleNamespace(x=np.nan, y=np.nan, visibility=0.0) for _ in range(N_MEDIAPIPE)]
    for c, m in COCO_TO_MEDIAPIPE.items():
        x, y, s = float(keypoints[c, 0]), float(keypoints[c, 1]), float(scores[c])
        if np.isfinite([x, y, s]).all():
            lms[m] = SimpleNamespace(x=x / width, y=y / height, visibility=min(max(s, 0.0), 1.0))
    return lms


@contextmanager
def pose_model(cfg: Config) -> Iterator[Callable[[np.ndarray, int], list]]:
    """Yields detect(rgb frame, timestamp ms) -> poses. Each frame is independent; the timestamp is unused."""
    import cv2

    detector, estimator = _load(cfg.model)

    def detect(rgb: np.ndarray, ts: int) -> list:
        # YOLOX takes BGR as rtmlib feeds it; the RTMPose SDK pipeline.json normalizes with to_rgb true.
        boxes = detector(cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR))
        if len(boxes) == 0:  # RTMPose would pose the whole frame and invent a person
            return []
        kps, scores = estimator(rgb, bboxes=boxes)
        h, w = rgb.shape[:2]
        return [to_landmarks(k, s, w, h) for k, s in zip(kps, scores)]

    yield detect
