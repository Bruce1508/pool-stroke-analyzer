"""Setup check: is this clip good enough to measure? (docs/RECORDING.md)"""

from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from .config import Config
from .pipeline import Analysis, analyze_track
from .pose import VideoError, VideoMeta, extract_track
from .reliability import jitter


@dataclass
class CheckResult:
    name: str
    ok: bool
    value: float | None
    detail: str
    fix: str = ""


def _stance(a: Analysis) -> np.ndarray:
    """In-stance frames. Frames where the pose was lost take the state of the nearest frame that has one."""
    state = pd.Series(a.kin.down.astype(float))
    state[a.track["shoulder_y"].isna().to_numpy()] = np.nan
    return state.ffill().bfill().to_numpy() > 0.5


def _body_span(raw: pd.DataFrame, stance: np.ndarray, height: int, min_vis: float) -> float:
    """Median nose-to-lower-of-wrist-and-hip distance as a share of frame height, on frames where all three are seen."""
    seen = (raw[["nose_vis", "wrist_vis", "hip_vis"]] >= min_vis).all(axis=1).to_numpy()
    lowest = np.fmax(raw["wrist_y"].to_numpy(), raw["hip_y"].to_numpy())
    span = ((lowest - raw["nose_y"].to_numpy()) / height)[stance & seen]
    span = span[~np.isnan(span)]
    return float(np.median(span)) if len(span) else float("nan")


def run_checks(raw: pd.DataFrame, meta: VideoMeta, cfg: Config) -> list[CheckResult]:
    """Run the checks in order and stop at the first failure."""
    if meta.height <= 0:
        raise ValueError("The setup check needs the video frame height, so it cannot run on a keypoints file")
    out: list[CheckResult] = []

    def done(r: CheckResult) -> bool:
        out.append(r)
        return not r.ok

    if done(CheckResult(
        "fps", meta.fps >= cfg.check_min_fps, meta.fps, f"{meta.fps:.2f} fps (need {cfg.check_min_fps:.0f} or more)",
        "Film in slow motion at 120 or 240 fps, and check the file still reports that fps after transfer.",
    )):
        return out
    try:
        a = analyze_track(raw, meta, cfg)
    except VideoError as e:
        out.append(CheckResult("arm_visible", False, 0.0, str(e), "Film from the side of the stroking arm and keep the arm in frame."))
        return out

    stance = _stance(a)
    span = _body_span(raw, stance, meta.height, cfg.min_visibility)
    if done(CheckResult(
        "body_span", span >= cfg.check_min_body_span, span,
        "nose, wrist and hip were never seen together in stance" if np.isnan(span)
        else f"upper body spans {span:.0%} of frame height (need {cfg.check_min_body_span:.0%} or more)",
        "Move the camera closer or zoom in so the player fills at least half the frame height, with the whole upper body in frame.",
    )):
        return out

    tilt = math.degrees(math.atan2(abs(a.kin.axis[1]), abs(a.kin.axis[0])))
    if not a.shots:
        out.append(CheckResult(
            "side_view", False, None, "no stroke found, so the stroke direction cannot be measured",
            "Record the whole shot, from the practice strokes to the finish, with the arm in frame.",
        ))
        return out
    if done(CheckResult(
        "side_view", tilt <= cfg.check_max_axis_deg, tilt,
        f"stroke axis is {tilt:.0f} deg from horizontal (need {cfg.check_max_axis_deg:.0f} or less)",
        "Put the camera square to the cue line, at the side of the stroking arm, with the phone level.",
    )):
        return out

    both = (raw[["elbow_vis", "wrist_vis"]] >= cfg.min_visibility).all(axis=1).to_numpy()
    shown = float(both[stance].mean()) if stance.any() else 0.0
    if done(CheckResult(
        "arm_visible", shown >= cfg.check_min_arm_visible, shown,
        f"elbow and wrist visible in {shown:.0%} of stance frames (need {cfg.check_min_arm_visible:.0%} or more)",
        "Keep the whole stroking arm in frame and unobstructed, with even light and a plain background.",
    )):
        return out

    j = jitter(a)
    worst = max(j["elbow_pct"], j["wrist_pct"]) if j["ok"] is not None else None
    out.append(CheckResult(
        "jitter", bool(j["ok"]), worst,
        "no still stance frames to measure jitter on" if worst is None
        else f"keypoint jitter {worst:.1f}% L (need {j['target_pct']}% or less)",
        "Use a tripod, more light and a higher frame rate. Run `jitter` on a separate still clip to see the floor.",
    ))
    return out


def distinct_frame_rate(video: Path, cfg: Config) -> float | None:
    """Frames per second that really differ, from the first `check_probe_s` seconds. None when it cannot be told.

    A file that repeats every frame k times (a 60 fps clip re-encoded to 240 fps, often by a messaging app) has a
    periodic signature: of every k consecutive frame pairs only one phase ever changes. The live phase is compared
    with the others by count, so quiet stretches in the content (a still lead, pauses) do not hide the repeats.
    Slow genuine motion changes every phase alike, and a still scene changes none, so neither is taken for repeats.
    When no repeat pattern is found the header rate is returned."""
    import cv2

    cap = cv2.VideoCapture(str(video))
    fps = cap.get(cv2.CAP_PROP_FPS)
    if not fps or fps != fps:
        cap.release()
        return None
    prev, diffs = None, []
    try:
        while len(diffs) < int(cfg.check_probe_s * fps):
            ok, frame = cap.read()
            if not ok:
                break
            small = cv2.resize(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY), (208, 116), interpolation=cv2.INTER_AREA).astype(np.float32)
            if prev is not None:
                diffs.append(float(np.abs(small - prev).mean()))
            prev = small
    finally:
        cap.release()
    d = np.array(diffs)
    if len(d) < 4 * cfg.check_max_repeat or d.max() < cfg.check_repeat_diff:
        return None
    changed = d > cfg.check_repeat_diff
    for k in range(cfg.check_max_repeat, 1, -1):  # the largest factor first: a 4x file also looks like a 2x file
        counts = sorted((int(changed[p::k].sum()) for p in range(k)), reverse=True)
        if counts[0] >= cfg.check_repeat_min_pairs and counts[1] <= cfg.check_repeat_leak * counts[0]:
            return fps / k
    return fps


def check_video(video: Path, cfg: Config, progress=None) -> list[CheckResult]:
    import cv2

    cap = cv2.VideoCapture(str(video))
    header = cap.get(cv2.CAP_PROP_FPS) or 0.0
    cap.release()
    real = distinct_frame_rate(video, cfg)
    frame_rate = None
    if real is not None and header >= cfg.check_min_fps:
        frame_rate = CheckResult(
            "frame_rate", real >= cfg.check_min_fps, real,
            (
                f"no repeated frames found in the first {cfg.check_probe_s:g} s (file says {header:.0f} fps)"
                if real >= header * 0.99
                else f"about {real:.0f} different frames per second in a file that says {header:.0f} fps (need {cfg.check_min_fps:.0f} or more)"
            ),
            "The file repeats frames, usually because an app re-encoded it. Film in Slo-mo and send the original file by AirDrop or cable.",
        )
        if not frame_rate.ok:
            return [CheckResult("fps", True, header, f"{header:.2f} fps in the file header"), frame_rate]
    raw, meta = extract_track(video, cfg, progress)
    results = run_checks(raw, meta, cfg)
    if frame_rate is not None and results[0].ok:
        results.insert(1, frame_rate)
    return results
