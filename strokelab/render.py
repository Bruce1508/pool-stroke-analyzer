"""Annotated video and per-shot charts."""

from __future__ import annotations

import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Callable

import numpy as np

from .metrics import FLAG_TEXT, NOT_MEASURED, fmt
from .pipeline import Analysis
from .pose import VideoError

PHASE_COLORS = {  # BGR
    "practice": (160, 160, 160),
    "backswing": (255, 170, 60),
    "pause": (60, 200, 255),
    "forward": (80, 220, 80),
    "contact": (60, 60, 255),
    "follow": (80, 220, 80),
    "finish": (200, 120, 255),
}


def phase_labels(a: Analysis) -> list[str]:
    labels = [""] * a.meta.n_frames
    for shot in a.shots:
        for st in shot.strokes[:-1]:
            for k in range(st.backswing_start, st.end + 1):
                labels[k] = "practice"
        st = shot.final
        spans = [
            ("backswing", st.backswing_start, st.pause_start),
            ("pause", st.pause_start, st.pause_end),
            ("forward", st.pause_end, st.contact),
            ("follow", st.contact, st.end + 1),
            ("finish", st.end + 1, st.hold_end + 1),
        ]
        for name, lo, hi in spans:
            for k in range(lo, min(hi, a.meta.n_frames)):
                labels[k] = name
        w = max(1, int(0.015 * a.meta.fps))
        for k in range(max(0, st.contact - w), min(a.meta.n_frames, st.contact + w + 1)):
            labels[k] = "contact"
    return labels


def _ffmpeg() -> str | None:
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    try:
        import imageio_ffmpeg

        return imageio_ffmpeg.get_ffmpeg_exe()
    except (ImportError, RuntimeError):  # not installed, or no binary for this platform
        return None


def shot_lines(shot, m) -> list[str]:
    """Overlay text for one shot. A metric that was not measured says so."""
    lines = [
        f"Shot {shot.index}  practice strokes: {shot.practice_count}",
        f"Elbow drop before contact: {fmt(m['elbow_drop_pre_contact_pct'], '.1f', '% L')}",
        f"Forearm at contact: {fmt(m['forearm_angle_contact_deg'], '.1f', ' deg')}",
        f"Head lift: {fmt(m['head_lift_pct'], '.1f', '% L')}",
        f"Pause: {fmt(m['pause_ms'], '.0f', ' ms')}  Hold: {fmt(m['finish_hold_ms'], '.0f', ' ms')}",
    ]
    return lines + ([FLAG_TEXT[f] for f in m["flags"]] or ["No flags"])


