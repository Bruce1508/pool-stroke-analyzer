from contextlib import contextmanager
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from strokelab import pose
from strokelab.cli import main
from strokelab.config import Config
from strokelab.pipeline import analyze_track
from strokelab.pose import VideoError, cache_path, extract_track
from strokelab.trackio import load_track
from strokelab.synthetic import ShotSpec, make_session, render_video

GOOD = ShotSpec(practice_strokes=2)
BAD = ShotSpec(practice_strokes=3, pause_s=0.0, elbow_drop_pre_px=15, head_lift_px=12, hold_s=0.1)


def test_analyze_from_keypoints_csv_matches_analysis_of_the_track(tmp_path, monkeypatch):
    monkeypatch.setenv("MPLCONFIGDIR", str(tmp_path / "mpl"))
    raw, meta, _ = make_session([GOOD, BAD], fps=240, noise_px=1.5)
    expected = analyze_track(raw, meta, Config())
    csv = tmp_path / "keypoints_raw.csv"
    raw.to_csv(csv, index=False)

    def no_pose(*args, **kwargs):
        raise AssertionError("pose inference must not run")

    monkeypatch.setattr("strokelab.pose.extract_track", no_pose)
    monkeypatch.setattr("strokelab.pipeline.extract_track", no_pose)
    main(["analyze", "--keypoints", str(csv), "--out", str(tmp_path / "out")])

    got = pd.read_csv(tmp_path / "out" / "shots.csv")
    expected.metrics.to_csv(tmp_path / "expected.csv", index=False)
    pd.testing.assert_frame_equal(got, pd.read_csv(tmp_path / "expected.csv"))
    assert len(got) == 2
    assert not (tmp_path / "out" / "overlay.mp4").exists()


def _fake_pose_model(monkeypatch) -> list:
    """Stand in for MediaPipe, which needs libEGL on Linux CI. Returns the list of models built."""
    built = []

    @contextmanager
    def model(cfg):
        built.append(cfg)
        yield lambda rgb, ts: [[SimpleNamespace(x=(k + 1) / 40, y=(ts % 97 + 1) / 100, visibility=0.9) for k in range(33)]]

    monkeypatch.setattr("strokelab.pose._pose_model", model)
    return built


def test_second_run_reads_cache_and_never_builds_the_pose_model(tmp_path, monkeypatch):
    raw, meta, _ = make_session([ShotSpec(practice_strokes=0)], fps=30)
    video = tmp_path / "clip.mp4"
    render_video(raw, meta, str(video))
    built = _fake_pose_model(monkeypatch)
    (tmp_path / "model.task").write_bytes(b"model")
    monkeypatch.setattr("strokelab.pose_mediapipe.ensure_model", lambda name: tmp_path / "model.task")
    cfg, cache = Config(), tmp_path / "cache"

    first, meta1 = extract_track(video, cfg, cache_dir=cache)
    assert len(built) == 1
    assert cache_path(video, cfg, cache).exists()

    second, meta2 = extract_track(video, cfg, cache_dir=cache)
    assert len(built) == 1, "second run built the pose model"
    pd.testing.assert_frame_equal(first, second)
    assert meta1 == meta2
    assert first["elbow_x"].notna().all()


def _fake_models(tmp_path, monkeypatch):
    def ensure(name):
        path = tmp_path / f"pose_landmarker_{name}.task"
        if not path.exists():
            path.write_bytes(name.encode())
        return path

    monkeypatch.setattr("strokelab.pose_mediapipe.ensure_model", ensure)


def test_cache_key_changes_with_clip_model_perturbation_and_pose_settings(tmp_path, monkeypatch):
    _fake_models(tmp_path, monkeypatch)
    a, b = tmp_path / "a.mp4", tmp_path / "b.mp4"
    a.write_bytes(b"clip a")
    b.write_bytes(b"clip b")
    cfg = Config()
    base = cache_path(a, cfg, tmp_path)
    assert base == cache_path(a, Config(), tmp_path)
    assert base.parent.parent == tmp_path and base.name.startswith("base_full_")
    variants = [
        cache_path(b, cfg, tmp_path),
        cache_path(a, cfg, tmp_path, perturbation="crop_l"),
        cache_path(a, Config(model="heavy"), tmp_path),
        cache_path(a, Config(arm="left"), tmp_path),
        cache_path(a, Config(max_width=1280), tmp_path),
        cache_path(a, Config(num_poses=1), tmp_path),
    ]
    assert len({base, *variants}) == 1 + len(variants)
    assert cache_path(a, Config(min_visibility=0.9), tmp_path) == base, "analysis settings must not miss the cache"
    (tmp_path / "pose_landmarker_full.task").write_bytes(b"re-downloaded full model")
    assert cache_path(a, cfg, tmp_path) != base, "a different model file must miss the cache"


def _corrupt(df: pd.DataFrame, how: str) -> pd.DataFrame:
    df = df.copy()
    if how == "missing":
        return df.drop(columns=["elbow_x"])
    if how == "text":
        df["elbow_y"] = df["elbow_y"].astype(object)
        df.loc[5, "elbow_y"] = "abc"
    elif how == "inf":
        df.loc[5, "wrist_x"] = np.inf
    elif how == "nan_vis":
        df.loc[5, "elbow_vis"] = np.nan
    elif how == "frames":
        df = df.drop(index=5)
    elif how == "uneven_t":
        df.loc[5:, "t"] += 0.5
    elif how == "decreasing_t":
        df["t"] = df["t"].to_numpy()[::-1]
    elif how == "constant_t":
        df["t"] = 1.0
    return df


