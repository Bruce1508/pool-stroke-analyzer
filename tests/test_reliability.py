import json
import re
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from strokelab import perturb
from strokelab.cli import main
from strokelab.config import Config
from strokelab.pose import landmark_indices
from strokelab.reliability import (
    CONTACT_MAX_FRAMES, CONTACT_MAX_MS, THRESHOLDS, Run, compare, crop_skip_reason, match, run_clip,
)
from strokelab.synthetic import ShotSpec, make_session, render_video

ROOT = Path(__file__).resolve().parent.parent


def test_thresholds_equal_the_table_in_reliability_md():
    text = (ROOT / "docs" / "RELIABILITY.md").read_text()
    table = text.split("## Pass thresholds")[1].split("##")[0]
    doc = {}
    for line in table.splitlines():
        m = re.match(r"\| (.+?) \| (\d+(?:\.\d+)?)(?: ?(?:frames and (\d+) ms|ms|deg|% L))? \|", line)
        if m:
            for name in re.findall(r"`(\w+)`", m.group(1)):
                doc[name] = float(m.group(2))
            if m.group(3):
                doc["contact_frames"], doc["contact_ms"] = float(m.group(2)), float(m.group(3))
    assert doc.pop("contact_frames") == CONTACT_MAX_FRAMES and doc.pop("contact_ms") == CONTACT_MAX_MS
    assert doc == THRESHOLDS


def test_match_pairs_by_nearest_contact_time_and_reports_the_rest():
    pairs, vanished, appeared = match([1.0, 5.0, 9.0], [1.1, 9.4, 12.0], 0.25)
    assert pairs == [(0, 0)] and vanished == [1, 2] and appeared == [1, 2]
    pairs, vanished, appeared = match([1.0, 5.0], [5.2, 0.9], 0.25)
    assert pairs == [(0, 1), (1, 0)] and not vanished and not appeared


def metrics_frame(contacts, **overrides) -> pd.DataFrame:
    n = len(contacts)
    cols = {name: np.zeros(n) for name in THRESHOLDS}
    cols.update({k: np.asarray(v, float) for k, v in overrides.items()})
    return pd.DataFrame({"contact_frame": contacts, **cols})


def runs_of(*specs, fps=240.0) -> dict:
    return {pid: Run(pid, off, fps, frame) for pid, off, frame in specs}


def test_identical_runs_pass_and_skip3_offset_is_added_back():
    runs = runs_of(("base", 0, metrics_frame([100, 900])), ("skip3", 3, metrics_frame([97, 897])))
    r = compare(runs, Config())
    assert r["verdict"] == "PASS" and r["shot_count_ok"]
    assert r["metrics"]["contact_time"]["worst_spread"] == {"frames": 0.0, "ms": 0.0}


@pytest.mark.parametrize("metric", sorted(THRESHOLDS))
def test_spread_at_threshold_passes_and_just_over_fails(metric):
    t = THRESHOLDS[metric]
    at = compare(runs_of(("base", 0, metrics_frame([100])), ("up2", 0, metrics_frame([100], **{metric: [t]}))), Config())
    over = compare(runs_of(("base", 0, metrics_frame([100])), ("up2", 0, metrics_frame([100], **{metric: [t + 0.01]}))), Config())
    assert at["metrics"][metric]["status"] == "pass" and at["verdict"] == "PASS"
    assert over["metrics"][metric]["status"] == "fail" and over["verdict"] == "FAIL"
    assert over["metrics"][metric]["worst_spread"] == pytest.approx(t + 0.01) and over["metrics"][metric]["worst_shot"] == 1


@pytest.mark.parametrize("fps, frames, status", [(240.0, 2, "pass"), (240.0, 3, "fail"), (120.0, 1, "pass"), (120.0, 2, "fail"), (59.96, 1, "pass"), (59.96, 2, "fail"), (99.9, 2, "fail"), (100.0, 1, "pass"), (100.0, 2, "fail"), (60.0, 0, "pass"), (60.0, 1, "pass"), (60.0, 2, "fail")])
def test_contact_time_limit_is_frames_and_ms_from_100_fps_and_one_frame_below(fps, frames, status):
    runs = runs_of(("base", 0, metrics_frame([100])), ("up2", 0, metrics_frame([100 + frames])), fps=fps)
    assert compare(runs, Config())["metrics"]["contact_time"]["status"] == status


