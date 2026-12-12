"""RTMPose backend (B1-8, D33). Every test except the last two runs without rtmlib, like CI."""

import sys
from pathlib import Path
from urllib.error import URLError

import numpy as np
import pytest

from strokelab import pose, pose_rtmpose
from strokelab.cli import main
from strokelab.config import Config
from strokelab.pose import cache_path, extract_track, landmark_indices
from strokelab.synthetic import ShotSpec, make_session, render_video
from strokelab.trackio import TRACK_COLUMNS

# COCO-17 keypoint order, from the COCO keypoint spec. Sides are the person's own, as in MediaPipe.
COCO = {"nose": 0, "ear": (3, 4), "shoulder": (5, 6), "elbow": (7, 8), "wrist": (9, 10), "hip": (11, 12)}


def coco_index(name: str, arm: str) -> int:
    if name == "nose":
        return COCO["nose"]
    stroke, bridge = (1, 0) if arm == "right" else (0, 1)
    if name == "bridge_wrist":
        return COCO["wrist"][bridge]
    return COCO[name][stroke]


def coco_pose(rng: np.random.Generator, w: float, h: float) -> tuple[np.ndarray, np.ndarray]:
    kps = np.column_stack([rng.uniform(0, w, 17), rng.uniform(0, h, 17)])
    scores = rng.uniform(0.0, 1.0, 17)
    return kps, scores


@pytest.mark.parametrize("arm", ["right", "left"])
def test_coco_points_land_on_the_mediapipe_indices_the_track_reads(arm):
    kps, scores = coco_pose(np.random.default_rng(1), 640.0, 360.0)
    lms = pose_rtmpose.to_landmarks(kps, scores, 640, 360)
    assert len(lms) == 33
    for name, k in landmark_indices(arm).items():
        c = coco_index(name, arm)
        assert lms[k].x == pytest.approx(kps[c, 0] / 640) and lms[k].y == pytest.approx(kps[c, 1] / 360), name
        assert lms[k].visibility == pytest.approx(scores[c]), name


def test_points_coco_lacks_are_missing_and_scores_stay_in_0_1():
    kps, scores = coco_pose(np.random.default_rng(2), 100.0, 100.0)
    scores[5], scores[6], scores[7] = 1.7, -0.2, np.nan
    kps[9] = np.nan
    lms = pose_rtmpose.to_landmarks(kps, scores, 100, 100)
    mapped = set(pose_rtmpose.COCO_TO_MEDIAPIPE.values())
    for k in set(range(33)) - mapped:
        assert np.isnan(lms[k].x) and np.isnan(lms[k].y) and lms[k].visibility == 0.0
    assert lms[11].visibility == 1.0 and lms[12].visibility == 0.0
    assert np.isnan(lms[13].x) and lms[13].visibility == 0.0, "a NaN score must not count as seen"
    assert np.isnan(lms[15].x) and lms[15].visibility == 0.0, "a non-finite keypoint is missing"


def test_largest_pose_ignores_missing_points():
    small = pose_rtmpose.to_landmarks(np.full((17, 2), 10.0) + np.arange(17)[:, None], np.ones(17), 100, 100)
    big = pose_rtmpose.to_landmarks(np.full((17, 2), 10.0) + 4 * np.arange(17)[:, None], np.ones(17), 100, 100)
    assert pose._pick_largest([small, big]) is big


def test_default_backend_is_mediapipe():
    assert Config().backend == "mediapipe"


class Captured(Exception):
    pass


def _capture(*args, **kwargs):
    cfg = next(a for a in (*args, *kwargs.values()) if isinstance(a, Config))
    raise Captured(cfg)


@pytest.mark.parametrize("cmd, target", [
    (["analyze", "x.mp4"], "strokelab.cli.analyze_video"),
    (["jitter", "x.mp4"], "strokelab.cli.jitter_report"),
    (["check", "x.mp4"], "strokelab.check.check_video"),
    (["reliability", "x.mp4"], "strokelab.cli.reliability_cmd"),
])
def test_every_pose_command_defaults_to_mediapipe_and_takes_backend(cmd, target, monkeypatch):
    monkeypatch.setattr(target, _capture)
    with pytest.raises(Captured) as default:
        main(cmd)
    with pytest.raises(Captured) as chosen:
        main([*cmd, "--backend", "rtmpose"])
    assert default.value.args[0].backend == "mediapipe"
    assert chosen.value.args[0].backend == "rtmpose"


def _fake_weights(tmp_path, monkeypatch):
    def ensure(name):
        det, est = tmp_path / f"det_{name}.onnx", tmp_path / f"pose_{name}.onnx"
        for p in (det, est):
            if not p.exists():
                p.write_bytes(p.name.encode())
        return det, est

    monkeypatch.setattr("strokelab.pose_rtmpose.ensure_models", ensure)
    monkeypatch.setattr("strokelab.pose_rtmpose.version", lambda pkg: "0.0")
    monkeypatch.setattr("strokelab.pose.ensure_model", lambda name: tmp_path / "model.task")
    (tmp_path / "model.task").write_bytes(b"mediapipe")


