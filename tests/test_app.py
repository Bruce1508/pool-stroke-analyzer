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