def test_nan_in_some_runs_fails_and_nan_in_all_runs_is_not_measured():
    some = compare(runs_of(("base", 0, metrics_frame([100])), ("up2", 0, metrics_frame([100], head_lift_pct=[np.nan]))), Config())
    assert some["metrics"]["head_lift_pct"]["status"] == "fail" and some["verdict"] == "FAIL"
    none = compare(runs_of(("base", 0, metrics_frame([100], head_lift_pct=[np.nan])), ("up2", 0, metrics_frame([100], head_lift_pct=[np.nan]))), Config())
    assert none["metrics"]["head_lift_pct"]["status"] == "not_measured" and none["verdict"] == "INCOMPLETE"


def test_a_vanished_shot_fails_the_clip_and_is_listed():
    runs = runs_of(("base", 0, metrics_frame([100, 900])), ("crop_l", 0, metrics_frame([100])))
    r = compare(runs, Config())
    assert r["verdict"] == "FAIL" and not r["shot_count_ok"]
    assert r["shot_counts"] == {"base": 2, "crop_l": 1}
    assert r["unmatched_shots"] == [{"perturbation": "crop_l", "shot_time_s": 3.75, "what": "vanished"}]


def test_a_clip_with_no_shots_fails():
    assert compare(runs_of(("base", 0, metrics_frame([])), ("up2", 0, metrics_frame([]))), Config())["verdict"] == "FAIL"


FPS = 120.0


@pytest.fixture
def synthetic_clip(tmp_path, monkeypatch):
    raw, meta, _ = make_session([ShotSpec(practice_strokes=1)], fps=FPS, noise_px=0.0)
    video = tmp_path / "synthetic.mp4"
    render_video(raw, meta, str(video))
    seen = {}
    real_apply = perturb.apply

    def apply(pid, frame, max_width):
        out, box = real_apply(pid, frame, max_width)
        seen.update(pid=pid, box=box)
        return out, box

    @contextmanager
    def model(cfg):
        idx = landmark_indices(cfg.arm)

        def detect(rgb, ts):
            i = round(ts * FPS / 1000) + perturb.skipped_frames(seen["pid"])
            x0, y0, x1, y1 = seen["box"]
            lms = [SimpleNamespace(x=0.0, y=0.0, visibility=0.0) for _ in range(33)]
            for name, k in idx.items():
                row = raw.iloc[i]
                lms[k] = SimpleNamespace(
                    x=(row[f"{name}_x"] - x0) / (x1 - x0), y=(row[f"{name}_y"] - y0) / (y1 - y0), visibility=row[f"{name}_vis"]
                )
            return [lms]

        yield detect

    (tmp_path / "model.task").write_bytes(b"model")
    monkeypatch.setattr("strokelab.pose.perturb.apply", apply)
    monkeypatch.setattr("strokelab.pose._pose_model", model)
    monkeypatch.setattr("strokelab.pose_mediapipe.ensure_model", lambda name: tmp_path / "model.task")
    return video


def test_run_clip_on_the_rendered_synthetic_video_with_three_perturbations(synthetic_clip, tmp_path):
    r = run_clip(synthetic_clip, Config(), tmp_path / "cache", perturbations=("base", "bright_p", "down50", "skip3"))
    assert r["verdict"] == "PASS", json.dumps(r["metrics"], indent=1)
    assert r["shot_counts"] == {"base": 1, "bright_p": 1, "down50": 1, "skip3": 1}
    assert r["perturbations"]["skip3"]["frame_offset"] == 3
    assert r["perturbations"]["base"]["cached"] is False and r["perturbations"]["base"]["pose_s_per_video_s"] > 0
    assert set(r["metrics"]) == {"contact_time", *THRESHOLDS}
    assert r["fps"] == FPS and r["clip"] == "synthetic" and len(r["clip_sha256"]) == 16
    json.dumps(r, allow_nan=False)
    again = run_clip(synthetic_clip, Config(), tmp_path / "cache", perturbations=("base", "bright_p"))
    assert again["perturbations"]["base"]["cached"] is True and again["perturbations"]["base"]["pose_s_per_video_s"] is None


