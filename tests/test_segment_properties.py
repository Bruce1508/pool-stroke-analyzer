"""Generated-input checks for stroke segmentation. See .claude/skills/verify-segmentation/SKILL.md."""
import numpy as np
import pytest
from hypothesis import HealthCheck, event, example, given, settings
from hypothesis import strategies as st

from strokelab.config import Config
from strokelab.pipeline import analyze_track
from strokelab.pose import VideoError
from strokelab.segment import find_strokes
from strokelab.synthetic import ShotSpec, make_session

ARM = ["shoulder_vis", "elbow_vis", "wrist_vis"]
PHASE_NAMES = ["backswing_start", "pause_start", "pause_end", "start", "contact", "end", "hold_end"]

specs = st.builds(
    ShotSpec,
    practice_strokes=st.integers(0, 4),
    practice_amp_deg=st.floats(2, 30),
    practice_period_s=st.floats(0.3, 1.5),
    backswing_deg=st.floats(5, 45),
    backswing_s=st.floats(0.1, 1.2),
    pause_s=st.floats(0, 0.8),
    follow_deg=st.floats(5, 60),
    forward_s=st.floats(0.08, 0.6),
    hold_s=st.floats(0, 1.5),
    elbow_drop_pre_px=st.floats(0, 20),
    elbow_drop_post_px=st.floats(0, 20),
    head_lift_px=st.floats(0, 15),
)
dropouts = st.lists(st.tuples(st.floats(0, 1), st.floats(0, 0.2)), max_size=3)


def analyses(shots, fps, noise, mirror, seed, gaps):
    raw, meta, _ = make_session(shots, fps=fps, noise_px=noise, mirror=mirror, seed=seed)
    n = len(raw)
    for start, length in gaps:
        lo = int(start * n)
        raw.loc[lo : lo + int(length * n), ARM] = 0.0
    try:
        return analyze_track(raw, meta, Config()), n
    except VideoError:
        return None, n


sessions = st.tuples(st.lists(specs, min_size=1, max_size=3), st.sampled_from([30, 60, 120, 240]),
                     st.floats(0, 6), st.booleans(), st.integers(0, 2**16), dropouts)
check = settings(max_examples=100, deadline=None, suppress_health_check=[HealthCheck.too_slow])


@check
@given(sessions)
def test_stroke_phases_are_ordered_and_shots_do_not_overlap(session):
    a, n = analyses(*session)
    if a is None:
        event("arm never detected")
        return
    found = find_strokes(a.kin, a.cfg)
    event(f"strokes found: {min(len(found), 5)}")
    event(f"shots: {min(len(a.shots), 3)}")
    i = 0
    for shot in a.shots:
        taken = found[i : i + len(shot.strokes) + shot.ignored_after]
        i += len(taken)
        assert shot.strokes == taken[: len(shot.strokes)], "group_shots reordered or dropped strokes"
        assert shot.final.peak_speed == max(s.peak_speed for s in taken), "final stroke is not the fastest in its shot"
    assert i == len(found), "group_shots lost strokes"
    prev_end = -1
    for shot in a.shots:
        for stroke in shot.strokes:
            p = [getattr(stroke, name) for name in PHASE_NAMES]
            assert 0 <= p[0] and p[-1] < n, f"phase outside the clip: {p}, n={n}"
            order = p[:2] + p[3:]  # pause_end vs start is the known finding below
            assert order == sorted(order) and p[1] <= p[2] <= p[3] + 1, f"phases out of order: {dict(zip(PHASE_NAMES, p))}"
            assert stroke.start > prev_end, f"stroke starts at {stroke.start} before previous end {prev_end}"
            prev_end = stroke.end
    durations = a.metrics[["pause_ms", "backswing_ms", "forward_ms", "finish_hold_ms"]].to_numpy() if len(a.metrics) else np.zeros((0, 4))
    assert (durations >= 0).all() and np.isfinite(durations).all()


KNOWN = ([ShotSpec(practice_strokes=1, practice_amp_deg=12.0, practice_period_s=1.0, backswing_deg=5.0,
                   backswing_s=1.0, pause_s=0.0, follow_deg=5.0, forward_s=0.5, hold_s=0.0,
                   elbow_drop_pre_px=0.0, elbow_drop_post_px=0.0, head_lift_px=0.0)], 30, 0.0, False, 0, [])


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="Finding 2026-12-10: segment.py pause walk lets pause_end = start + 1")
@check
@given(sessions)
@example(KNOWN)
def test_pause_ends_before_forward_motion_starts(session):
    a, _ = analyses(*session)
    for shot in a.shots if a else []:
        for stroke in shot.strokes:
            assert stroke.pause_end <= stroke.start, f"pause_end {stroke.pause_end} > start {stroke.start}"
