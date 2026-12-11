"""Pixel perturbations for the reliability harness (docs/RELIABILITY.md).

Each one changes what the pose model sees, not the stroke. `apply` also returns the box the
transformed frame covers in original-frame pixels, so keypoints map back to original pixels (D17).
"""

from __future__ import annotations

import numpy as np

CROP_FRACTION = 0.08  # share of the frame removed by crop_l, crop_r and crop_t
BRIGHTNESS = 0.15  # bright_p multiplies pixels by 1 + this, bright_m by 1 - this
SKIP_FRAMES = 3  # frames skip3 drops from the start

PERTURBATIONS = ("base", "crop_l", "crop_r", "crop_t", "down50", "up2", "bright_p", "bright_m", "skip3")

Box = tuple[float, float, float, float]  # x0, y0, x1, y1 in original-frame pixels


def _check(perturbation: str) -> None:
    if perturbation not in PERTURBATIONS:
        raise ValueError(f"Unknown perturbation {perturbation!r}. Choose from: {', '.join(PERTURBATIONS)}")


def skipped_frames(perturbation: str) -> int:
    """Frames dropped from the start. The harness adds this back when it matches contact times."""
    _check(perturbation)
    return SKIP_FRAMES if perturbation == "skip3" else 0


def _scale_brightness(frame: np.ndarray, factor: float) -> np.ndarray:
    return np.clip(frame.astype(np.float32) * factor, 0, 255).round().astype(np.uint8)


def apply(perturbation: str, frame: np.ndarray, max_width: int) -> tuple[np.ndarray, Box]:
    """Return the transformed BGR frame and the box it covers in the original frame.

    `down50` halves the width the model would see after its `max_width` resize (D18).
    """
    import cv2

    _check(perturbation)
    h, w = frame.shape[:2]
    cut_x, cut_y = round(w * CROP_FRACTION), round(h * CROP_FRACTION)
    full: Box = (0.0, 0.0, float(w), float(h))
    if perturbation == "crop_l":
        return frame[:, cut_x:], (float(cut_x), 0.0, float(w), float(h))
    if perturbation == "crop_r":
        return frame[:, : w - cut_x], (0.0, 0.0, float(w - cut_x), float(h))
    if perturbation == "crop_t":
        return frame[cut_y:], (0.0, float(cut_y), float(w), float(h))
    if perturbation == "down50":
        half = round(min(w, max_width) / 2)
        return cv2.resize(frame, (half, round(h * half / w)), interpolation=cv2.INTER_AREA), full
    if perturbation == "up2":
        return cv2.resize(frame, (w * 2, h * 2), interpolation=cv2.INTER_LINEAR), full
    if perturbation == "bright_p":
        return _scale_brightness(frame, 1 + BRIGHTNESS), full
    if perturbation == "bright_m":
        return _scale_brightness(frame, 1 - BRIGHTNESS), full
    return frame, full


def to_original(x_norm: float, y_norm: float, box: Box) -> tuple[float, float]:
    """Map a point in normalized coordinates of the transformed frame to original-frame pixels."""
    x0, y0, x1, y1 = box
    return x0 + x_norm * (x1 - x0), y0 + y_norm * (y1 - y0)
