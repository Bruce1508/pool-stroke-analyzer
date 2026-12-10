"""Keypoint cleaning and the 1-D signals that stroke detection runs on."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy.signal import savgol_filter

from .config import Config
from .pose import POINTS


def _odd(n: int) -> int:
    return n if n % 2 == 1 else n + 1


def smooth(
    values: np.ndarray, window: int, polyorder: int = 2, deriv: int = 0, delta: float = 1.0
) -> np.ndarray:
    """Savitzky-Golay filter applied separately to each run without NaNs.

    With deriv=1 it returns a smoothed derivative. Runs shorter than the window are
    left as they are (or NaN for derivatives)."""
    out = values.astype(float).copy()
    valid = ~np.isnan(out)
    if not valid.any():
        return out
    edges = np.flatnonzero(np.diff(np.concatenate(([0], valid.astype(int), [0]))))
    if deriv:
        result = np.full_like(out, np.nan)
    else:
        result = out
    for start, stop in zip(edges[::2], edges[1::2]):
        if stop - start >= window:
            result[start:stop] = savgol_filter(
                out[start:stop], window, polyorder, deriv=deriv, delta=delta
            )
    return result


def clean_track(raw: pd.DataFrame, fps: float, cfg: Config) -> pd.DataFrame:
    """Drop low-confidence keypoints, fill short gaps, smooth."""
    df = raw.copy()
    max_gap = max(1, int(round(cfg.max_gap_s * fps)))
    window = _odd(max(5, int(round(cfg.smooth_window_s * fps))))
    for p in POINTS:
        bad = df[f"{p}_vis"] < cfg.min_visibility
        for axis in ("x", "y"):
            s = df[f"{p}_{axis}"].where(~bad)
            s = s.interpolate(limit=max_gap, limit_area="inside")
            df[f"{p}_{axis}"] = smooth(s.to_numpy(), window)
    return df


@dataclass
class Kinematics:
    """Signals in upper-arm units (L). u: forward position of the grip wrist."""

    L: float  # upper arm length in pixels
    sign: int  # +1 if the player faces +x in the image, -1 otherwise
    u: np.ndarray  # grip wrist position along the stroke direction, relative to shoulder
    v: np.ndarray  # du/dt in L per second
    v_still: np.ndarray  # heavily smoothed du/dt, for deciding whether the arm is still
    head_y: np.ndarray  # head height in pixels (image y, down is positive)
    down: np.ndarray  # True when the player is down in stance
    fps: float


def kinematics(df: pd.DataFrame, fps: float, cfg: Config) -> Kinematics:
    sx, sy = df["shoulder_x"].to_numpy(), df["shoulder_y"].to_numpy()
    ex, ey = df["elbow_x"].to_numpy(), df["elbow_y"].to_numpy()
    wx = df["wrist_x"].to_numpy()
    bx = df["bridge_wrist_x"].to_numpy()

    upper = np.hypot(ex - sx, ey - sy)
    if np.all(np.isnan(upper)):
        raise ValueError("Shoulder and elbow were never detected. Check camera angle and arm setting.")
    L = float(np.nanmedian(upper))

    facing = np.nanmedian(bx - wx)
    sign = 1 if (np.isnan(facing) or facing >= 0) else -1

    u = sign * (wx - sx) / L
    # Differentiating keypoints amplifies their jitter, so use a smoothed derivative.
    vwin = _odd(max(5, int(round(cfg.velocity_window_s * fps))))
    v = smooth(u, vwin, polyorder=2, deriv=1, delta=1.0 / fps)
    swin = _odd(max(5, int(round(cfg.still_window_s * fps))))
    v_still = smooth(u, swin, polyorder=2, deriv=1, delta=1.0 / fps)

    head = df[["nose_y", "ear_y"]].to_numpy()
    with np.errstate(all="ignore"):
        head_y = np.where(np.all(np.isnan(head), axis=1), np.nan, np.nanmean(head, axis=1))
    head_y = smooth(head_y, swin)  # head moves slowly, so smooth it hard

    with np.errstate(invalid="ignore"):
        low_level = np.nanpercentile(sy, 90)
        down = sy > low_level - cfg.down_margin * L
    down &= ~np.isnan(sy)

    return Kinematics(
        L=L, sign=sign, u=u, v=v, v_still=v_still, head_y=head_y, down=down, fps=fps
    )
