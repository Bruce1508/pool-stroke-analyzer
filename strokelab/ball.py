"""Cue-ball contact from the video: the first frame the ball has left its spot (B1-9, D25)."""

from __future__ import annotations

from typing import Callable

import cv2
import numpy as np
import pandas as pd

from .config import Config
from .segment import Stroke
from .signals import Kinematics

ReadGray = Callable[[int], "np.ndarray | None"]


def find_ball(
    gray: np.ndarray, bridge_x: float, bridge_y: float, L: float, sign: int, cfg: Config
) -> tuple[float, float, float] | None:
    """The nearest near-white circle ahead of the bridge hand, as (x, y, radius) in frame pixels."""
    h, w = gray.shape
    xs = sorted((bridge_x + sign * cfg.ball_search_near_L * L, bridge_x + sign * cfg.ball_search_far_L * L))
    x0, x1 = max(0, int(xs[0])), min(w, int(xs[1]))
    y0, y1 = max(0, int(bridge_y - cfg.ball_search_half_height_L * L)), min(h, int(bridge_y + cfg.ball_search_half_height_L * L))
    if x1 - x0 < 8 or y1 - y0 < 8:
        return None
    r_min, r_max = max(2, int(cfg.ball_min_radius_L * L)), max(3, int(cfg.ball_max_radius_L * L))
    crop = cv2.GaussianBlur(gray[y0:y1, x0:x1], (5, 5), 1.5)
    circles = cv2.HoughCircles(
        crop, cv2.HOUGH_GRADIENT, dp=1, minDist=2 * r_min, param1=100, param2=cfg.ball_hough_votes,
        minRadius=r_min, maxRadius=r_max,
    )
    best = None
    for cx, cy, r in ([] if circles is None else circles[0]):
        ylo, xlo = max(0, int(cy - r)), max(0, int(cx - r))
        box = crop[ylo : int(cy + r) + 1, xlo : int(cx + r) + 1]
        yy, xx = np.ogrid[ylo : ylo + box.shape[0], xlo : xlo + box.shape[1]]
        if box[(xx - cx) ** 2 + (yy - cy) ** 2 <= r * r].mean() < cfg.ball_min_brightness:
            continue
        ahead = sign * (x0 + cx - bridge_x)
        if best is None or ahead < best[0]:
            best = (ahead, x0 + float(cx), y0 + float(cy), float(r))
    return None if best is None else best[1:]


def ball_contact(read_gray: ReadGray, stroke: Stroke, track: pd.DataFrame, kin: Kinematics, cfg: Config) -> int | None:
    """First frame the ball has moved more than a quarter of its diameter, or None when it cannot be told.

    The ball counts as resting when the patch cut from the pre-stroke frame still matches at its spot.
    Contact is one frame after the last resting frame, so a cue passing in front of the ball for a frame
    before contact does not end the rest early."""
    rest = stroke.pause_end - 1
    if rest < 0:
        return None
    gray = read_gray(rest)
    bridge = track[["bridge_wrist_x", "bridge_wrist_y"]].iloc[rest].to_numpy(float)
    if gray is None or np.isnan(bridge).any():
        return None
    ball = find_ball(gray, bridge[0], bridge[1], kin.L, kin.sign, cfg)
    if ball is None:
        return None
    cx, cy, r = (int(round(v)) for v in ball)
    pad, margin = int(round(1.4 * r)), int(round(3 * r))
    h, w = gray.shape
    if min(cx, cy) < pad + margin or cx + pad + margin >= w or cy + pad + margin >= h:
        return None
    template = gray[cy - pad : cy + pad + 1, cx - pad : cx + pad + 1]
    last = min(len(track) - 1, stroke.end + int(0.3 * kin.fps))
    resting = []
    for i in range(rest, last + 1):
        frame = read_gray(i)
        if frame is None:
            return None
        window = frame[cy - pad - margin : cy + pad + margin + 1, cx - pad - margin : cx + pad + margin + 1]
        _, score, _, (lx, ly) = cv2.minMaxLoc(cv2.matchTemplate(window, template, cv2.TM_CCOEFF_NORMED))
        moved = np.hypot(lx - margin, ly - margin)
        resting.append(score >= cfg.ball_match_min_score and moved <= cfg.ball_move_fraction * 2 * r)
    if not any(resting) or resting[-1]:
        return None
    contact = rest + max(i for i, ok in enumerate(resting) if ok) + 1
    return contact if stroke.start <= contact <= stroke.end else None