def render_overlay(
    a: Analysis,
    video_path: str | Path,
    out_path: str | Path,
    playback_fps: float | None = 30.0,
    max_width: int = 960,
    progress: Callable[[int, int], None] | None = None,
) -> Path:
    """Draw the arm, head and stroke phase on each frame.

    playback_fps=30 on a 240 fps clip gives 8x slow motion, which is what you want
    for reviewing a stroke. Pass None to keep the original speed.
    """
    import cv2

    out_path = Path(out_path)
    cap = cv2.VideoCapture(str(video_path))
    labels = phase_labels(a)
    df = a.track
    fps_out = playback_fps or a.meta.fps
    scale = min(1.0, max_width / a.meta.width)
    size = (int(a.meta.width * scale) // 2 * 2, int(a.meta.height * scale) // 2 * 2)

    summary = {shot.final.hold_end: shot_lines(shot, m) for shot, (_, m) in zip(a.shots, a.metrics.iterrows())}

    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp = Path(tmp_dir) / "raw.mp4"
        writer = cv2.VideoWriter(str(tmp), cv2.VideoWriter_fourcc(*"mp4v"), fps_out, size)
        if not writer.isOpened():
            cap.release()
            raise RuntimeError(f"Cannot open a video writer at {tmp}")
        current: list[str] = []
        elbow_trail: list[tuple[int, int]] = []
        i = 0
        while True:
            ok, frame = cap.read()
            if not ok or i >= len(df):
                break
            img = cv2.resize(frame, size)
            r = df.iloc[i]
            phase = labels[i]

            def pt(name: str):
                x, y = r[f"{name}_x"], r[f"{name}_y"]
                return None if np.isnan(x) or np.isnan(y) else (int(x * scale), int(y * scale))

            sh, el, wr, hd = pt("shoulder"), pt("elbow"), pt("wrist"), pt("nose")
            color = PHASE_COLORS.get(phase, (220, 220, 220))
            if sh and el:
                cv2.line(img, sh, el, color, 3)
            if el and wr:
                cv2.line(img, el, wr, color, 3)
            for p in (sh, el, wr):
                if p:
                    cv2.circle(img, p, 5, (255, 255, 255), -1)
            if hd:
                cv2.circle(img, hd, 6, (0, 255, 255), 2)
            if phase and el:
                elbow_trail.append(el)
                for a_, b_ in zip(elbow_trail[-120:], elbow_trail[-119:]):
                    cv2.line(img, a_, b_, (0, 200, 255), 1)
            elif not phase:
                elbow_trail.clear()
            if phase == "contact" and el:
                cv2.line(img, (el[0], el[1]), (el[0], el[1] + int(200 * scale)), (60, 60, 255), 1)

            if phase:
                cv2.putText(img, phase.upper(), (16, 36), cv2.FONT_HERSHEY_SIMPLEX, 1.0, color, 2)
            if i in summary:
                current = summary[i]
            if phase == "practice" or (phase == "backswing" and current):
                current = []
            for k, line in enumerate(current):
                y = 70 + 24 * k
                cv2.putText(img, line, (16, y), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 4)
                cv2.putText(img, line, (16, y), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1)
            writer.write(img)
            i += 1
            if progress and i % 20 == 0:
                progress(i, a.meta.n_frames)
        writer.release()
        cap.release()
        if i < len(df):
            raise VideoError(f"Could read only {i} of {len(df)} frames of the video for the overlay")

        exe = _ffmpeg()
        if exe:
            # Browsers only play H.264 MP4, not OpenCV's default codec.
            subprocess.run(
                [exe, "-y", "-loglevel", "error", "-i", str(tmp), "-c:v", "libx264",
                 "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(out_path)],
                check=True,
            )
        else:
            shutil.move(str(tmp), out_path)
    return out_path


def plot_shot(a: Analysis, shot_index: int):
    """Forward position, speed, elbow and head height around one shot."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    shot = a.shots[shot_index - 1]
    fps, L = a.meta.fps, a.kin.L
    lo = max(0, shot.strokes[0].backswing_start - int(0.5 * fps))
    hi = min(a.meta.n_frames, shot.final.hold_end + int(0.15 * fps))
    t = np.arange(lo, hi) / fps
    st = shot.final
    stance = a.kin.down[lo:hi]  # hide the part where the player stands up
    ey = np.where(stance, a.track["elbow_y"].to_numpy()[lo:hi], np.nan)
    base = np.nanmedian(ey)

    fig, axes = plt.subplots(3, 1, figsize=(9, 7), sharex=True)
    axes[0].plot(t, a.kin.u[lo:hi] * 100)
    axes[0].set_ylabel("Wrist forward (% L)")
    axes[1].plot(t, a.kin.v[lo:hi])
    axes[1].axhline(0, color="0.7", lw=0.8)
    axes[1].set_ylabel("Wrist speed (L/s)")
    m = a.metrics.iloc[shot_index - 1]
    elbow_hidden, head_hidden = np.isnan(m["elbow_drop_pre_contact_pct"]), np.isnan(m["head_lift_pct"])
    axes[2].plot(t, (ey - base) / L * 100, label=f"Elbow drop ({NOT_MEASURED})" if elbow_hidden else "Elbow drop",
                 alpha=0.35 if elbow_hidden else 1.0, ls="--" if elbow_hidden else "-")
    hy = np.where(stance, a.kin.head_y[lo:hi], np.nan)
    axes[2].plot(t, (np.nanmedian(hy) - hy) / L * 100, label=f"Head rise ({NOT_MEASURED})" if head_hidden else "Head rise",
                 alpha=0.35 if head_hidden else 1.0, ls="--" if head_hidden else "-")
    axes[2].set_ylabel("% L")
    axes[2].set_xlabel("Time (s)")
    axes[2].legend(loc="upper left", frameon=False)
    for ax in axes:
        ax.axvspan(st.pause_start / fps, st.pause_end / fps, color="#f6c85f", alpha=0.3)
        ax.axvline(st.contact / fps, color="#d62728", lw=1)
        ax.spines[["top", "right"]].set_visible(False)
    axes[0].set_title(f"Shot {shot.index}: pause shaded, contact estimate in red")
    fig.tight_layout()
    return fig
