import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from strokelab.cli import main
from strokelab.config import Config
from strokelab.pipeline import analyze_track
from strokelab.pose import VideoError
from strokelab.store import load_shots, metric_vs_outcome, save_session
from strokelab.synthetic import ShotSpec, make_session

GOOD = ShotSpec(practice_strokes=2)
BAD = ShotSpec(practice_strokes=3, pause_s=0.0, elbow_drop_pre_px=15, head_lift_px=12, hold_s=0.1)


def run(shots, **kw):
    raw, meta, truth = make_session(shots, **kw)
    return analyze_track(raw, meta, Config()), truth


@pytest.mark.parametrize("fps", [240, 120])
@pytest.mark.parametrize("mirror", [False, True])
def test_finds_shots_and_practice_strokes(fps, mirror):
    a, truth = run([GOOD, BAD], fps=fps, noise_px=2.0, mirror=mirror)
    assert len(a.shots) == 2
    assert [s.practice_count for s in a.shots] == [t["practice_strokes"] for t in truth]


@pytest.mark.parametrize("fps", [240, 120])
def test_metrics_match_ground_truth(fps):
    a, truth = run([GOOD, BAD], fps=fps, noise_px=2.0)
    for (_, m), t in zip(a.metrics.iterrows(), truth):
        assert abs(m["contact_frame"] - t["contact_frame"]) <= 0.015 * fps
        assert m["elbow_drop_pre_contact_pct"] == pytest.approx(t["elbow_drop_pre_contact_pct"], abs=2.5)
        assert m["forearm_angle_contact_deg"] == pytest.approx(t["forearm_angle_contact_deg"], abs=4)
        assert m["head_lift_pct"] == pytest.approx(t["head_lift_pct"], abs=2.5)
        assert m["pause_ms"] == pytest.approx(t["pause_ms"], abs=100)


def test_flags_separate_good_and_bad_strokes():
    a, _ = run([GOOD, BAD], fps=240, noise_px=1.0)
    good, bad = a.metrics["flags"]
    assert good == []
    assert {"elbow_drop_early", "head_lift", "no_pause", "no_finish_hold"} <= set(bad)


def test_low_fps_warns():
    a, _ = run([GOOD], fps=30, noise_px=1.0)
    assert any("fps" in w for w in a.warnings)


def test_60_fps_does_not_warn_about_frame_rate():
    a, _ = run([GOOD], fps=60, noise_px=1.0)
    assert not any("fps" in w for w in a.warnings)


def test_missing_arm_is_reported_not_crashing():
    raw, meta, _ = make_session([GOOD], fps=120)
    raw.loc[:, ["elbow_vis", "wrist_vis"]] = 0.0
    with pytest.raises(VideoError, match="never detected"):
        analyze_track(raw, meta, Config())


def test_cli_reports_unreadable_video_without_traceback(tmp_path):
    clip = tmp_path / "corrupt.mp4"
    clip.write_bytes(b"not a video" * 100)
    proc = subprocess.run(
        [sys.executable, "-m", "strokelab", "analyze", str(clip), "--out", str(tmp_path / "out")],
        capture_output=True, text=True, timeout=120, cwd=Path(__file__).resolve().parents[1],
    )
    assert proc.returncode == 1
    assert proc.stderr.strip().splitlines()[-1] == f"strokelab: Cannot open video: {clip}"
    assert "Traceback" not in proc.stderr
    assert not (tmp_path / "out").exists()


def test_jitter_rejects_clip_without_arm(monkeypatch, capsys):
    raw, meta, _ = make_session([GOOD], fps=120)
    raw[["shoulder_x", "shoulder_y", "elbow_x", "elbow_y"]] = np.nan
    monkeypatch.setattr("strokelab.pose.extract_track", lambda video, cfg, progress=None: (raw, meta))
    with pytest.raises(VideoError, match="never detected"):
        main(["jitter", "still.mp4"])
    assert "nan" not in capsys.readouterr().out


def test_store_roundtrip_and_insights(tmp_path):
    db = tmp_path / "s.db"
    rng = np.random.default_rng(0)
    rows = []
    for i in range(40):
        hit = i % 2 == 0
        rows.append({"shot": i + 1, "time_s": float(i), "flags": [], "practice_strokes": 2,
                     "elbow_drop_pre_contact_pct": rng.normal(1 if hit else 8, 1.5),
                     "pause_ms": rng.normal(250, 50)})
    df = pd.DataFrame(rows)
    save_session(db, df, "x.mp4", 240, "right", ["hit" if i % 2 == 0 else "miss" for i in range(40)])
    shots = load_shots(db)
    assert len(shots) == 40 and set(shots["outcome"]) == {"hit", "miss"}
    res = metric_vs_outcome(shots)
    top = res.iloc[0]
    assert top["metric"] == "elbow_drop_pre_contact_pct" and top["r"] < -0.5


def test_motion_after_the_final_stroke_is_ignored():
    from strokelab.segment import Stroke, group_shots
    from strokelab.signals import Kinematics

    n = 1000
    kin = Kinematics(L=100, sign=1, axis=np.array([1.0, 0.0]), u=np.zeros(n), v=np.zeros(n),
                     v_still=np.zeros(n), head_y=np.zeros(n), down=np.ones(n, bool), fps=100)
    mk = lambda c, speed: Stroke(c - 30, c - 20, c - 10, c - 5, c, c + 5, c + 10, speed, 0.5)
    shots = group_shots([mk(100, 2.0), mk(200, 2.1), mk(300, 6.0), mk(400, 2.5)], kin, Config())
    assert len(shots) == 1
    assert shots[0].final.contact == 300
    assert shots[0].practice_count == 2 and shots[0].ignored_after == 1


@pytest.mark.parametrize("fps", [240, 60])
def test_backswing_and_tempo_without_a_pause(fps):
    # Truth: 600 ms backswing and 150 ms from forward start to contact, so tempo about 4.
    a, _ = run([ShotSpec(practice_strokes=2, pause_s=0.0)], fps=fps, noise_px=1.0)
    m = a.metrics.iloc[0]
    assert m["pause_ms"] < 100
    assert 400 < m["backswing_ms"] < 800
    assert 3.0 < m["tempo_ratio"] < 5.0


def test_overlay_of_unreadable_video_raises_and_cleans_up(tmp_path, monkeypatch):
    import tempfile

    from strokelab.render import render_overlay

    (tmp_path / "tmp").mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path / "tmp"))
    a, _ = run([GOOD], fps=30)
    with pytest.raises(VideoError, match="Could read only 0 of"):
        render_overlay(a, tmp_path / "missing.mp4", tmp_path / "overlay.mp4")
    assert not list((tmp_path / "tmp").iterdir())


def test_overlay_of_truncated_video_raises(tmp_path):
    from strokelab.render import render_overlay
    from strokelab.synthetic import render_video

    raw, meta, _ = make_session([GOOD], fps=30)
    a = analyze_track(raw, meta, Config())
    render_video(raw.iloc[:20], meta, str(tmp_path / "short.mp4"))
    with pytest.raises(VideoError, match=f"Could read only 20 of {len(raw)}"):
        render_overlay(a, tmp_path / "short.mp4", tmp_path / "overlay.mp4")
