import os
import tempfile

import pytest

from strokelab.config import Config
from strokelab.pipeline import analyze_track
from strokelab.store import save_session
from strokelab.synthetic import ShotSpec, make_session, render_video

AppTest = pytest.importorskip("streamlit.testing.v1").AppTest
APP = os.path.join(os.path.dirname(__file__), "..", "app.py")


def test_app_loads_with_history(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    raw, meta, _ = make_session([ShotSpec(), ShotSpec(elbow_drop_pre_px=15)], fps=120)
    a = analyze_track(raw, meta, Config())
    save_session("strokes.db", a.metrics, "synthetic.mp4", meta.fps, "right", ["hit", "miss"])
    at = AppTest.from_file(APP, default_timeout=60).run()
    assert not at.exception
    assert at.title[0].value == "Pool stroke analyzer"


def test_history_with_one_session_shows_values_not_empty_charts(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    raw, meta, _ = make_session([ShotSpec(), ShotSpec(elbow_drop_pre_px=15)], fps=120)
    a = analyze_track(raw, meta, Config())
    save_session("strokes.db", a.metrics, "synthetic.mp4", meta.fps, "right", ["hit", "miss"])
    at = AppTest.from_file(APP, default_timeout=60).run()
    shown = {m.label: m.value for m in at.metric}
    assert shown["elbow_drop_pre_contact_pct"] == f"{a.metrics['elbow_drop_pre_contact_pct'].median():.2f}"
    assert shown["Hit rate"] == "50%"
    assert any("Only one session has a value so far" in c.value for c in at.caption)



def no_arm_track(path, cfg, progress=None):
    raw, meta, _ = make_session([ShotSpec()], fps=120)
    raw[["shoulder_x", "shoulder_y", "elbow_x", "elbow_y"]] = float("nan")
    return raw, meta


@pytest.mark.parametrize("no_arm, message", [(False, "Cannot open video: corrupt.mp4"), (True, "never detected")])
def test_unanalyzable_upload_shows_error_and_drops_previous_result(tmp_path, monkeypatch, no_arm, message):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "tmp").mkdir()
    monkeypatch.setenv("MPLCONFIGDIR", str(tmp_path / "mpl"))
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path / "tmp"))
    if no_arm:
        monkeypatch.setattr("strokelab.pipeline.extract_track", no_arm_track)
    raw, meta, _ = make_session([ShotSpec()], fps=120)
    at = AppTest.from_file(APP, default_timeout=60)
    at.session_state["analysis"] = analyze_track(raw, meta, Config())
    at.session_state["overlay"] = b"old overlay"
    at.session_state["video_name"] = "old.mp4"
    at.run()
    assert at.metric

    at.file_uploader[0].set_value(("corrupt.mp4", b"not a video" * 100, "video/mp4"))
    at.run()
    next(b for b in at.button if b.label == "Analyze").click().run()

    assert not at.exception
    assert [e.value for e in at.error if message in e.value]
    assert not at.metric
    assert "analysis" not in at.session_state
    assert {i.value for i in at.info} >= {"No saved sessions yet.", "Label shots as hit or miss in the Analyze tab first."}
    assert not list((tmp_path / "tmp").iterdir()), "failed analysis left files in the temp dir"


def test_successful_upload_shows_overlay_and_leaves_no_temp_files(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "tmp").mkdir()
    monkeypatch.setenv("MPLCONFIGDIR", str(tmp_path / "mpl"))
    raw, meta, _ = make_session([ShotSpec(practice_strokes=0)], fps=30, noise_px=0.5)
    render_video(raw, meta, str(tmp_path / "clip.mp4"))
    monkeypatch.setattr("strokelab.pipeline.extract_track", lambda path, cfg, progress=None: (raw, meta))
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path / "tmp"))
    at = AppTest.from_file(APP, default_timeout=120).run()
    at.file_uploader[0].set_value(("clip.mp4", (tmp_path / "clip.mp4").read_bytes(), "video/mp4"))
    at.run()
    next(b for b in at.button if b.label == "Analyze").click().run()

    assert not at.exception
    assert [m.value for m in at.metric if m.label == "Shots found"] == ["1"]
    assert isinstance(at.session_state["overlay"], bytes) and len(at.session_state["overlay"]) > 1000
    assert not list((tmp_path / "tmp").iterdir()), "successful analysis left files in the temp dir"


def test_analysis_runs_once_per_click_and_not_on_plain_reruns(tmp_path, monkeypatch):
    """#22: a rerun without a click (what a viewport change or reconnect causes) must not analyze again."""
    monkeypatch.chdir(tmp_path)
    (tmp_path / "tmp").mkdir()
    monkeypatch.setenv("MPLCONFIGDIR", str(tmp_path / "mpl"))
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path / "tmp"))
    calls = []

    def counting(path, cfg, progress=None):
        calls.append(path)
        return no_arm_track(path, cfg, progress)

    monkeypatch.setattr("strokelab.pipeline.extract_track", counting)
    at = AppTest.from_file(APP, default_timeout=60).run()
    at.file_uploader[0].set_value(("clip.mp4", b"not a video" * 100, "video/mp4"))
    at.run()
    assert calls == []
    at.button[0].click().run()
    assert len(calls) == 1
    at.run()
    at.run()
    assert len(calls) == 1
    at.button[0].click().run()
    assert len(calls) == 2


def test_app_shows_a_shot_with_not_measured_metrics_without_error(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("MPLCONFIGDIR", str(tmp_path / "mpl"))
    raw, meta, _ = make_session([ShotSpec()], fps=240, noise_px=5.0)
    a = analyze_track(raw, meta, Config())
    assert a.metrics["elbow_drop_pre_contact_pct"].isna().all()
    at = AppTest.from_file(APP, default_timeout=60)
    at.session_state["analysis"] = a
    at.session_state["overlay"] = b"overlay"
    at.session_state["video_name"] = "noisy.mp4"
    at.run()
    assert not at.exception
    assert [m.value for m in at.metric if m.label == "Shots found"] == ["1"]