def test_cache_key_separates_backends_and_rtmpose_models(tmp_path, monkeypatch):
    _fake_weights(tmp_path, monkeypatch)
    clip = tmp_path / "a.mp4"
    clip.write_bytes(b"clip")
    paths = {
        cache_path(clip, Config(), tmp_path),
        cache_path(clip, Config(backend="rtmpose"), tmp_path),
        cache_path(clip, Config(backend="rtmpose", model="heavy"), tmp_path),
    }
    assert len(paths) == 3
    rtm = cache_path(clip, Config(backend="rtmpose"), tmp_path)
    (tmp_path / "pose_full.onnx").write_bytes(b"other weights")
    assert cache_path(clip, Config(backend="rtmpose"), tmp_path) != rtm, "new weights must miss the cache"


def test_unknown_backend_is_rejected(tmp_path):
    clip = tmp_path / "a.mp4"
    clip.write_bytes(b"clip")
    with pytest.raises(ValueError, match="backend"):
        cache_path(clip, Config(backend="openpose"), tmp_path)


@pytest.mark.parametrize("missing", ["rtmlib", "onnxruntime"])
def test_missing_package_names_the_requirements_file(missing, tmp_path, monkeypatch):
    monkeypatch.setitem(sys.modules, missing, None)
    clip = tmp_path / "a.mp4"
    clip.write_bytes(b"clip")
    with pytest.raises(ImportError, match=r"pip install -r requirements-rtmpose\.txt"):
        cache_path(clip, Config(backend="rtmpose"), tmp_path)
    with pytest.raises(ImportError, match=r"pip install -r requirements-rtmpose\.txt"):
        with pose._pose_model(Config(backend="rtmpose")):
            pass


def test_extract_track_with_rtmpose_gives_the_same_columns_and_no_pose_when_nobody_is_found(tmp_path, monkeypatch):
    raw, meta, _ = make_session([ShotSpec(practice_strokes=0)], fps=30)
    raw = raw.iloc[:12].reset_index(drop=True)
    video = tmp_path / "clip.mp4"
    render_video(raw, meta, str(video))
    _fake_weights(tmp_path, monkeypatch)
    calls = []

    def det(bgr):
        calls.append(len(calls))
        return np.empty((0, 4)) if len(calls) % 3 == 0 else np.array([[0.0, 0.0, bgr.shape[1], bgr.shape[0]]])

    def est(rgb, bboxes):
        h, w = rgb.shape[:2]
        kps = np.tile(np.column_stack([np.linspace(0.1, 0.9, 17) * w, np.full(17, 0.5 * h)]), (len(bboxes), 1, 1))
        return kps, np.full((len(bboxes), 17), 0.8)

    monkeypatch.setattr("strokelab.pose_rtmpose._load", lambda name: (det, est))
    track, tmeta = extract_track(video, Config(backend="rtmpose"), cache_dir=tmp_path / "cache")
    assert list(track.columns) == TRACK_COLUMNS
    assert len(track) == len(raw) and tmeta.width == meta.width
    empty = track.index[(track.index + 1) % 3 == 0]
    found = track.index.difference(empty)
    assert len(empty) and track.loc[empty, "elbow_x"].isna().all() and (track.loc[empty, "elbow_vis"] == 0.0).all()
    elbow = coco_index("elbow", "right")
    assert track.loc[found, "elbow_x"].to_numpy() == pytest.approx(np.linspace(0.1, 0.9, 17)[elbow] * meta.width, abs=1.0)
    assert track.loc[found, "elbow_y"].to_numpy() == pytest.approx(0.5 * meta.height, abs=1.0)
    assert track.loc[found, "elbow_vis"].to_numpy() == pytest.approx(0.8)


def _real_models_or_skip(name: str = "full"):
    pytest.importorskip("rtmlib")
    pytest.importorskip("onnxruntime")
    try:
        return pose_rtmpose._load(name)
    except (OSError, URLError) as e:
        pytest.skip(f"RTMPose weights unavailable: {e}")


def test_real_weights_find_nobody_in_an_empty_frame():
    _real_models_or_skip()
    with pose._pose_model(Config(backend="rtmpose")) as detect:
        assert detect(np.full((360, 640, 3), 40, np.uint8), 0) == []


DATA = Path(__file__).resolve().parent.parent / "data" / "clip1.mp4"


@pytest.mark.skipif(not DATA.exists(), reason="data/clip1.mp4 is not present")
def test_real_weights_see_the_stroke_arm_on_a_real_clip():
    _real_models_or_skip()
    track, _ = extract_track(DATA, Config(backend="rtmpose"))
    assert list(track.columns) == TRACK_COLUMNS
    vis = track[[f"{p}_vis" for p in ("shoulder", "elbow", "wrist")]]
    assert ((vis >= 0) & (vis <= 1)).all().all()
    assert (vis["elbow_vis"] >= Config().min_visibility).mean() > 0.5
