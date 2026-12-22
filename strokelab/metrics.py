"""Per-shot metrics for the final stroke, plus rule-based flags."""

from __future__ import annotations

import math

import numpy as np
import pandas as pd

from .config import Config
from .segment import Shot
from .signals import Kinematics

NOT_MEASURED = "Not measured"

# Metrics whose value needs each point's position to be steady (D21). Timing metrics are not listed.
POINT_METRICS = {
    "elbow": ("elbow_drop_pre_contact_pct", "elbow_drop_post_contact_pct", "forearm_angle_contact_deg"),
    "wrist": ("forearm_angle_contact_deg", "follow_through_pct"),
    "head": ("head_lift_pct",),
}


def fmt(value: float, spec: str, unit: str = "") -> str:
    """Format a metric for people. A metric that was not measured is NaN."""
    return NOT_MEASURED if pd.isna(value) else f"{value:{spec}}{unit}"


# Metrics that describe technique. Used by the app and by insights.
METRIC_COLUMNS = [
    "elbow_drop_pre_contact_pct",
    "elbow_drop_post_contact_pct",
    "forearm_angle_contact_deg",
    "head_lift_pct",
    "pause_ms",
    "backswing_ms",
    "forward_ms",
    "tempo_ratio",
    "follow_through_pct",
    "finish_hold_ms",
    "peak_speed_Lps",
]

FLAG_TEXT = {
    "elbow_drop_early": "Elbow drops before contact",
    "forearm_not_vertical": "Forearm not vertical at contact",
    "head_lift": "Head moves up during the stroke",
    "no_pause": "No pause at the back",
    "no_finish_hold": "Finish not held",
    "low_confidence": "Arm keypoints unreliable, ignore this shot",
}


def notes(m) -> list[str]:
    """What a person must know before reading one shot's values: why a value is missing, and whether the arm was visible enough.

    Rule flags are left out: their thresholds are placeholders and are not shown to users (METRICS.md, Flags).
    """
    out = list(m["not_measured"])
    gated = {name for p, names in POINT_METRICS.items() if any(r.startswith(f"{p} position") for r in out) for name in names}
    if any(pd.isna(m[c]) for c in METRIC_COLUMNS if c not in gated):
        out.append("some values could not be computed from the tracked points")
    if "low_confidence" in m["flags"]:
        out.append(FLAG_TEXT["low_confidence"])
    return out


def _median(a: np.ndarray, lo: int, hi: int) -> float:
    seg = a[max(0, lo) : max(lo + 1, hi)]
    return float(np.nanmedian(seg)) if not np.all(np.isnan(seg)) else np.nan


def shot_metrics(df: pd.DataFrame, kin: Kinematics, shot: Shot, cfg: Config, raw: pd.DataFrame) -> dict:
    st = shot.final
    fps, L, sign = kin.fps, kin.L, kin.sign
    ms = 1000.0 / fps
    ex, ey = df["elbow_x"].to_numpy(), df["elbow_y"].to_numpy()
    wx, wy = df["wrist_x"].to_numpy(), df["wrist_y"].to_numpy()
    s, c, e = st.start, st.contact, st.end

    # Baselines are medians over short windows so single-frame jitter does not dominate.
    pre = max(1, int(0.05 * fps))
    near_c = max(1, int(0.01 * fps))
    elbow_start = _median(ey, s - pre, s + 1)
    elbow_contact = _median(ey, c - near_c, c + near_c + 1)
    elbow_end = _median(ey, e - near_c, e + near_c + 1)

    dx = sign * (wx[c] - ex[c])
    dy = wy[c] - ey[c]
    forearm = math.degrees(math.atan2(dx, dy)) if not (np.isnan(dx) or np.isnan(dy)) else np.nan

    w = int(cfg.head_window_after_contact_s * fps)
    head_base = _median(kin.head_y, s - 2 * pre, s + 1)
    head_seg = kin.head_y[s : min(len(kin.head_y), c + w + 1)]
    if np.isnan(head_base) or np.all(np.isnan(head_seg)):
        head_lift = np.nan
    else:
        head_lift = (head_base - np.nanmin(head_seg)) / L * 100

    vis_cols = ["shoulder_vis", "elbow_vis", "wrist_vis"]
    arm_vis = float(df[vis_cols].iloc[st.backswing_start : st.hold_end + 1].to_numpy().mean())

    backswing_ms = (st.pause_start - st.backswing_start) * ms
    forward_ms = (c - s) * ms
    m = {
        "shot": shot.index,
        "time_s": c / fps,
        "contact_frame": c,
        "contact_proxy_frame": shot.proxy_contact if shot.proxy_contact is not None else c,
        "contact_ball_frame": float("nan") if shot.ball_contact is None else shot.ball_contact,
        "proxy_minus_ball_ms": float("nan") if shot.ball_contact is None else ((shot.proxy_contact if shot.proxy_contact is not None else c) - shot.ball_contact) * ms,
        "practice_strokes": shot.practice_count,
        "elbow_drop_pre_contact_pct": (elbow_contact - elbow_start) / L * 100,
        "elbow_drop_post_contact_pct": (elbow_end - elbow_contact) / L * 100,
        "forearm_angle_contact_deg": forearm,
        "head_lift_pct": head_lift,
        "pause_ms": (st.pause_end - st.pause_start) * ms,
        "backswing_ms": backswing_ms,
        "forward_ms": forward_ms,
        "tempo_ratio": backswing_ms / forward_ms if forward_ms > 0 else np.nan,
        "follow_through_pct": (kin.u[e] - kin.u[c]) * 100,
        "finish_hold_ms": (st.hold_end - st.end) * ms,
        "peak_speed_Lps": st.peak_speed,
        "arm_visibility": arm_vis,
    }
    if cfg.upper_arm_cm:
        m["peak_speed_mps"] = st.peak_speed * cfg.upper_arm_cm / 100
    m.update(_gate_unsteady_points(local_jitter_pct(raw, df, kin, c, cfg), cfg))
    m["flags"] = evaluate(m, cfg)
    return m


