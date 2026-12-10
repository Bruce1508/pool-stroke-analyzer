"""Synthetic side-view strokes with known ground truth.

Used by the tests, and to check the pipeline end to end without real footage.
The geometry is a simple stick figure: fixed shoulder, upper arm going back,
forearm swinging as a pendulum from the elbow.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
import pandas as pd

from .pose import POINTS, VideoMeta

SHOULDER = np.array([600.0, 500.0])
ELBOW_OFFSET = np.array([-140.0, -40.0])
UPPER_ARM = float(np.hypot(*ELBOW_OFFSET))
FOREARM = 170.0
STAND_UP_PX = 250.0


@dataclass
class ShotSpec:
    practice_strokes: int = 2
    practice_amp_deg: float = 12.0
    practice_period_s: float = 0.9
    backswing_deg: float = 25.0
    backswing_s: float = 0.6
    pause_s: float = 0.3
    follow_deg: float = 35.0
    forward_s: float = 0.3
    hold_s: float = 0.6
    elbow_drop_pre_px: float = 0.0  # elbow drop from forward start to contact
    elbow_drop_post_px: float = 10.0  # extra drop after contact (normal)
    head_lift_px: float = 0.0


def _ease(x: float) -> float:
    x = min(max(x, 0.0), 1.0)
    return (1 - math.cos(math.pi * x)) / 2


def make_session(
    shots: list[ShotSpec],
    fps: float = 240.0,
    noise_px: float = 1.0,
    mirror: bool = False,
    seed: int = 0,
) -> tuple[pd.DataFrame, VideoMeta, list[dict]]:
    """Return (raw track, meta, truth per shot). Contact is the forward midpoint."""
    rng = np.random.default_rng(seed)
    dt = 1.0 / fps
    rows: list[dict] = []
    truth: list[dict] = []
    t_total = 0.0

    def emit(duration: float, fn):
        nonlocal t_total
        steps = max(1, int(round(duration * fps)))
        for k in range(steps):
            theta, drop, lift, up = fn(k / steps)
            row = _frame(len(rows), t_total, theta, drop, lift, up)
            row["_theta"], row["_drop"] = theta, drop
            rows.append(row)
            t_total += dt

    for spec in shots:
        b, c = math.radians(spec.backswing_deg), math.radians(spec.follow_deg)
        emit(0.8, lambda x: (0.0, 0.0, 0.0, 1 - _ease(x)))  # get down
        emit(0.6, lambda x: (0.0, 0.0, 0.0, 0.0))  # address
        amp = math.radians(spec.practice_amp_deg)
        if spec.practice_strokes:
            emit(
                spec.practice_strokes * spec.practice_period_s,
                lambda x: (-amp * math.sin(2 * math.pi * x * spec.practice_strokes), 0.0, 0.0, 0.0),
            )
        emit(0.5, lambda x: (0.0, 0.0, 0.0, 0.0))
        emit(spec.backswing_s, lambda x: (-b * _ease(x), 0.0, 0.0, 0.0))
        emit(spec.pause_s, lambda x: (-b, 0.0, 0.0, 0.0))
        forward_first = len(rows)
        pre, post, lift = spec.elbow_drop_pre_px, spec.elbow_drop_post_px, spec.head_lift_px
        lift_frames = 0.2 * fps

        def forward(x):
            theta = -b + (b + c) * _ease(x)
            drop = pre * min(x / 0.5, 1.0) + post * max((x - 0.5) / 0.5, 0.0)
            since = (x - 0.5) * spec.forward_s * fps
            head = lift * min(max(since / lift_frames, 0.0), 1.0)
            return theta, drop, head, 0.0

        emit(spec.forward_s, forward)
        start_hold = len(rows)
        # Ground-truth contact: peak forward speed of the noise-free wrist.
        fx = np.array([r["wrist_x"] - r["shoulder_x"] for r in rows[forward_first:start_hold]])
        contact_frame = forward_first + int(np.argmax(np.gradient(fx)))
        theta_c = rows[contact_frame]["_theta"]
        drop_c = rows[contact_frame]["_drop"] - rows[forward_first]["_drop"]

        def hold(x):
            since = (spec.forward_s * fps / 2) + x * spec.hold_s * fps
            return c, pre + post, lift * min(since / lift_frames, 1.0), 0.0

        emit(spec.hold_s, hold)
        emit(0.8, lambda x: (c * (1 - _ease(x)), (pre + post) * (1 - x), lift, _ease(x)))
        truth.append(
            {
                "contact_frame": contact_frame,
                "practice_strokes": spec.practice_strokes,
                "elbow_drop_pre_contact_pct": drop_c / UPPER_ARM * 100,
                "forearm_angle_contact_deg": math.degrees(theta_c),
                "pause_ms": spec.pause_s * 1000,
                "head_lift_pct": lift / UPPER_ARM * 100,
                "finish_hold_ms": spec.hold_s * 1000,
                "hold_start_frame": start_hold,
            }
        )

    df = pd.DataFrame(rows).drop(columns=["_theta", "_drop"])
    for p in POINTS:
        for axis in ("x", "y"):
            df[f"{p}_{axis}"] += rng.normal(0, noise_px, len(df))
    width, height = 1280, 720
    if mirror:
        for p in POINTS:
            df[f"{p}_x"] = width - df[f"{p}_x"]
    meta = VideoMeta("synthetic", fps, width, height, len(df))
    return df, meta, truth


def _frame(i: int, t: float, theta: float, drop: float, lift: float, up: float) -> dict:
    shoulder = SHOULDER + np.array([0.0, -STAND_UP_PX * up])
    elbow = shoulder + ELBOW_OFFSET + np.array([0.0, drop])
    wrist = elbow + FOREARM * np.array([math.sin(theta), math.cos(theta)])
    pts = {
        "shoulder": shoulder,
        "elbow": elbow,
        "wrist": wrist,
        "bridge_wrist": shoulder + np.array([320.0, 120.0]),
        "nose": shoulder + np.array([70.0, -45.0 - lift]),
        "ear": shoulder + np.array([35.0, -60.0 - lift]),
        "hip": shoulder + np.array([-260.0, 40.0 + STAND_UP_PX * up * 0.2]),
    }
    row = {"frame": i, "t": t}
    for name, (x, y) in pts.items():
        row[f"{name}_x"] = x
        row[f"{name}_y"] = y
        row[f"{name}_vis"] = 0.95
    return row


def render_video(df: pd.DataFrame, meta: VideoMeta, path: str) -> None:
    """Draw the stick figure to a video file, for testing the overlay path."""
    import cv2

    writer = cv2.VideoWriter(path, cv2.VideoWriter_fourcc(*"mp4v"), meta.fps, (meta.width, meta.height))
    for _, r in df.iterrows():
        img = np.full((meta.height, meta.width, 3), 40, np.uint8)
        cv2.rectangle(img, (0, 640), (meta.width, meta.height), (40, 110, 40), -1)
        chain = ["hip", "shoulder", "elbow", "wrist"]
        for a, b in zip(chain, chain[1:]):
            cv2.line(img, (int(r[f"{a}_x"]), int(r[f"{a}_y"])), (int(r[f"{b}_x"]), int(r[f"{b}_y"])), (220, 220, 220), 6)
        cv2.circle(img, (int(r["nose_x"]), int(r["nose_y"])), 30, (220, 220, 220), -1)
        writer.write(img)
    writer.release()
