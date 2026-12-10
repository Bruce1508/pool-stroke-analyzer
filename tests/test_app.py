import os

import pytest

from strokelab.config import Config
from strokelab.pipeline import analyze_track
from strokelab.store import save_session
from strokelab.synthetic import ShotSpec, make_session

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



def no_arm_track(path, cfg, progress=None):
    raw, meta, _ = make_session([ShotSpec()], fps=120)
    raw[["shoulder_x", "shoulder_y", "elbow_x", "elbow_y"]] = float("nan")
    return raw, meta


@pytest.mark.parametrize("no_arm, message", [(False, "Cannot open video: corrupt.mp4"), (True, "never detected")])
def test_unanalyzable_upload_shows_error_and_drops_previous_result(tmp_path, monkeypatch, no_arm, message):
    monkeypatch.chdir(tmp_path)
    if no_arm:
        monkeypatch.setattr("strokelab.pipeline.extract_track", no_arm_track)
    raw, meta, _ = make_session([ShotSpec()], fps=120)
    at = AppTest.from_file(APP, default_timeout=60)
    at.session_state["analysis"] = analyze_track(raw, meta, Config())
    (tmp_path / "old_overlay.mp4").write_bytes(b"old")
    at.session_state["overlay"] = str(tmp_path / "old_overlay.mp4")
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
