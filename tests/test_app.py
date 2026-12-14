import os
import tempfile

import pytest

from strokelab.config import Config
from strokelab.pipeline import analyze_track
from strokelab.pose import VideoError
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
        good = make_session([ShotSpec()], fps=120)[:2]
        monkeypatch.setattr("strokelab.check.extract_track", lambda path, cfg, progress=None: good)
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
    raw, meta, _ = make_session([ShotSpec(practice_strokes=0)], fps=60, noise_px=0.5)
    render_video(raw, meta, str(tmp_path / "clip.mp4"))
    monkeypatch.setattr("strokelab.check.extract_track", lambda path, cfg, progress=None: (raw, meta))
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

    good = make_session([ShotSpec()], fps=120)[:2]
    monkeypatch.setattr("strokelab.check.extract_track", lambda path, cfg, progress=None: good)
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


def upload_clip(tmp_path, monkeypatch, fps, noise_px=0.5):
    """An app with a rendered clip uploaded. Pose is faked in the setup check and in the analysis, which counts its calls."""
    monkeypatch.chdir(tmp_path)
    (tmp_path / "tmp").mkdir()
    monkeypatch.setenv("MPLCONFIGDIR", str(tmp_path / "mpl"))
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path / "tmp"))
    raw, meta, _ = make_session([ShotSpec(practice_strokes=1)], fps=fps, noise_px=noise_px)
    render_video(raw, meta, str(tmp_path / "clip.mp4"))
    calls = []

    def analysis_pose(path, cfg, progress=None):
        calls.append(path)
        return raw, meta

    monkeypatch.setattr("strokelab.check.extract_track", lambda path, cfg, progress=None: (raw, meta))
    monkeypatch.setattr("strokelab.pipeline.extract_track", analysis_pose)
    at = AppTest.from_file(APP, default_timeout=120).run()
    at.file_uploader[0].set_value(("clip.mp4", (tmp_path / "clip.mp4").read_bytes(), "video/mp4"))
    return at.run(), calls


def buttons(at):
    return [b.label for b in at.button]


def test_a_clip_that_passes_the_setup_check_says_so_and_is_analyzed(tmp_path, monkeypatch):
    at, calls = upload_clip(tmp_path, monkeypatch, fps=60)
    next(b for b in at.button if b.label == "Analyze").click().run()

    assert not at.exception
    assert [s.value for s in at.success if "Setup check passed" in s.value]
    assert not at.warning
    assert len(calls) == 1 and "analysis" in at.session_state
    assert "Analyze anyway" not in buttons(at)


def test_an_analysis_error_after_a_passed_setup_check_does_not_leave_the_passed_banner(tmp_path, monkeypatch):
    at, _ = upload_clip(tmp_path, monkeypatch, fps=60)

    def broken(path, cfg, progress=None):
        raise VideoError(f"Cannot open video: {path}")

    monkeypatch.setattr("strokelab.pipeline.extract_track", broken)
    next(b for b in at.button if b.label == "Analyze").click().run()
    assert [e.value for e in at.error if "Cannot open video: clip.mp4" in e.value]
    at.run()

    assert not at.exception
    assert not at.success, "'Setup check passed' must not stay next to a clip that could not be analyzed"
    assert "analysis" not in at.session_state


def test_an_unexpected_analysis_crash_after_a_passed_setup_check_does_not_leave_the_passed_banner(tmp_path, monkeypatch):
    at, _ = upload_clip(tmp_path, monkeypatch, fps=60)

    def crash(path, cfg, progress=None):
        raise RuntimeError("Cannot open a video writer")

    monkeypatch.setattr("strokelab.pipeline.extract_track", crash)
    next(b for b in at.button if b.label == "Analyze").click().run()
    assert at.exception
    at.run()

    assert not at.success
    assert "analysis" not in at.session_state


def test_an_analysis_error_after_analyze_anyway_keeps_the_failed_check_visible(tmp_path, monkeypatch):
    at, _ = upload_clip(tmp_path, monkeypatch, fps=30)
    next(b for b in at.button if b.label == "Analyze").click().run()

    def broken(path, cfg, progress=None):
        raise VideoError(f"Cannot open video: {path}")

    monkeypatch.setattr("strokelab.pipeline.extract_track", broken)
    next(b for b in at.button if b.label == "Analyze anyway").click().run()
    at.run()

    assert not at.exception
    assert [w.value for w in at.warning if "30.00 fps" in w.value]
    assert "Analyze anyway" in buttons(at)


def test_a_clip_that_fails_the_setup_check_shows_the_fix_and_waits_for_the_user(tmp_path, monkeypatch):
    at, calls = upload_clip(tmp_path, monkeypatch, fps=30)
    next(b for b in at.button if b.label == "Analyze").click().run()

    assert not at.exception
    assert [w.value for w in at.warning if "30.00 fps" in w.value]
    assert [i.value for i in at.info if "Film at 60 fps or more" in i.value]
    assert not at.success
    assert calls == [] and "analysis" not in at.session_state
    assert "Analyze anyway" in buttons(at)
    at.run()
    assert calls == [] and "Analyze anyway" in buttons(at)

    next(b for b in at.button if b.label == "Analyze anyway").click().run()
    assert not at.exception
    assert len(calls) == 1 and "analysis" in at.session_state
    assert [m.value for m in at.metric if m.label == "Shots found"] == ["1"]
    assert [w.value for w in at.warning if "30.00 fps" in w.value], "the failed check must stay visible next to the result"


def test_a_new_clip_or_setting_drops_the_failed_check_and_its_analyze_anyway_button(tmp_path, monkeypatch):
    at, calls = upload_clip(tmp_path, monkeypatch, fps=30)
    next(b for b in at.button if b.label == "Analyze").click().run()
    assert "Analyze anyway" in buttons(at)

    at.radio[0].set_value("left").run()
    assert "Analyze anyway" not in buttons(at) and not at.warning

    at.radio[0].set_value("right").run()
    next(b for b in at.button if b.label == "Analyze").click().run()
    assert "Analyze anyway" in buttons(at)
    at.file_uploader[0].set_value(("other.mp4", b"other clip", "video/mp4")).run()
    assert "Analyze anyway" not in buttons(at) and calls == []
