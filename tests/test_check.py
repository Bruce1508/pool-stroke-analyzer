import dataclasses
import re

import numpy as np
import pytest

from strokelab.cli import main
from strokelab.config import Config
from strokelab.check import run_checks
from strokelab.pose import POINTS, VideoMeta
from strokelab.synthetic import ShotSpec, make_session


def session(fps=240.0, noise_px=0.5):
    raw, meta, _ = make_session([ShotSpec(practice_strokes=1)], fps=fps, noise_px=noise_px)
    return raw, meta


def failed(raw, meta):
    results = run_checks(raw, meta, Config())
    return [r for r in results if not r.ok]


def test_a_good_240_fps_side_view_clip_passes_every_check():
    raw, meta = session()
    results = run_checks(raw, meta, Config())
    assert [r.name for r in results] == ["fps", "arm_size", "side_view", "arm_visible", "jitter"]
    assert all(r.ok for r in results)


def test_below_60_fps_fails_first_and_60_fps_passes_the_fps_check():
    raw, meta = session(fps=30.0)
    f = failed(raw, meta)
    assert f[0].name == "fps" and "60" in f[0].fix
    for fps in (60.0, 59.96, 59.94):
        raw, meta = session(fps=fps)
        assert run_checks(raw, meta, Config())[0].ok


def test_a_player_too_small_at_the_model_input_size_fails_arm_size():
    raw, meta = session()
    f = failed(raw, dataclasses.replace(meta, width=meta.width * 6, height=meta.height * 6))
    assert f[0].name == "arm_size" and f[0].value < 60.0 and "closer" in f[0].fix


def test_arm_size_is_measured_after_the_pose_resize_not_in_original_pixels():
    raw, meta = session()
    cfg = Config()
    size = lambda m: next(r for r in run_checks(raw, m, cfg) if r.name == "arm_size").value
    small_frame = dataclasses.replace(meta, width=640, height=360)  # no resize: the arm keeps its pixels
    wide_frame = dataclasses.replace(meta, width=1920, height=1080)  # shrunk to max_width: fewer pixels
    assert size(wide_frame) == pytest.approx(size(small_frame) * cfg.max_width / 1920)


def test_tilted_stroke_axis_fails_side_view():
    raw, meta = session()
    a = np.radians(40)
    for p in ("elbow", "wrist", "bridge_wrist"):
        x, y = raw[f"{p}_x"] - raw["shoulder_x"], raw[f"{p}_y"] - raw["shoulder_y"]
        raw[f"{p}_x"] = raw["shoulder_x"] + x * np.cos(a) - y * np.sin(a)
        raw[f"{p}_y"] = raw["shoulder_y"] + x * np.sin(a) + y * np.cos(a)
    f = failed(raw, meta)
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
    raw, meta = session(fps=30.0, noise_px=8.0)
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
    good, bad = session(), session(fps=30.0)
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
    meta = VideoMeta("still", 240.0, meta.width, meta.height, len(still))
    f = failed(still, meta)
    assert f and f[0].name == "side_view" and f[0].value is None and "no stroke" in f[0].detail


def test_the_check_refuses_a_meta_without_frame_height():
    raw, meta = session()
    with pytest.raises(ValueError, match="frame size"):
        run_checks(raw, dataclasses.replace(meta, height=0), Config())


def test_a_missing_clip_raises_a_controlled_error(tmp_path):
    from strokelab.check import check_video
    from strokelab.pose import VideoError

    with pytest.raises(VideoError, match="Cannot open video"):
        check_video(tmp_path / "nope.mp4", Config())


def _moving_blob_video(path, content_frames, repeat, header_fps, step=10):
    import cv2

    out = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), header_fps, (320, 180))
    for i in range(content_frames):
        img = np.zeros((180, 320, 3), np.uint8)
        cv2.circle(img, (20 + (i * step) % 280, 90), 25, (255, 255, 255), -1)
        for _ in range(repeat):
            out.write(img)
    out.release()
    return path


def _slow_phase_video(path, header_fps=240.0):
    """Every frame distinct, but a long slow phase (0.4 px per frame) before a fast one: quiet pairs, no repeats."""
    import cv2

    out = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), header_fps, (832, 464))
    x = 100.0
    for i in range(720):
        x += 0.4 if i < 480 else 3.0
        m = np.float32([[1, 0, x - 100], [0, 1, 0]])
        base = np.zeros((464, 832, 3), np.uint8)
        cv2.rectangle(base, (100, 150), (140, 330), (200, 200, 200), -1)
        out.write(cv2.warpAffine(base, m, (832, 464)))
    out.release()
    return path


def test_a_video_that_repeats_frames_reports_its_real_frame_rate(tmp_path):
    from strokelab.check import distinct_frame_rate

    path = _moving_blob_video(tmp_path / "dup.mp4", content_frames=60, repeat=4, header_fps=120.0)
    assert distinct_frame_rate(path, Config()) == pytest.approx(30.0, abs=1.0)


def test_a_video_with_every_frame_distinct_keeps_its_header_rate(tmp_path):
    from strokelab.check import distinct_frame_rate

    path = _moving_blob_video(tmp_path / "real.mp4", content_frames=240, repeat=1, header_fps=120.0, step=3)
    assert distinct_frame_rate(path, Config()) == pytest.approx(120.0)


def test_a_genuine_high_fps_clip_with_slow_phases_is_not_taken_for_repeats(tmp_path):
    from strokelab.check import distinct_frame_rate

    assert distinct_frame_rate(_slow_phase_video(tmp_path / "slow.mp4"), Config()) == pytest.approx(240.0)