def test_crops_that_keep_the_player_in_frame_run(synthetic_clip, tmp_path):
    r = run_clip(synthetic_clip, Config(), tmp_path / "cache", perturbations=("base", "crop_l", "crop_r", "crop_t"))
    assert {p: v["status"] for p, v in r["perturbations"].items()} == {p: "run" for p in ("base", "crop_l", "crop_r", "crop_t")}
    assert r["verdict"] == "PASS"


@pytest.mark.parametrize("pid, axis, shift", [("crop_l", "x", -400), ("crop_r", "x", 400), ("crop_t", "y", -300)])
def test_a_crop_that_would_cut_the_player_is_skipped_with_a_reason(pid, axis, shift):
    raw, meta, _ = make_session([ShotSpec(practice_strokes=0)], fps=FPS, noise_px=0.0)
    assert crop_skip_reason(pid, raw, meta.width, meta.height, Config()) is None
    for p in ("nose", "ear", "shoulder", "elbow", "wrist", "hip", "bridge_wrist"):
        raw[f"{p}_{axis}"] += shift
    assert "cropped edge" in crop_skip_reason(pid, raw, meta.width, meta.height, Config())
    assert crop_skip_reason("bright_p", raw, meta.width, meta.height, Config()) is None


def test_cli_writes_numbers_only_reports_and_exit_code_follows_the_verdict(synthetic_clip, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    main(["reliability", str(synthetic_clip), "--out", str(tmp_path / "rep"), "--cache", str(tmp_path / "cache")])
    data = json.loads((tmp_path / "rep" / "synthetic.json").read_text())
    md = (tmp_path / "rep" / "synthetic.md").read_text()
    assert data["verdict"] == "PASS" and "Verdict: PASS" in md and str(tmp_path) not in md + json.dumps(data)
    assert not any(k.endswith(("_x", "_y")) for k in data)


def test_jitter_is_near_zero_without_noise_and_grows_with_it():
    from strokelab.pipeline import analyze_track
    from strokelab.reliability import jitter

    out = {}
    for noise in (0.0, 8.0):
        raw, meta, _ = make_session([ShotSpec(practice_strokes=1)], fps=FPS, noise_px=noise)
        out[noise] = jitter(analyze_track(raw, meta, Config()))
    assert out[0.0]["frames"] > 0 and out[0.0]["ok"] is True
    assert out[0.0]["elbow_pct"] < 0.2 and out[0.0]["wrist_pct"] < 0.2
    assert out[8.0]["elbow_pct"] > 5 * max(out[0.0]["elbow_pct"], 0.05) and out[8.0]["ok"] is False


def test_worst_shot_is_the_base_shot_number_even_when_earlier_shots_are_skipped():
    nan = np.nan
    runs = runs_of(
        ("base", 0, metrics_frame([100, 900], head_lift_pct=[nan, 0.0])),
        ("up2", 0, metrics_frame([100, 900], head_lift_pct=[nan, 5.0])),
    )
    assert compare(runs, Config())["metrics"]["head_lift_pct"]["worst_shot"] == 2


def test_jitter_ignores_frames_of_every_detected_stroke():
    from strokelab.pipeline import analyze_track
    from strokelab.reliability import jitter
    from strokelab.segment import find_strokes

    raw, meta, _ = make_session([ShotSpec(practice_strokes=2)], fps=FPS, noise_px=0.0)
    a = analyze_track(raw, meta, Config())
    expected = a.kin.down.copy()
    for st in find_strokes(a.kin, a.cfg):
        expected[st.backswing_start : st.hold_end + 1] = False
    assert jitter(a)["frames"] == int(expected.sum())


def test_corrupt_cache_entry_is_not_reported_as_cached(synthetic_clip, tmp_path):
    from strokelab.pose import cache_path

    run_clip(synthetic_clip, Config(), tmp_path / "cache", perturbations=("base",))
    cache_path(synthetic_clip, Config(), tmp_path / "cache").write_text("not a track")
    with pytest.warns(UserWarning, match="bad keypoint cache"):
        r = run_clip(synthetic_clip, Config(), tmp_path / "cache", perturbations=("base",))
    assert r["perturbations"]["base"]["cached"] is False


def test_a_missing_clip_is_a_controlled_error(tmp_path):
    from strokelab.pose import VideoError

    with pytest.raises(VideoError, match="Cannot open video"):
        run_clip(tmp_path / "nope.mp4", Config(), tmp_path / "cache")


def test_cli_exits_1_on_a_failing_verdict_and_reports_every_clip_in_a_folder(synthetic_clip, tmp_path, monkeypatch):
    import shutil

    folder = tmp_path / "clips"
    folder.mkdir()
    shutil.copy(synthetic_clip, folder / "a.mp4")
    shutil.copy(synthetic_clip, folder / "b.mp4")
    (folder / "._a.mp4").write_bytes(b"apple double")
    (folder / "notes.txt").write_text("x")
    real = run_clip
    monkeypatch.setattr(
        "strokelab.reliability.run_clip",
        lambda clip, *a, **k: {**real(clip, *a, **{**k, "perturbations": ("base", "bright_p")}), **({"verdict": "FAIL"} if clip.stem == "b" else {})},
    )
    with pytest.raises(SystemExit) as e:
        main(["reliability", str(folder), "--out", str(tmp_path / "rep"), "--cache", str(tmp_path / "cache")])
    assert e.value.code == 1
    assert sorted(p.name for p in (tmp_path / "rep").glob("*.json")) == ["a.json", "b.json"]
    assert json.loads((tmp_path / "rep" / "b.json").read_text())["verdict"] == "FAIL"


def test_cli_rejects_an_empty_folder_and_clips_that_share_a_stem(tmp_path):
    (tmp_path / "empty").mkdir()
    with pytest.raises(SystemExit, match="No video files"):
        main(["reliability", str(tmp_path / "empty")])
    (tmp_path / "two").mkdir()
    for name in ("c.mp4", "c.mov"):
        (tmp_path / "two" / name).write_bytes(b"x")
    with pytest.raises(SystemExit, match="share a name"):
        main(["reliability", str(tmp_path / "two")])


def test_a_perturbation_that_loses_the_arm_fails_the_clip_but_still_gives_a_report(synthetic_clip, tmp_path, monkeypatch):
    from strokelab import reliability
    from strokelab.pose import VideoError
    from strokelab.reliability_report import to_markdown

    real = reliability.analyze_track

    def analyze(raw, meta, cfg):
        if meta.frame_offset == 3:
            raise VideoError("Shoulder and elbow were never detected.")
        return real(raw, meta, cfg)

    monkeypatch.setattr(reliability, "analyze_track", analyze)
    r = run_clip(synthetic_clip, Config(), tmp_path / "cache", perturbations=("base", "bright_p", "skip3"))
    assert r["verdict"] == "FAIL" and r["perturbations"]["skip3"]["status"] == "failed"
    assert r["shot_counts"]["skip3"] == 0 and r["unmatched_shots"][0]["perturbation"] == "skip3"
    assert "failed: Shoulder and elbow" in to_markdown(r)
    with pytest.raises(VideoError):
        monkeypatch.setattr(reliability, "analyze_track", lambda *a: (_ for _ in ()).throw(VideoError("base lost")))
        run_clip(synthetic_clip, Config(), tmp_path / "cache2", perturbations=("base",))


def test_every_metric_reports_how_many_shots_were_measured_out_of_the_total():
    from strokelab.reliability_report import to_markdown

    nan = np.nan
    runs = runs_of(
        ("base", 0, metrics_frame([100, 900], head_lift_pct=[nan, 0.0])),
        ("up2", 0, metrics_frame([100, 900], head_lift_pct=[nan, 1.0])),
    )
    m = compare(runs, Config())["metrics"]
    assert (m["head_lift_pct"]["shots_measured"], m["head_lift_pct"]["shots_total"]) == (1, 2)
    assert (m["pause_ms"]["shots_measured"], m["pause_ms"]["shots_total"]) == (2, 2)
    assert (m["contact_time"]["shots_measured"], m["contact_time"]["shots_total"]) == (2, 2)
    hidden_everywhere = runs_of(
        ("base", 0, metrics_frame([100], head_lift_pct=[nan])), ("up2", 0, metrics_frame([100], head_lift_pct=[nan]))
    )
    nm = compare(hidden_everywhere, Config())["metrics"]["head_lift_pct"]
    assert nm["status"] == "not_measured" and (nm["shots_measured"], nm["shots_total"]) == (0, 1)
    report = {
        "clip": "c", "verdict": "PASS", "fps": 240.0, "video_s": 1.0, "clip_sha256": "x" * 16,
        "settings": {"arm": "right", "model": "full", "max_width": 960, "filter": "savgol"}, "metrics": m, "perturbations": {},
        "unmatched_shots": [], "jitter": {"elbow_pct": 0.5, "wrist_pct": 0.5, "frames": 10, "target_pct": 1.5, "ok": True},
    }
    assert "| 1/2 |" in to_markdown(report)
    assert "backend mediapipe" in to_markdown(report)
    report["settings"]["backend"] = "rtmpose"
    assert "backend rtmpose" in to_markdown(report)


def test_report_prints_the_contact_limit_at_60_fps_where_it_has_no_ms():
    from strokelab.reliability_report import _fmt
    runs = runs_of(("base", 0, metrics_frame([100])), ("up2", 0, metrics_frame([101])), fps=60.0)
    threshold = compare(runs, Config())["metrics"]["contact_time"]["threshold"]
    assert threshold == {"frames": 1, "ms": None} and _fmt(threshold) == "1 fr"


@pytest.mark.parametrize("metric", ["backswing_ms", "forward_ms"])
@pytest.mark.parametrize("fps, frames, status", [(59.96, 2, "pass"), (59.96, 3, "fail"), (79.9, 2, "pass"), (79.9, 3, "fail"), (99.9, 2, "pass"), (100.0, 2, "pass"), (100.0, 3, "fail"), (240.0, 2, "pass"), (240.0, 7, "fail")])
def test_duration_limit_is_25_ms_or_two_frames_whichever_is_larger(metric, fps, frames, status):
    ms = frames * 1000.0 / fps
    runs = runs_of(("base", 0, metrics_frame([100])), ("up2", 0, metrics_frame([100], **{metric: [ms]})), fps=fps)
    assert compare(runs, Config())["metrics"][metric]["status"] == status


def test_pause_limit_does_not_change_below_100_fps():
    runs = runs_of(("base", 0, metrics_frame([100])), ("up2", 0, metrics_frame([100], pause_ms=[40.01])), fps=59.96)
    assert compare(runs, Config())["metrics"]["pause_ms"]["status"] == "fail"


def test_two_frame_duration_spread_computed_as_metrics_does_still_passes_at_59_96_fps():
    ms = 1000.0 / 59.96
    spread = 57 * ms - 55 * ms
    runs = runs_of(("base", 0, metrics_frame([100], backswing_ms=[55 * ms])), ("up2", 0, metrics_frame([100], backswing_ms=[57 * ms])), fps=59.96)
    m = compare(runs, Config())["metrics"]["backswing_ms"]
    assert m["status"] == "pass" and m["threshold"] == pytest.approx(2 * ms) and m["worst_spread"] == pytest.approx(spread)
