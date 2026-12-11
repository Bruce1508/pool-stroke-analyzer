import dataclasses

import numpy as np
import pytest

from strokelab.cli import main
from strokelab.config import Config
from strokelab.check import run_checks
from strokelab.pose import POINTS, VideoMeta
from strokelab.synthetic import ShotSpec, make_session


def fitted(raw, meta, share=0.6):
    """Set the frame height so the synthetic figure (nose to the lower of wrist and hip) fills `share` of it."""
    px = (np.fmax(raw["wrist_y"], raw["hip_y"]) - raw["nose_y"]).median()
    return dataclasses.replace(meta, height=int(px / share))


def session(fps=240.0, noise_px=0.5):
    raw, meta, _ = make_session([ShotSpec(practice_strokes=1)], fps=fps, noise_px=noise_px)
    return raw, fitted(raw, meta)


def failed(raw, meta):
    results = run_checks(raw, meta, Config())
    return [r for r in results if not r.ok]


def test_a_good_240_fps_side_view_clip_passes_every_check():
    raw, meta = session()
    results = run_checks(raw, meta, Config())
    assert [r.name for r in results] == ["fps", "body_span", "side_view", "arm_visible", "jitter"]
    assert all(r.ok for r in results)


def test_low_fps_fails_first():
    raw, meta = session(fps=60.0)
    f = failed(raw, meta)
    assert f[0].name == "fps" and "120" in f[0].fix


def test_player_too_small_in_frame_fails_body_span():
    raw, meta = session()
    meta = dataclasses.replace(meta, height=meta.height * 4)
    f = failed(raw, meta)
    assert f[0].name == "body_span" and f[0].value < 0.5


def test_tilted_stroke_axis_fails_side_view():
    raw, meta = session()
    a = np.radians(40)
    for p in ("elbow", "wrist", "bridge_wrist"):
        x, y = raw[f"{p}_x"] - raw["shoulder_x"], raw[f"{p}_y"] - raw["shoulder_y"]
        raw[f"{p}_x"] = raw["shoulder_x"] + x * np.cos(a) - y * np.sin(a)
        raw[f"{p}_y"] = raw["shoulder_y"] + x * np.sin(a) + y * np.cos(a)
    f = failed(raw, fitted(raw, meta))
    assert f[0].name == "side_view" and f[0].value > 20


def test_elbow_hidden_for_a_third_of_the_frames_fails_arm_visible():
    raw, meta = session()
    raw.loc[raw.index % 3 == 0, "elbow_vis"] = 0.0
    assert failed(raw, meta)[0].name == "arm_visible"


def test_noisy_keypoints_fail_jitter():
    raw, meta = session(noise_px=8.0)
    f = failed(raw, meta)
    assert f[0].name == "jitter" and f[0].value > 1.5


def test_only_the_first_failure_is_reported_when_several_fail():
    raw, meta = session(fps=60.0, noise_px=8.0)
    results = run_checks(raw, meta, Config())
    assert [r.name for r in results if not r.ok] == ["fps"] and results[-1].name == "fps"


def test_a_track_without_the_arm_fails_with_a_message_instead_of_crashing():
    raw, meta = session()
    for p in ("shoulder", "elbow"):
        raw[f"{p}_x"] = np.nan
        raw[f"{p}_y"] = np.nan
        raw[f"{p}_vis"] = 0.0
    f = failed(raw, meta)
    assert f and f[0].name == "arm_visible"


def test_cli_prints_pass_or_the_failed_check_and_exits_accordingly(tmp_path, monkeypatch, capsys):
    good, bad = session(), session(fps=60.0)
    for name, (raw, meta) in {"good": good, "bad": bad}.items():
        monkeypatch.setattr("strokelab.pose.extract_track", lambda *a, _r=(raw, meta), **k: _r)
        monkeypatch.setattr("strokelab.check.extract_track", lambda *a, _r=(raw, meta), **k: _r)
        clip = tmp_path / f"{name}.mp4"
        clip.write_bytes(b"x")
        if name == "good":
            main(["check", str(clip)])
            assert "PASS" in capsys.readouterr().out
        else:
            with pytest.raises(SystemExit) as e:
                main(["check", str(clip)])
            out = capsys.readouterr().out
            assert e.value.code == 1 and "FAIL fps" in out and "Fix:" in out


def test_frames_where_the_pose_was_lost_count_as_not_visible():
    raw, meta = session()
    for p in POINTS:
        raw.loc[400:699, [f"{p}_x", f"{p}_y"]] = np.nan
        raw.loc[400:699, f"{p}_vis"] = 0.0
    f = failed(raw, meta)
    assert f[0].name == "arm_visible" and f[0].value < 0.9


def test_elbow_and_wrist_must_be_visible_in_the_same_frames():
    raw, meta = session()
    raw.loc[raw.index % 25 < 2, "elbow_vis"] = 0.0
    raw.loc[raw.index % 25 // 2 == 6, "wrist_vis"] = 0.0
    f = failed(raw, meta)
    assert f[0].name == "arm_visible" and f[0].value == pytest.approx(0.84, abs=0.03)


def test_a_clip_with_no_stroke_cannot_pass_the_side_view_check():
    raw, meta, _ = make_session([ShotSpec(practice_strokes=0)], fps=240.0, noise_px=0.5)
    still = raw.iloc[:240].copy()
    meta = fitted(still, VideoMeta("still", 240.0, meta.width, meta.height, len(still)))
    f = failed(still, meta)
    assert f and f[0].name == "side_view" and f[0].value is None and "no stroke" in f[0].detail


def test_the_check_refuses_a_meta_without_frame_height():
    raw, meta = session()
    with pytest.raises(ValueError, match="frame height"):
        run_checks(raw, dataclasses.replace(meta, height=0), Config())


def test_a_missing_clip_raises_a_controlled_error(tmp_path):
    from strokelab.check import check_video
    from strokelab.pose import VideoError

    with pytest.raises(VideoError, match="Cannot open video"):
        check_video(tmp_path / "nope.mp4", Config())