def local_jitter_pct(raw: pd.DataFrame, df: pd.DataFrame, kin: Kinematics, contact: int, cfg: Config) -> dict[str, float]:
    """Median gap between a point's raw and smoothed position on in-stance frames within 1 s of contact, in % L.

    The head is the mean of nose and ear."""
    lo, hi = max(0, contact - int(kin.fps)), min(len(df), contact + int(kin.fps) + 1)
    window = np.zeros(len(df), bool)
    window[lo:hi] = kin.down[lo:hi]
    out = {}
    for point in ("elbow", "wrist"):
        gap = np.hypot(raw[f"{point}_x"] - df[f"{point}_x"], raw[f"{point}_y"] - df[f"{point}_y"]).to_numpy()
        seen = (raw[f"{point}_vis"] >= cfg.min_visibility).to_numpy() & window
        out[point] = _median_pct(gap[seen], kin.L)
    seen_head = raw[["nose_vis", "ear_vis"]].ge(cfg.min_visibility).to_numpy()
    raw_head = {a: raw[[f"nose_{a}", f"ear_{a}"]].where(seen_head).mean(axis=1) for a in ("x", "y")}
    smooth_head = {a: df[[f"nose_{a}", f"ear_{a}"]].where(seen_head).mean(axis=1) for a in ("x", "y")}
    gap = np.hypot(raw_head["x"] - smooth_head["x"], raw_head["y"] - smooth_head["y"]).to_numpy()
    out["head"] = _median_pct(gap[window], kin.L)
    return out


def _median_pct(gap: np.ndarray, L: float) -> float:
    gap = gap[~np.isnan(gap)]
    return float(np.median(gap) / L * 100) if len(gap) else float("nan")


def _gate_unsteady_points(jitter: dict[str, float], cfg: Config) -> dict:
    """Hide the metrics that depend on a point whose keypoints are too jittery in this shot, and say why."""
    out: dict = {f"local_jitter_{p}_pct": j for p, j in jitter.items()}
    reasons = []
    for point, names in POINT_METRICS.items():
        j = jitter[point]
        if math.isnan(j):
            reasons.append(f"{point} position: no visible frames near contact to judge jitter")
        elif j > cfg.max_local_jitter_pct:
            reasons.append(f"{point} position: local jitter {j:.1f}% L is above {cfg.max_local_jitter_pct:g}% L")
        else:
            continue
        for name in names:
            out[name] = float("nan")
    out["not_measured"] = reasons
    return out


def evaluate(m: dict, cfg: Config) -> list[str]:
    if m["arm_visibility"] < cfg.min_arm_visibility:
        return ["low_confidence"]
    flags = []
    if m["elbow_drop_pre_contact_pct"] > cfg.max_elbow_drop_pre_contact_pct:
        flags.append("elbow_drop_early")
    if abs(m["forearm_angle_contact_deg"]) > cfg.max_forearm_angle_deg:
        flags.append("forearm_not_vertical")
    if m["head_lift_pct"] > cfg.max_head_lift_pct:
        flags.append("head_lift")
    if m["pause_ms"] < cfg.min_pause_ms:
        flags.append("no_pause")
    if m["finish_hold_ms"] < cfg.min_finish_hold_ms:
        flags.append("no_finish_hold")
    return flags