@pytest.mark.parametrize("how, message", [
    ("missing", "missing columns: elbow_x"),
    ("text", "non-numeric values in: elbow_y"),
    ("inf", "infinite values in: wrist_x"),
    ("nan_vis", "empty values in: elbow_vis"),
    ("frames", "frame must count 0, 1, 2"),
    ("uneven_t", "t must be evenly spaced"),
    ("decreasing_t", "t must be evenly spaced and increasing"),
    ("constant_t", "t must be evenly spaced and increasing"),
])
def test_invalid_keypoints_csv_raises_a_clear_error(tmp_path, how, message):
    raw, _, _ = make_session([GOOD], fps=120)
    csv = tmp_path / "k.csv"
    _corrupt(raw, how).to_csv(csv, index=False)
    with pytest.raises(VideoError, match=message):
        load_track(csv)


def test_missing_keypoints_are_allowed_and_fps_comes_from_t(tmp_path):
    raw, _, _ = make_session([GOOD], fps=240)
    raw.loc[10:20, ["elbow_x", "elbow_y"]] = np.nan
    csv = tmp_path / "k.csv"
    raw.to_csv(csv, index=False)
    df, fps = load_track(csv)
    assert fps == 240.0
    assert df["elbow_x"].isna().sum() == 11


@pytest.mark.parametrize("fps", [240.0, 59.95928062436376, 30000 / 1001])
def test_fps_from_t_is_exact_for_tracks_written_by_extract_track(tmp_path, fps):
    n = 600
    raw, _, _ = make_session([GOOD], fps=120)
    raw = raw.iloc[:n].copy()
    raw["t"] = np.arange(n) / fps
    csv = tmp_path / "k.csv"
    raw.to_csv(csv, index=False)
    assert load_track(csv)[1] == fps


def _pose_fixture(tmp_path, monkeypatch):
    raw, meta, _ = make_session([ShotSpec(practice_strokes=0)], fps=30)
    video = tmp_path / "clip.mp4"
    render_video(raw, meta, str(video))
    built = _fake_pose_model(monkeypatch)
    _fake_models(tmp_path, monkeypatch)
    return video, built


def test_bad_cache_entry_is_recomputed_and_replaced(tmp_path, monkeypatch):
    video, built = _pose_fixture(tmp_path, monkeypatch)
    cfg, cache = Config(), tmp_path / "cache"
    entry = cache_path(video, cfg, cache)
    entry.parent.mkdir(parents=True)
    entry.write_text("frame,t\n0,0\n")
    with pytest.warns(UserWarning, match="Ignoring bad keypoint cache"):
        raw, _ = extract_track(video, cfg, cache_dir=cache)
    assert len(built) == 1
    pd.testing.assert_frame_equal(load_track(entry)[0], raw)


def test_unwritable_cache_keeps_the_analysis(tmp_path, monkeypatch):
    video, built = _pose_fixture(tmp_path, monkeypatch)
    blocker = tmp_path / "cache"
    blocker.write_text("not a directory")
    with pytest.warns(UserWarning, match="Could not write keypoint cache"):
        raw, meta = extract_track(video, Config(), cache_dir=blocker)
    assert len(raw) == meta.n_frames > 0
    assert not list(tmp_path.glob("**/*.part"))


def test_failed_cache_replace_leaves_no_temp_file(tmp_path, monkeypatch):
    video, _ = _pose_fixture(tmp_path, monkeypatch)

    def fail(src, dst):
        raise OSError("disk full")

    monkeypatch.setattr("strokelab.trackio.os.replace", fail)
    with pytest.warns(UserWarning, match="Could not write keypoint cache"):
        extract_track(video, Config(), cache_dir=tmp_path / "cache")
    assert (tmp_path / "cache").exists()
    assert not list((tmp_path / "cache").glob("**/*.part"))


def test_one_frame_track_is_not_cached(tmp_path, recwarn):
    from strokelab.trackio import write_track

    raw, _, _ = make_session([GOOD], fps=120)
    target = tmp_path / "c" / "x.csv"
    write_track(raw.iloc[:1], target)
    assert not target.exists() and not recwarn.list


def test_interrupted_cache_write_leaves_no_temp_file(tmp_path, monkeypatch):
    from strokelab.trackio import write_track

    raw, _, _ = make_session([GOOD], fps=120)

    def boom(self, *args, **kwargs):
        raise KeyboardInterrupt

    monkeypatch.setattr(pd.DataFrame, "to_csv", boom)
    with pytest.raises(KeyboardInterrupt):
        write_track(raw, tmp_path / "c" / "x.csv")
    assert (tmp_path / "c").exists() and not list((tmp_path / "c").iterdir())


def test_mediapipe_cache_key_covers_the_backend_module_and_the_model_file(tmp_path, monkeypatch):
    from strokelab import pose_mediapipe

    _fake_models(tmp_path, monkeypatch)
    s = pose_mediapipe.settings(Config())
    assert s["confidence"] == pose_mediapipe.POSE_CONFIDENCE == 0.5
    assert s["model_file"] == pose._file_sha256(tmp_path / "pose_landmarker_full.task")
    assert s["mediapipe_code"] == pose._file_sha256(pose_mediapipe.__file__)


def test_every_float_column_survives_a_csv_round_trip_exactly(tmp_path):
    raw, _, _ = make_session([GOOD], fps=60, noise_px=0.7)
    csv = tmp_path / "k.csv"
    raw.to_csv(csv, index=False)
    df, _ = load_track(csv)
    pd.testing.assert_frame_equal(df[list(raw.columns)], raw, check_exact=True)
