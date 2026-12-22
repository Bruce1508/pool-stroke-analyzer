import json
import os
import tempfile

import pandas as pd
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
    assert shown["Elbow drop before contact (% L)"] == f"{a.metrics['elbow_drop_pre_contact_pct'].median():.2f}"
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


def outcome_radio(at):
    """The hit or miss choice beside the selected shot's chart."""
    return next(r for r in at.radio if r.label.startswith("Outcome of shot"))


def buttons(at):
    return [b.label for b in at.button]


def test_a_clip_that_passes_the_setup_check_says_so_and_is_analyzed(tmp_path, monkeypatch):
    at, calls = upload_clip(tmp_path, monkeypatch, fps=60)
    next(b for b in at.button if b.label == "Analyze").click().run()

    assert not at.exception
    assert [s.value for s in at.success if "Setup checks passed" in s.value]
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


# Handoff 04: a result belongs to the exact upload, arm and model it was analyzed with.
@pytest.mark.parametrize("change", ["arm", "model", "cleared", "same name, other bytes"])
def test_changing_the_input_after_analysis_drops_the_result_and_its_save_button(tmp_path, monkeypatch, change):
    at, _ = upload_clip(tmp_path, monkeypatch, fps=60)
    next(b for b in at.button if b.label == "Analyze").click().run()
    assert "Save session" in buttons(at) and at.metric

    if change == "arm":
        at.radio[0].set_value("left")
    elif change == "model":
        at.selectbox(key="model").set_value("lite")
    elif change == "cleared":
        at.file_uploader[0].set_value(None)
    else:
        at.file_uploader[0].set_value(("clip.mp4", (tmp_path / "clip.mp4").read_bytes() + b"\0", "video/mp4"))
    at.run()

    assert not at.exception
    assert "Save session" not in buttons(at)
    assert not [m for m in at.metric if m.label == "Shots found"]
    assert "analysis" not in at.session_state and "overlay" not in at.session_state
    assert not at.success


# Handoff 05: passing the camera checks says nothing about whether the numbers are valid.
def test_a_passed_setup_check_says_the_measurements_are_experimental_and_shows_no_placeholder_flags(tmp_path, monkeypatch):
    at, _ = upload_clip(tmp_path, monkeypatch, fps=60)
    next(b for b in at.button if b.label == "Analyze").click().run()

    assert [s.value for s in at.success] == ["Setup checks passed. Measurements are experimental."]
    columns = list(at.dataframe[0].value.columns) if at.dataframe else []
    assert "Flags" not in columns
    assert "Measurement notes" in columns


