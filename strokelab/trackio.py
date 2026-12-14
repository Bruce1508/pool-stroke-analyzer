"""Read a raw keypoint track saved as CSV by extract_track."""

from __future__ import annotations

import os
import tempfile
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from pandas.util.version import Version

from .pose import POINTS, VideoError

TRACK_COLUMNS = ["frame", "t"] + [f"{p}_{a}" for p in POINTS for a in ("x", "y", "vis")]


# pandas before 3.1 parses some floats a few ulps or more off by default (121 of 600 t values at 240 fps), which changes the fps recovered from t and the x, y and vis values. From 3.1 the default is exact and the option is deprecated.
_EXACT_FLOATS = {"float_precision": "round_trip"} if Version(pd.__version__) < Version("3.1") else {}


def load_track(path: str | Path) -> tuple[pd.DataFrame, float]:
    """Read a raw track CSV with the extract_track columns. Returns the track and its fps."""
    try:
        df = pd.read_csv(path, **_EXACT_FLOATS)
    except (OSError, ValueError) as e:
        raise VideoError(f"Cannot read keypoints CSV {path}: {e}") from e

    def check(bad: list[str], problem: str) -> None:
        if bad:
            raise VideoError(f"Keypoints CSV {path} has {problem}: {', '.join(bad)}")

    check([c for c in TRACK_COLUMNS if c not in df], "missing columns")
    df = df[TRACK_COLUMNS]
    check([c for c in TRACK_COLUMNS if not pd.api.types.is_numeric_dtype(df[c])], "non-numeric values in")
    check([c for c in TRACK_COLUMNS if np.isinf(df[c]).any()], "infinite values in")
    required = ["frame", "t"] + [f"{p}_vis" for p in POINTS]
    check([c for c in required if df[c].isna().any()], "empty values in")
    if len(df) < 2 or not np.array_equal(df["frame"], np.arange(len(df))):
        raise VideoError(f"Keypoints CSV {path}: frame must count 0, 1, 2, ... with at least 2 rows")
    t = df["t"].to_numpy(float)
    dt = np.diff(t)
    fps = (len(t) - 1) / (t[-1] - t[0]) if (dt > 0).all() else float("nan")
    if not (dt > 0).all() or not np.allclose(dt, 1.0 / fps, rtol=1e-6, atol=0.0):
        raise VideoError(f"Keypoints CSV {path}: t must be evenly spaced and increasing")
    # extract_track writes t = frame / fps. Recover that exact fps so window sizes match the original run.
    for candidate in _neighbours(fps, ulps=2):
        if np.array_equal(np.arange(len(t)) / candidate, t):
            return df, float(candidate)
    return df, float(fps)


def _neighbours(x: float, ulps: int) -> list[float]:
    out, lo, hi = [x], x, x
    for _ in range(ulps):
        lo, hi = np.nextafter(lo, -np.inf), np.nextafter(hi, np.inf)
        out += [lo, hi]
    return out


def write_track(raw: pd.DataFrame, cached: Path) -> None:
    """Write a raw track CSV atomically. A failed write costs only the speed-up, never the analysis."""
    if len(raw) < 2:  # load_track rejects it, so a cache entry would never be used
        return
    part = None
    try:
        cached.parent.mkdir(parents=True, exist_ok=True)
        fd, part = tempfile.mkstemp(dir=cached.parent, suffix=".part")
        with os.fdopen(fd, "w") as f:
            raw.to_csv(f, index=False)
        os.replace(part, cached)
        part = None
    except OSError as e:
        warnings.warn(f"Could not write keypoint cache {cached}: {e}")
    finally:
        if part:
            Path(part).unlink(missing_ok=True)
