"""Find individual strokes and group them into shots.

A shot is one visit to the table: some practice strokes, then the final stroke.
The final stroke is the fastest stroke in the shot. Movement after it (getting up,
adjusting) is ignored. This can pick the wrong stroke on very soft shots where a
practice stroke is as fast as the real one.

Contact with the cue ball is estimated as the frame of peak forward wrist speed.
That is a proxy, not a measurement: pose alone cannot see the ball.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from scipy.signal import find_peaks

from .config import Config
from .signals import Kinematics


@dataclass
class Stroke:
    backswing_start: int  # backward motion begins
    pause_start: int  # arm becomes still at the back
    pause_end: int  # first frame after the pause
    start: int  # forward motion begins
    contact: int  # peak forward speed, proxy for contact
    end: int  # forward motion stops
    hold_end: int  # arm starts moving again after the finish
    peak_speed: float  # L/s
    amplitude: float  # forward travel in L


@dataclass
class Shot:
    index: int
    strokes: list[Stroke] = field(default_factory=list)
    ignored_after: int = 0  # strokes detected after the final one, not analyzed
    proxy_contact: int | None = None  # peak-speed contact of the final stroke, kept when the ball replaces it
    ball_contact: int | None = None  # contact from the cue ball leaving its spot, when it could be found

    @property
    def final(self) -> Stroke:
        return self.strokes[-1]

    @property
    def practice_count(self) -> int:
        return len(self.strokes) - 1


def find_strokes(kin: Kinematics, cfg: Config) -> list[Stroke]:
    fps, u, down = kin.fps, kin.u, kin.down
    v = np.nan_to_num(kin.v, nan=0.0)
    n = len(v)
    still = cfg.still_speed

    peaks, _ = find_peaks(
        v,
        height=cfg.min_peak_speed,
        distance=max(1, int(cfg.min_peak_distance_s * fps)),
        prominence=cfg.min_peak_speed * 0.5,
    )

    vs = np.nan_to_num(kin.v_still, nan=np.inf)
    max_hold = int(cfg.max_finish_hold_s * fps)
    look_back = int(2.0 * fps)

    strokes: list[Stroke] = []
    for p in peaks:
        if not down[p]:
            continue
        # Forward motion: from where speed rises above a small floor to where it falls to still.
        s = p
        while s > 0 and v[s - 1] > 0.5 * still:
            s -= 1
        e = p
        while e < n - 1 and v[e] > still:
            e += 1

        # Pause: still frames around the most backward point before the forward motion.
        lo = max(0, s - look_back)
        back = u[lo : s + 1]
        if np.all(np.isnan(back)):
            continue
        k0 = lo + int(np.nanargmin(back))
        ps = pe = k0
        if abs(vs[k0]) < still:
            while ps > 0 and abs(vs[ps - 1]) < still:
                ps -= 1
            while pe < s and abs(vs[pe + 1]) < still:
                pe += 1
        else:
            pe = k0 - 1  # no still frame at the turnaround: zero pause
            ps = k0
        # The pause ends before forward motion starts, even when the turnaround is at s.
        pe = min(pe, s - 1)
        # Backswing start: walk back from the turnaround. The smoothed speed lags, so first
        # skip a few frames where it has not yet turned negative.
        bs = ps
        lag = int(0.15 * fps)
        while bs > 0 and ps - bs < lag and vs[bs] > -still:
            bs -= 1
        while bs > 0 and vs[bs - 1] < -still:
            bs -= 1

        # Finish hold: still frames after the forward motion ends, while still in stance.
        h0 = e
        while h0 < min(n - 1, e + int(0.2 * fps)) and abs(vs[h0]) >= still:
            h0 += 1
        h = h0
        if abs(vs[h0]) < still:
            while h < n - 1 and abs(vs[h + 1]) < still and down[h + 1] and h - h0 < max_hold:
                h += 1
        else:
            h = e

        seg = u[s : e + 1]
        if np.isnan(seg).any() or not down[s : e + 1].all():
            continue
        amplitude = float(u[e] - u[s])
        if amplitude < cfg.min_stroke_amplitude:
            continue

        # Contact proxy: centre of the near-peak plateau. More stable under jitter than argmax.
        near = np.flatnonzero(v[s : e + 1] >= 0.9 * v[p]) + s
        contact = int(round(np.average(near, weights=v[near])))
        stroke = Stroke(bs, ps, pe + 1, s, contact, e, h, float(v[p]), amplitude)
        if strokes and s <= strokes[-1].end:
            # Two speed peaks inside one forward motion: keep one stroke.
            prev = strokes[-1]
            best = stroke if stroke.peak_speed > prev.peak_speed else prev
            strokes[-1] = Stroke(
                prev.backswing_start,
                prev.pause_start,
                prev.pause_end,
                prev.start,
                best.contact,
                max(prev.end, stroke.end),
                max(prev.hold_end, stroke.hold_end),
                best.peak_speed,
                float(u[max(prev.end, stroke.end)] - u[prev.start]),
            )
        else:
            strokes.append(stroke)
    return strokes


def group_shots(strokes: list[Stroke], kin: Kinematics, cfg: Config) -> list[Shot]:
    """Strokes inside one continuous stretch of stance belong to the same shot."""
    run_id = np.cumsum(np.concatenate(([0], np.diff(kin.down.astype(int)) != 0)))
    max_gap = cfg.max_gap_in_shot_s * kin.fps
    shots: list[Shot] = []
    prev: Stroke | None = None
    for st in strokes:
        new_shot = (
            prev is None
            or run_id[st.contact] != run_id[prev.contact]
            or st.start - prev.end > max_gap
        )
        if new_shot:
            shots.append(Shot(index=len(shots) + 1))
        shots[-1].strokes.append(st)
        prev = st
    for shot in shots:
        fastest = int(np.argmax([x.peak_speed for x in shot.strokes]))
        shot.ignored_after = len(shot.strokes) - fastest - 1
        shot.strokes = shot.strokes[: fastest + 1]
    return shots
