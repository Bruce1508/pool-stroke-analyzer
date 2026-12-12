from contextlib import contextmanager
from types import SimpleNamespace

import cv2
import numpy as np
import pytest

from strokelab import perturb
from strokelab.config import Config
from strokelab.pose import cache_path, extract_track, landmark_indices
from strokelab.trackcrop import player_boxes

W, H, N, FPS = 640, 360, 40, 30.0
OFFSETS = {  # landmark offsets from the blob centre, so the player has a size
    "nose": (0, -30), "ear": (-8, -30), "shoulder": (0, -10), "elbow": (25, 0),
    "wrist": (45, 10), "hip": (0, 30), "bridge_wrist": (60, 10),
}


def blob_x(i: int) -> float:
    return 120 + 4 * i


def truth(i: int):
    return {p: (blob_x(i) + dx, 180 + dy) for p, (dx, dy) in OFFSETS.items()}


@pytest.fixture
def clip(tmp_path):
    path = tmp_path / "walk.mp4"
    out = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), FPS, (W, H))
    for i in range(N):
        img = np.zeros((H, W, 3), np.uint8)
        cv2.circle(img, (int(blob_x(i)), 180), 14, (255, 255, 255), -1)
        out.write(img)
    out.release()
    return path


@pytest.fixture
def seen(tmp_path, monkeypatch):
    """A pose model that finds the white blob and reports the OFFSETS landmarks around it. Records image shapes."""
    shapes = []

    @contextmanager
    def model(cfg):
        idx = landmark_indices(cfg.arm)

        def detect(rgb, ts):
            shapes.append(rgb.shape[:2])
            ys, xs = np.nonzero(rgb[..., 0] > 128)
            if len(xs) == 0:
                return []
            cx, cy = xs.mean() + 0.5, ys.mean() + 0.5
            scale = np.sqrt(len(xs) / (np.pi * 14**2))  # the blob radius tells how much the image was shrunk
            lms = [SimpleNamespace(x=cx / rgb.shape[1], y=cy / rgb.shape[0], visibility=1.0) for _ in range(33)]
            for name, k in idx.items():
                dx, dy = OFFSETS[name]
                lms[k] = SimpleNamespace(x=(cx + dx * scale) / rgb.shape[1], y=(cy + dy * scale) / rgb.shape[0], visibility=1.0)
            return [lms]

        yield detect

    (tmp_path / "model.task").write_bytes(b"model")
    monkeypatch.setattr("strokelab.pose._pose_model", model)
    monkeypatch.setattr("strokelab.pose_mediapipe.ensure_model", lambda name: tmp_path / "model.task")
    return shapes


def test_boxes_follow_the_player_have_one_size_and_stay_in_frame(clip, seen):
    boxes = player_boxes(clip, Config(crop="track"))
    assert boxes.shape == (N, 4)
    sizes = {(x1 - x0, y1 - y0) for x0, y0, x1, y1 in boxes}
    assert len(sizes) == 1 and next(iter(sizes))[0] < W
    assert boxes[:, 0].min() >= 0 and boxes[:, 2].max() <= W and boxes[:, 1].min() >= 0 and boxes[:, 3].max() <= H
    for i, (x0, y0, x1, y1) in enumerate(boxes):
        for px, py in truth(i).values():
            assert x0 <= px <= x1 and y0 <= py <= y1, (i, px, py, boxes[i])
    assert boxes[-1, 0] > boxes[0, 0] + 60


def test_the_box_is_at_least_the_player_extent_plus_the_15_percent_margin(clip, seen):
    x0, y0, x1, y1 = player_boxes(clip, Config(crop="track"))[0]
    assert x1 - x0 >= 68 * 1.3 - 2 and y1 - y0 >= 60 * 1.3 - 2


def test_detection_runs_on_every_fourth_frame_at_a_reduced_width(clip, seen):
    player_boxes(clip, Config(crop="track"))
    assert len(seen) == (N + 3) // 4 and all(w <= 480 for _, w in seen)


def test_frames_without_a_detection_take_the_box_from_their_neighbours(tmp_path, seen):
    path = tmp_path / "gap.mp4"
    out = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), FPS, (W, H))
    for i in range(N):
        img = np.zeros((H, W, 3), np.uint8)
        if not 12 <= i <= 21:
            cv2.circle(img, (int(blob_x(i)), 180), 14, (255, 255, 255), -1)
        out.write(img)
    out.release()
    boxes = player_boxes(path, Config(crop="track"))
    assert boxes.shape == (N, 4) and (boxes[:, 2] > boxes[:, 0]).all()
    assert boxes[16, 0] == pytest.approx((boxes[11, 0] + boxes[22, 0]) / 2, abs=40)