def test_a_hidden_metric_says_why_it_was_not_measured(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("MPLCONFIGDIR", str(tmp_path / "mpl"))
    raw, meta, _ = make_session([ShotSpec()], fps=240, noise_px=5.0)
    a = analyze_track(raw, meta, Config())
    assert a.metrics["not_measured"].iloc[0]
    at = AppTest.from_file(APP, default_timeout=60)
    at.session_state["analysis"] = a
    at.session_state["overlay"] = b"overlay"
    at.session_state["video_name"] = "noisy.mp4"
    at.run()
    assert not at.exception
    assert "local jitter" in at.dataframe[0].value["Measurement notes"].iloc[0]


# Handoff 10: one well-sampled metric must not hide a sparse one.
def test_what_matters_counts_each_metric_on_its_own(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    raw, meta, _ = make_session([ShotSpec(), ShotSpec(elbow_drop_pre_px=15)], fps=120)
    m = analyze_track(raw, meta, Config()).metrics
    many = pd.concat([m] * 30, ignore_index=True)
    many.loc[2:, "head_lift_pct"] = float("nan")
    many.loc[40:, "finish_hold_ms"] = float("nan")
    save_session("strokes.db", many, "synthetic.mp4", meta.fps, "right", ["hit", "miss"] * 30)
    at = AppTest.from_file(APP, default_timeout=60).run()

    assert not at.exception
    table = at.dataframe[0].value.set_index("metric")
    assert table.loc["pause_ms", ["n_hit", "n_miss"]].tolist() == [30, 30]
    assert table.loc["pause_ms", "sample"] == "30 or more per group"
    assert table.loc["finish_hold_ms", ["n_hit", "n_miss"]].tolist() == [20, 20]
    assert table.loc["finish_hold_ms", "sample"] == "fewer than 30 per group: a hint"
    assert table.loc["head_lift_pct", ["n_hit", "n_miss"]].tolist() == [1, 1]
    assert table.loc["head_lift_pct", "sample"] == "too few to compare"
    sparse = int((table[["n_hit", "n_miss"]].min(axis=1) < 30).sum())
    assert sparse >= 2
    assert [w.value for w in at.warning if w.value.startswith(f"{sparse} of {len(table)} metrics have fewer than 30")]


def test_a_result_from_analyze_anyway_is_dropped_when_the_input_changes(tmp_path, monkeypatch):
    at, _ = upload_clip(tmp_path, monkeypatch, fps=30)
    next(b for b in at.button if b.label == "Analyze").click().run()
    next(b for b in at.button if b.label == "Analyze anyway").click().run()
    assert "Save session" in buttons(at)

    at.radio[0].set_value("left").run()
    assert not at.exception
    assert "Save session" not in buttons(at) and "Analyze anyway" not in buttons(at)
    assert "analysis" not in at.session_state


def test_a_session_is_saved_once_and_a_new_analysis_can_be_saved_again(tmp_path, monkeypatch):
    from strokelab.store import load_shots

    at, _ = upload_clip(tmp_path, monkeypatch, fps=60)
    next(b for b in at.button if b.label == "Analyze").click().run()
    next(b for b in at.button if b.label == "Save session").click().run()
    assert not at.exception
    assert "Save session" not in buttons(at)
    assert [s.value for s in at.success if s.value.startswith("Saved as session 1.")]
    at.run()
    assert len(load_shots("strokes.db")) == 1
    assert outcome_radio(at).disabled, "outcomes changed after saving would be silently dropped"


    at.radio[0].set_value("left").run()
    next(b for b in at.button if b.label == "Analyze").click().run()
    next(b for b in at.button if b.label == "Save session").click().run()
    shots = load_shots("strokes.db")
    assert len(shots) == 2 and shots["created_at"].nunique() == 2


def test_a_saved_session_shows_the_outcomes_it_saved(tmp_path, monkeypatch):
    at, _ = upload_clip(tmp_path, monkeypatch, fps=60)
    next(b for b in at.button if b.label == "Analyze").click().run()
    at.session_state["saved"] = (7, ["hit"])
    at.run()
    assert not at.exception
    assert at.dataframe[0].value["Outcome"].tolist() == ["hit"]
    assert [s.value for s in at.success if s.value.startswith("Saved as session 7.")]


# Handoff 10: setup beside the upload, labels beside the shot, plain names for every metric.
def test_setup_sits_with_the_upload_and_outcome_sits_beside_the_shot(tmp_path, monkeypatch):
    at, _ = upload_clip(tmp_path, monkeypatch, fps=60)
    assert not at.sidebar.radio and not at.sidebar.selectbox
    assert at.radio[0].label == "Stroking arm" and at.selectbox(key="model").value == "full"
    next(b for b in at.button if b.label == "Analyze").click().run()
    assert list(at.dataframe[0].value.columns[:2]) == ["Shot", "Outcome"]


def test_history_and_what_matters_use_plain_metric_names(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    raw, meta, _ = make_session([ShotSpec(), ShotSpec(elbow_drop_pre_px=15)], fps=120)
    a = analyze_track(raw, meta, Config())
    save_session("strokes.db", a.metrics, "synthetic.mp4", meta.fps, "right", ["hit", "miss"])
    at = AppTest.from_file(APP, default_timeout=60).run()
    assert not at.exception
    assert at.selectbox(key="hist_metric").format_func("tempo_ratio") == "Back/forward time"
    table = at.dataframe[0].value
    assert set(table["measure"]) >= {"Pause at the back (ms)", "Head lift (% L)"}
    assert not table["measure"].isna().any()
    shown = json.loads(at.dataframe[0].proto.columns)
    assert shown["metric"] == {"hidden": True}
    assert {shown[c]["label"] for c in ("n_hit", "n_miss", "p_value")} == {"Hits measured", "Misses measured", "p"}


def test_a_shot_is_labelled_beside_its_chart_and_saved_with_that_label(tmp_path, monkeypatch):
    from strokelab.store import load_shots

    at, _ = upload_clip(tmp_path, monkeypatch, fps=60)
    next(b for b in at.button if b.label == "Analyze").click().run()
    shot = at.selectbox(key="shot").value
    radio = outcome_radio(at)
    assert radio.label == f"Outcome of shot {shot}" and radio.value == "unlabeled"
    radio.set_value("hit").run()
    assert at.dataframe[0].value["Outcome"].tolist() == ["hit"]
    next(b for b in at.button if b.label == "Save session").click().run()
    assert not at.exception
    assert load_shots("strokes.db")["outcome"].tolist() == ["hit"]

    at.radio[0].set_value("left").run()
    assert "outcomes" not in at.session_state, "a new input starts unlabeled"


def test_labels_of_every_shot_survive_switching_shots_and_are_all_saved(tmp_path, monkeypatch):
    from strokelab.store import load_shots

    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("MPLCONFIGDIR", str(tmp_path / "mpl"))
    raw, meta, _ = make_session([ShotSpec(), ShotSpec(elbow_drop_pre_px=15)], fps=120)
    a = analyze_track(raw, meta, Config())
    first, second = list(a.metrics["shot"])
    at = AppTest.from_file(APP, default_timeout=60)
    at.session_state["analysis"] = a
    at.session_state["overlay"] = b"overlay"
    at.session_state["video_name"] = "two.mp4"
    at.run()
    outcome_radio(at).set_value("hit").run()
    at.selectbox(key="shot").set_value(second).run()
    outcome_radio(at).set_value("miss").run()
    at.run()
    assert at.dataframe[0].value["Outcome"].tolist() == ["hit", "miss"]
    at.selectbox(key="shot").set_value(first).run()
    assert outcome_radio(at).value == "hit"
    next(b for b in at.button if b.label == "Save session").click().run()
    assert not at.exception
    assert load_shots("strokes.db")["outcome"].tolist() == ["hit", "miss"]
    assert outcome_radio(at).value == "hit" and outcome_radio(at).disabled


def test_analyzing_the_same_input_again_starts_every_shot_unlabeled(tmp_path, monkeypatch):
    at, _ = upload_clip(tmp_path, monkeypatch, fps=60)
    next(b for b in at.button if b.label == "Analyze").click().run()
    outcome_radio(at).set_value("hit").run()
    assert at.dataframe[0].value["Outcome"].tolist() == ["hit"]
    old_key = outcome_radio(at).key
    next(b for b in at.button if b.label == "Analyze").click().run()
    assert not at.exception
    assert outcome_radio(at).key != old_key, "a reused widget key keeps the old choice in the browser"
    assert at.dataframe[0].value["Outcome"].tolist() == ["unlabeled"]
    assert outcome_radio(at).value == "unlabeled"
