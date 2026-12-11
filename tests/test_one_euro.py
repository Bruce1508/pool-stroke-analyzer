import numpy as np
import pytest

from strokelab.config import Config
from strokelab.pipeline import analyze_track
from strokelab.signals import clean_track, one_euro
from strokelab.synthetic import ShotSpec, make_session

FPS = 120.0


def smoothstep_move(n=240, start=80, length=24, size=100.0):
    x = np.zeros(n)
    t = np.clip((np.arange(n) - start) / length, 0, 1)
    x[:] = size * (3 * t**2 - 2 * t**3)
    return x


def test_a_constant_signal_is_unchanged():
    assert one_euro(np.full(100, 42.0), FPS, 100.0, 2.0, 5.0, 1.0) == pytest.approx(42.0)


def test_noise_around_a_still_point_is_strongly_reduced():
    rng = np.random.default_rng(0)
    out = one_euro(rng.normal(0, 1.0, 600), FPS, 100.0, 2.0, 5.0, 1.0)
    assert np.std(out[50:-50]) < 0.35


def test_a_constant_velocity_ramp_is_followed_without_lag():
    ramp = np.arange(300) * 0.8
    out = one_euro(ramp, FPS, 100.0, 2.0, 5.0, 1.0)
    assert np.max(np.abs(out[60:-60] - ramp[60:-60])) < 0.5


def test_a_higher_beta_follows_a_fast_move_more_closely():
    move = smoothstep_move()
    slow = one_euro(move, FPS, 100.0, 2.0, 0.0, 1.0)
    fast = one_euro(move, FPS, 100.0, 2.0, 5.0, 1.0)
    assert np.max(np.abs(fast - move)) < 0.5 * np.max(np.abs(slow - move))


def test_nan_stays_nan_and_runs_are_filtered_separately():
    x = np.concatenate([np.full(50, 10.0), np.full(20, np.nan), np.full(50, 500.0)])
    out = one_euro(x, FPS, 100.0, 2.0, 5.0, 1.0)
    assert np.isnan(out[50:70]).all()
    assert out[:50] == pytest.approx(10.0) and out[70:] == pytest.approx(500.0)


def analysis(filter_name, noise=1.5):
    raw, meta, truth = make_session([ShotSpec(practice_strokes=1)], fps=FPS, noise_px=noise)
    return analyze_track(raw, meta, Config(filter=filter_name)), truth


def test_default_filter_is_savgol_and_unknown_names_are_rejected():
    assert Config().filter == "savgol"
    raw, meta, _ = make_session([ShotSpec()], fps=FPS)
    with pytest.raises(ValueError, match="filter"):
        clean_track(raw, FPS, Config(filter="kalman"))


def test_one_euro_finds_the_same_shot_with_contact_close_to_savgol():
    sg, _ = analysis("savgol")
    oe, _ = analysis("one_euro")
    assert len(oe.metrics) == len(sg.metrics) == 1
    assert abs(int(oe.metrics.iloc[0]["contact_frame"]) - int(sg.metrics.iloc[0]["contact_frame"])) <= 2


def test_one_euro_removes_more_keypoint_noise_than_savgol_on_a_still_track():
    raw, meta, _ = make_session([ShotSpec(practice_strokes=0)], fps=FPS, noise_px=3.0)
    still = raw.iloc[:100]
    sg = clean_track(still, FPS, Config(filter="savgol"))["elbow_x"].to_numpy()
    oe = clean_track(still, FPS, Config(filter="one_euro"))["elbow_x"].to_numpy()
    assert np.nanstd(np.diff(oe)) < 0.5 * np.nanstd(np.diff(sg))


def test_the_cli_exposes_the_filter_and_reports_record_it(tmp_path, monkeypatch):
    from strokelab.cli import main
    from strokelab.reliability_report import to_markdown

    seen = []
    monkeypatch.setattr("strokelab.cli.analyze_video", lambda video, cfg, progress=None: seen.append(cfg.filter) or (_ for _ in ()).throw(SystemExit(0)))
    for flags in ([], ["--filter", "one_euro"]):
        with pytest.raises(SystemExit):
            main(["analyze", str(tmp_path / "x.mp4"), *flags])
    assert seen == ["savgol", "one_euro"]
    report = {
        "clip": "c", "verdict": "PASS", "fps": 240.0, "video_s": 1.0, "clip_sha256": "x" * 16,
        "settings": {"arm": "right", "model": "full", "max_width": 960, "filter": "one_euro"}, "metrics": {},
        "perturbations": {}, "unmatched_shots": [], "jitter": {"elbow_pct": 0.5, "wrist_pct": 0.5, "frames": 1, "target_pct": 1.5, "ok": True},
    }
    assert "filter one_euro" in to_markdown(report)