def test_no_player_anywhere_is_a_controlled_error(tmp_path, seen):
    from strokelab.pose import VideoError

    path = tmp_path / "empty.mp4"
    out = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), FPS, (W, H))
    for _ in range(12):
        out.write(np.zeros((H, W, 3), np.uint8))
    out.release()
    with pytest.raises(VideoError, match="player"):
        player_boxes(path, Config(crop="track"))


@pytest.mark.parametrize("pid", ["base", "bright_p", "down50", "skip3", "crop_l", "crop_t"])
def test_tracked_crop_still_reports_original_pixels(clip, tmp_path, seen, pid):
    cfg = Config(crop="track")
    raw, meta = extract_track(clip, cfg, cache_dir=tmp_path / "cache", perturbation=pid)
    skip = perturb.skipped_frames(pid)
    assert (meta.width, meta.height) == (W, H)
    for row in raw.itertuples():
        for p, (tx, ty) in truth(row.frame + skip).items():
            assert (getattr(row, f"{p}_x"), getattr(row, f"{p}_y")) == pytest.approx((tx, ty), abs=2.0)


def test_the_model_sees_the_tracked_window_for_the_right_frame(clip, tmp_path, seen):
    cfg = Config(crop="track")
    boxes = player_boxes(clip, cfg)
    seen.clear()
    extract_track(clip, cfg, cache_dir=tmp_path / "cache", perturbation="skip3")
    x0, y0, x1, y1 = boxes[3]
    assert seen[-(N - 3):] == [(y1 - y0, x1 - x0)] * (N - 3)


def test_a_window_is_clamped_inside_the_frame_and_never_below_the_minimum_share(tmp_path, seen):
    path = tmp_path / "edge.mp4"
    out = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), FPS, (W, H))
    for _ in range(12):
        img = np.zeros((H, W, 3), np.uint8)
        cv2.circle(img, (40, 180), 14, (255, 255, 255), -1)
        out.write(img)
    out.release()
    boxes = player_boxes(path, Config(crop="track"))
    assert (boxes[:, 0] >= 0).all() and (boxes[:, 2] <= W).all() and (boxes[:, 2] - boxes[:, 0] >= 0.25 * W - 1).all()


def test_landmarks_without_visibility_are_treated_as_visible(clip, tmp_path, monkeypatch, seen):
    real = seen  # fixture patched the model; wrap it to drop the visibility values
    from strokelab import pose

    inner = pose._pose_model

    @contextmanager
    def no_visibility(cfg):
        with inner(cfg) as detect:
            def stripped(rgb, ts):
                return [[SimpleNamespace(x=p.x, y=p.y, visibility=None) for p in lms] for lms in detect(rgb, ts)]

            yield stripped

    monkeypatch.setattr("strokelab.pose._pose_model", no_visibility)
    assert player_boxes(clip, Config(crop="track")).shape == (N, 4)


@pytest.mark.parametrize("bad", [dict(crop_step=0), dict(crop_margin=-0.1), dict(crop_smooth_s=0.0), dict(crop_min_share=0.0), dict(crop_detect_width=0)])
def test_invalid_crop_settings_are_rejected(clip, seen, bad):
    with pytest.raises(ValueError, match="crop_step"):
        player_boxes(clip, Config(crop="track", **bad))


def test_the_crop_setting_is_part_of_the_cache_key_and_must_be_known(clip, tmp_path, seen):
    assert cache_path(clip, Config(), tmp_path) != cache_path(clip, Config(crop="track"), tmp_path)
    with pytest.raises(ValueError, match="crop"):
        extract_track(clip, Config(crop="auto"), cache_dir=tmp_path)


def test_a_landmark_with_visibility_zero_is_not_visible(clip, monkeypatch, seen):
    from strokelab import pose
    from strokelab.pose import VideoError

    inner = pose._pose_model

    @contextmanager
    def invisible(cfg):
        with inner(cfg) as detect:
            yield lambda rgb, ts: [[SimpleNamespace(x=p.x, y=p.y, visibility=0.0) for p in lms] for lms in detect(rgb, ts)]

    monkeypatch.setattr("strokelab.pose._pose_model", invisible)
    with pytest.raises(VideoError, match="player"):
        player_boxes(clip, Config(crop="track"))


def test_the_minimum_share_is_part_of_the_cache_key(clip, tmp_path, seen):
    assert cache_path(clip, Config(crop="track", crop_min_share=0.25), tmp_path) != cache_path(
        clip, Config(crop="track", crop_min_share=0.6), tmp_path
    )