def test_a_video_with_no_motion_cannot_be_judged(tmp_path):
    import cv2

    from strokelab.check import distinct_frame_rate

    path = tmp_path / "still.mp4"
    out = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), 120.0, (320, 180))
    for _ in range(300):
        out.write(np.full((180, 320, 3), 60, np.uint8))
    out.release()
    assert cv2.VideoCapture(str(path)).get(cv2.CAP_PROP_FRAME_COUNT) == 300
    assert distinct_frame_rate(path, Config()) is None


def test_an_unreadable_file_cannot_be_judged(tmp_path):
    from strokelab.check import distinct_frame_rate

    assert distinct_frame_rate(tmp_path / "nope.mp4", Config()) is None


def test_check_rejects_repeated_frames_before_running_pose(tmp_path, monkeypatch):
    from strokelab.check import check_video

    def no_pose(*a, **k):
        raise AssertionError("pose must not run on a video that repeats frames")

    monkeypatch.setattr("strokelab.check.extract_track", no_pose)
    path = _moving_blob_video(tmp_path / "dup.mp4", content_frames=60, repeat=4, header_fps=120.0)
    results = check_video(path, Config())
    assert [r.name for r in results] == ["fps", "frame_rate"] and results[0].ok and not results[1].ok
    assert "60 fps" in results[1].fix and "30" in results[1].detail


def test_a_240_fps_header_over_60_fps_content_fails_even_though_60_fps_is_accepted(tmp_path, monkeypatch):
    from strokelab.check import check_video

    monkeypatch.setattr("strokelab.check.extract_track", lambda *a, **k: (_ for _ in ()).throw(AssertionError("pose ran")))
    path = _moving_blob_video(tmp_path / "dup240.mp4", content_frames=60, repeat=4, header_fps=240.0)
    results = check_video(path, Config())
    assert [r.name for r in results] == ["fps", "frame_rate"] and not results[1].ok and results[1].value == pytest.approx(60.0, abs=2.0)


def test_check_adds_the_frame_rate_result_after_the_header_check_for_a_real_clip(tmp_path, monkeypatch):
    from strokelab.check import check_video

    raw, meta = session()
    monkeypatch.setattr("strokelab.check.extract_track", lambda *a, **k: (raw, meta))
    path = _moving_blob_video(tmp_path / "real.mp4", content_frames=240, repeat=1, header_fps=240.0, step=3)
    names = [r.name for r in check_video(path, Config())]
    assert names[:2] == ["fps", "frame_rate"] and names[2:] == ["arm_size", "side_view", "arm_visible", "jitter"]


@pytest.mark.parametrize("repeat", [2, 3, 4, 5, 6])
def test_the_repeat_factor_is_found_exactly(tmp_path, repeat):
    from strokelab.check import distinct_frame_rate

    path = _moving_blob_video(tmp_path / f"dup{repeat}.mp4", content_frames=80, repeat=repeat, header_fps=120.0)
    assert distinct_frame_rate(path, Config()) == pytest.approx(120.0 / repeat)


def _repeated_with_quiet_stretches(path, repeat, still_lead=45, pause_every=None):
    """A moving blob whose content has quiet stretches (a still lead, and pauses), every content frame repeated."""
    import cv2

    out = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), 240.0, (320, 180))
    x = 20
    for i in range(still_lead + 160):
        moving = i >= still_lead and not (pause_every and ((i - still_lead) // pause_every) % 2 == 1)
        x = (x + 7) % 280 if moving else x
        img = np.zeros((180, 320, 3), np.uint8)
        cv2.circle(img, (20 + x, 90), 25, (255, 255, 255), -1)
        for _ in range(repeat):
            out.write(img)
    out.release()
    return path


@pytest.mark.parametrize("still_lead, pause_every", [(45, None), (0, 15), (60, 20), (200, None)])
def test_repeats_are_found_when_the_content_has_quiet_stretches(tmp_path, still_lead, pause_every):
    from strokelab.check import distinct_frame_rate

    path = _repeated_with_quiet_stretches(tmp_path / "quiet.mp4", repeat=4, still_lead=still_lead, pause_every=pause_every)
    assert distinct_frame_rate(path, Config()) == pytest.approx(60.0)


def test_a_clip_too_short_to_judge_gives_none(tmp_path):
    from strokelab.check import distinct_frame_rate

    path = _moving_blob_video(tmp_path / "short.mp4", content_frames=3, repeat=4, header_fps=120.0)
    assert distinct_frame_rate(path, Config()) is None


def test_the_frame_rate_line_says_when_it_found_no_repeats_instead_of_claiming_a_measurement(tmp_path, monkeypatch):
    from strokelab.check import check_video

    raw, meta = session()
    monkeypatch.setattr("strokelab.check.extract_track", lambda *a, **k: (raw, meta))
    path = _moving_blob_video(tmp_path / "real.mp4", content_frames=240, repeat=1, header_fps=240.0, step=3)
    line = next(r for r in check_video(path, Config()) if r.name == "frame_rate")
    assert line.ok and "no repeated frames" in line.detail


def test_arm_size_detail_shows_one_decimal_so_59_96_px_does_not_read_as_60():
    raw, meta = session()
    cfg = Config(check_min_arm_px=1e6)
    r = [x for x in run_checks(raw, meta, cfg) if x.name == "arm_size"][0]
    assert not r.ok and re.search(r"\d+\.\d px long", r.detail)
