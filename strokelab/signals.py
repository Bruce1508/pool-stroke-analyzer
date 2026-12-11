"""Keypoint cleaning and the 1-D signals that stroke detection runs on."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy.signal import savgol_filter

from .config import Config
from .pose import POINTS, VideoError


def upper_arm_length(df: pd.DataFrame) -> float:
    """Median shoulder-elbow distance in pixels. Raises VideoError when the arm is never seen."""
    upper = np.hypot(df["elbow_x"] - df["shoulder_x"], df["elbow_y"] - df["shoulder_y"])
    if upper.isna().all():
        raise VideoError("Shoulder and elbow were never detected. Check camera angle and arm setting.")
    return float(np.nanmedian(upper))


def _odd(n: int) -> int:
    return n if n % 2 == 1 else n + 1


def _valid_runs(values: np.ndarray) -> list[tuple[int, int]]:
    """Start and stop of every run of consecutive non-NaN values."""
    valid = ~np.isnan(values)
    edges = np.flatnonzero(np.diff(np.concatenate(([0], valid.astype(int), [0]))))
    return list(zip(edges[::2], edges[1::2]))


def smooth(
    values: np.ndarray, window: int, polyorder: int = 2, deriv: int = 0, delta: float = 1.0
) -> np.ndarray:
    """Savitzky-Golay filter applied separately to each run without NaNs.

    With deriv=1 it returns a smoothed derivative. Runs shorter than the window are
    left as they are (or NaN for derivatives)."""
    out = values.astype(float).copy()
    if np.isnan(out).all():
        return out
    result = np.full_like(out, np.nan) if deriv else out
    for start, stop in _valid_runs(out):
        if stop - start >= window:
            result[start:stop] = savgol_filter(out[start:stop], window, polyorder, deriv=deriv, delta=delta)
    return result


def _one_euro_pass(x: np.ndarray, fps: float, min_cutoff: float, beta: float, d_cutoff: float) -> np.ndarray:
    def alpha(cutoff: float) -> float:
        return 1.0 / (1.0 + fps / (2.0 * np.pi * cutoff))

    out = np.empty_like(x)
    out[0], speed = x[0], 0.0
    for i in range(1, len(x)):
        speed += alpha(d_cutoff) * ((x[i] - out[i - 1]) * fps - speed)
        out[i] = out[i - 1] + alpha(min_cutoff + beta * abs(speed)) * (x[i] - out[i - 1])
    return out


def one_euro(values: np.ndarray, fps: float, scale: float, min_cutoff: float, beta: float, d_cutoff: float) -> np.ndarray:
    """One Euro filter (Casiez et al. 2012) applied to each run without NaNs, forward then backward.

    Running both ways cancels the lag of the causal filter. `scale` (the upper arm length in pixels)
    makes `beta` a cutoff increase per L/s, so it does not depend on image size."""
    out = values.astype(float).copy()
    for start, stop in _valid_runs(out):
        if stop - start >= 2:
            run = out[start:stop] / scale
            run = _one_euro_pass(run, fps, min_cutoff, beta, d_cutoff)
            out[start:stop] = _one_euro_pass(run[::-1], fps, min_cutoff, beta, d_cutoff)[::-1] * scale
    return out


def clean_track(raw: pd.DataFrame, fps: float, cfg: Config) -> pd.DataFrame:
    """Drop low-confidence keypoints, fill short gaps, smooth."""
    if cfg.filter not in ("savgol", "one_euro"):
        raise ValueError(f"filter must be 'savgol' or 'one_euro', not {cfg.filter!r}")
    df = raw.copy()
    max_gap = max(1, int(round(cfg.max_gap_s * fps)))
    window = _odd(max(5, int(round(cfg.smooth_window_s * fps))))
    L = upper_arm_length(df) if cfg.filter == "one_euro" else 1.0
    for p in POINTS:
        bad = df[f"{p}_vis"] < cfg.min_visibility
        for axis in ("x", "y"):
            s = df[f"{p}_{axis}"].where(~bad)
            s = s.interpolate(limit=max_gap, limit_area="inside")
            if cfg.filter == "one_euro":
                df[f"{p}_{axis}"] = one_euro(
                    s.to_numpy(), fps, L, cfg.one_euro_min_cutoff_hz, cfg.one_euro_beta, cfg.one_euro_d_cutoff_hz
                )
            else:
                df[f"{p}_{axis}"] = smooth(s.to_numpy(), window)
    return df


@dataclass
class Kinematics:
    """Signals in upper-arm units (L). u: forward position of the grip wrist."""

    L: float  # upper arm length in pixels
    sign: int  # +1 if the player faces +x in the image, -1 otherwise
    axis: np.ndarray  # unit vector of the stroke direction in the image
    u: np.ndarray  # grip wrist position along the stroke direction, relative to shoulder
    v: np.ndarray  # du/dt in L per second
    v_still: np.ndarray  # heavily smoothed du/dt, for deciding whether the arm is still
    head_y: np.ndarray  # head height in pixels (image y, down is positive)
    down: np.ndarray  # True when the player is down in stance
    fps: float


def kinematics(df: pd.DataFrame, fps: float, cfg: Config) -> Kinematics:
    sx, sy = df["shoulder_x"].to_numpy(), df["shoulder_y"].to_numpy()
    wx = df["wrist_x"].to_numpy()
    bx = df["bridge_wrist_x"].to_numpy()

    L = upper_arm_length(df)

    wy = df["wrist_y"].to_numpy()
    by = df["bridge_wrist_y"].to_numpy()
    with np.errstate(invalid="ignore"):
        low_level = np.nanpercentile(sy, 90)
        down = sy > low_level - cfg.down_margin * L
    down &= ~np.isnan(sy)

    # Stroke axis: main direction of wrist motion relative to the shoulder while in stance.
    # In a true side view this is close to horizontal; in an angled view it follows the cue.
    rel = np.column_stack([wx - sx, wy - sy])
    ok = down & ~np.isnan(rel).any(axis=1)
    axis = np.array([1.0, 0.0])
    if ok.sum() >= 10:
        centered = rel[ok] - rel[ok].mean(axis=0)
        axis = np.linalg.svd(centered, full_matrices=False)[2][0]
    toward_bridge = np.array([np.nanmedian(bx - wx), np.nanmedian(by - wy)])
    if not np.isnan(toward_bridge).any() and axis @ toward_bridge < 0:
        axis = -axis
    elif np.isnan(toward_bridge).any() and axis[0] < 0:
        axis = -axis
    sign = 1 if axis[0] >= 0 else -1

    u = rel @ axis / L

    # Differentiating keypoints amplifies their jitter, so use a smoothed derivative.
    vwin = _odd(max(5, int(round(cfg.velocity_window_s * fps))))
    v = smooth(u, vwin, polyorder=2, deriv=1, delta=1.0 / fps)
    swin = _odd(max(5, int(round(cfg.still_window_s * fps))))
    v_still = smooth(u, swin, polyorder=2, deriv=1, delta=1.0 / fps)

    head = df[["nose_y", "ear_y"]].to_numpy()
    with np.errstate(all="ignore"):
        head_y = np.where(np.all(np.isnan(head), axis=1), np.nan, np.nanmean(head, axis=1))
    head_y = smooth(head_y, swin)  # head moves slowly, so smooth it hard

    return Kinematics(
        L=L, sign=sign, axis=axis, u=u, v=v, v_still=v_still, head_y=head_y, down=down, fps=fps
    )
