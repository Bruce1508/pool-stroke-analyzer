import cv2
import numpy as np
import pytest

from strokelab.ball import ball_contact, find_ball
from strokelab.config import Config
from strokelab.pipeline import analyze_track
from strokelab.synthetic import ShotSpec, make_session

W, H, FPS = 1280, 720, 120.0
RADIUS = 15  # about 0.1 L on the synthetic figure, like a real ball against the upper arm


def frame(ball_xy=None, hidden=False, other=None) -> np.ndarray:
    img = np.full((H, W), 90, np.uint8)
    if other is not None:
        cv2.circle(img, other, RADIUS, 235, -1)
    if ball_xy is not None and not hidden:
        cv2.circle(img, (int(ball_xy[0]), int(ball_xy[1])), RADIUS, 245, -1)
    return img


def session():
    raw, meta, truth = make_session([ShotSpec(practice_strokes=1)], fps=FPS, noise_px=0.0)
    return raw, meta, analyze_track(raw, meta, Config())


def ball_spot(a, ahead_L=1.5):
    st = a.shots[0].final
    bx, by = a.track["bridge_wrist_x"][st.pause_end - 1], a.track["bridge_wrist_y"][st.pause_end - 1]
    return bx + a.kin.sign * ahead_L * a.kin.L, by


def reader(a, leaves_at, hidden=(), speed=10.0, other=None):
    """Frames with a ball that rests at its spot until `leaves_at`, then rolls away along the stroke direction."""
    x0, y0 = ball_spot(a)

    def read(i):
        if i < leaves_at:
            return frame((x0, y0), hidden=i in hidden, other=other)
        return frame((x0 + a.kin.sign * speed * (i - leaves_at + 1), y0), other=other)

    return read


def test_the_ball_ahead_of_the_bridge_hand_is_found_and_a_farther_ball_is_ignored():
    _, _, a = session()
    x0, y0 = ball_spot(a)
    st = a.shots[0].final
    other = (int(x0 + a.kin.sign * 4 * a.kin.L), int(y0))
    found = find_ball(frame((x0, y0), other=other), a.track["bridge_wrist_x"][st.pause_end - 1], a.track["bridge_wrist_y"][st.pause_end - 1], a.kin.L, a.kin.sign, Config())
    assert found is not None
    assert (found[0], found[1]) == pytest.approx((x0, y0), abs=2.0) and found[2] == pytest.approx(RADIUS, abs=2.0)


def test_no_ball_in_the_search_window_returns_none():
    _, _, a = session()
    st = a.shots[0].final
    assert ball_contact(lambda i: frame(), st, a.track, a.kin, Config()) is None


def test_contact_is_the_first_frame_the_ball_has_moved():
    _, _, a = session()
    st = a.shots[0].final
    leaves = st.contact + 2
    assert ball_contact(reader(a, leaves), st, a.track, a.kin, Config()) == leaves


def test_a_frame_where_the_cue_hides_the_ball_before_it_leaves_does_not_count_as_contact():
    _, _, a = session()
    st = a.shots[0].final
    leaves = st.contact + 3
    assert ball_contact(reader(a, leaves, hidden={leaves - 2}), st, a.track, a.kin, Config()) == leaves


def test_a_ball_that_never_moves_gives_no_contact():
    _, _, a = session()
    st = a.shots[0].final
    assert ball_contact(reader(a, 10**6), st, a.track, a.kin, Config()) is None


def test_a_ball_moving_far_from_the_proxy_is_rejected_as_a_misdetection():
    _, _, a = session()
    st = a.shots[0].final
    assert ball_contact(reader(a, st.end + 40), st, a.track, a.kin, Config()) is None


def test_pipeline_reports_the_gap_and_keeps_the_proxy_by_default():
    raw, meta, a0 = session()
    st = a0.shots[0].final
    leaves = st.contact + 2
    a = analyze_track(raw, meta, Config(), read_gray=reader(a0, leaves))
    m = a.metrics.iloc[0]
    assert m["contact_ball_frame"] == leaves and m["contact_proxy_frame"] == st.contact
    assert m["contact_frame"] == st.contact
    assert m["proxy_minus_ball_ms"] == pytest.approx((st.contact - leaves) * 1000 / FPS)


def test_contact_source_ball_replaces_the_proxy_and_falls_back_when_no_ball_is_found():
    raw, meta, a0 = session()
    st = a0.shots[0].final
    leaves = st.contact + 2
    a = analyze_track(raw, meta, Config(contact_source="ball"), read_gray=reader(a0, leaves))
    assert a.metrics.iloc[0]["contact_frame"] == leaves
    b = analyze_track(raw, meta, Config(contact_source="ball"), read_gray=lambda i: frame())
    assert b.metrics.iloc[0]["contact_frame"] == st.contact and np.isnan(b.metrics.iloc[0]["contact_ball_frame"])
    c = analyze_track(raw, meta, Config(contact_source="ball"))
    assert c.metrics.iloc[0]["contact_frame"] == st.contact


def test_unknown_contact_source_is_rejected():
    raw, meta, _ = session()
    with pytest.raises(ValueError, match="contact_source"):
        analyze_track(raw, meta, Config(contact_source="radar"))


def _labelled_clips():
    import json
    from pathlib import Path

    data = Path(__file__).resolve().parent.parent / "data"
    manifest = data / "manifest.json"
    if not manifest.exists():
        return []
    return [
        (data / c["file"], c) for c in json.loads(manifest.read_text())["clips"]
        if (data / c["file"]).exists() and (c.get("labels") or {}).get("contact_frames")
    ]


@pytest.mark.parametrize("clip, entry", _labelled_clips() or [pytest.param(None, None, marks=pytest.mark.skip(reason="no labelled clip in data/"))])
def test_cue_ball_contact_is_close_to_the_labelled_contact_on_a_real_clip(clip, entry):
    from urllib.error import URLError

    from strokelab.pipeline import analyze_video
    from strokelab.pose_mediapipe import ensure_model

    cfg = Config(arm=entry.get("arm", "right"))
    try:
        ensure_model(cfg.model)
    except (OSError, URLError) as e:
        pytest.skip(f"pose model unavailable: {e}")
    labels = entry["labels"]
    a = analyze_video(clip, cfg)
    ball = [b for b in a.metrics["contact_ball_frame"] if b == b]
    assert ball, "cue ball contact not found on a clip where the ball is visible"
    slack = labels.get("contact_uncertainty_frames", 1) + 1
    assert min(abs(b - c) for b in ball for c in labels["contact_frames"]) <= slack


def test_a_ball_that_leaves_after_the_stroke_ended_is_rejected_by_the_stroke_window():
    _, _, a = session()
    st = a.shots[0].final
    assert ball_contact(reader(a, st.end + 10), st, a.track, a.kin, Config()) is None


def test_a_missing_frame_gives_none_not_a_guessed_contact():
    _, _, a = session()
    st = a.shots[0].final
    leaves = st.contact + 2
    inner = reader(a, leaves)
    assert ball_contact(lambda i: None if i == leaves + 1 else inner(i), st, a.track, a.kin, Config()) is None


def test_a_stroke_with_no_pause_before_the_first_frame_gives_none():
    from dataclasses import replace

    _, _, a = session()
    st = replace(a.shots[0].final, pause_end=0)
    asked = []
    inner = reader(a, st.contact + 2)
    assert ball_contact(lambda i: asked.append(i) or inner(i), st, a.track, a.kin, Config()) is None
    assert asked == []


def test_a_mirrored_clip_looks_for_the_ball_on_the_left():
    raw, meta, _ = make_session([ShotSpec(practice_strokes=1)], fps=FPS, noise_px=0.0, mirror=True)
    a = analyze_track(raw, meta, Config())
    assert a.kin.sign == -1
    st = a.shots[0].final
    x0, y0 = ball_spot(a)
    assert x0 < a.track["bridge_wrist_x"][st.pause_end - 1]
    assert ball_contact(reader(a, st.contact + 2), st, a.track, a.kin, Config()) == st.contact + 2


def test_asking_for_the_ball_without_a_video_or_without_a_ball_warns_and_uses_the_proxy():
    raw, meta, a0 = session()
    cfg = Config(contact_source="ball")
    assert any("needs the video" in w for w in analyze_track(raw, meta, cfg).warnings)
    assert any("not found" in w for w in analyze_track(raw, meta, cfg, read_gray=lambda i: frame()).warnings)
    assert not any("cue ball" in w for w in analyze_track(raw, meta, Config()).warnings)


def test_video_gray_keeps_one_frame_and_reads_the_right_ones(tmp_path):
    import cv2

    from strokelab.pipeline import VideoGray

    path = tmp_path / "v.mp4"
    out = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), 30.0, (64, 48))
    for i in range(20):
        out.write(np.full((48, 64, 3), 10 * i + 5, np.uint8))
    out.release()
    with VideoGray(path) as g:
        means = [int(g(i).mean()) for i in (0, 1, 2, 10, 11, 5)]
        assert len(g._last) == 2 and g(99) is None
    assert means == pytest.approx([5, 15, 25, 105, 115, 55], abs=6)
