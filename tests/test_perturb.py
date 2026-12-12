from contextlib import contextmanager
from types import SimpleNamespace

import cv2
import numpy as np
import pytest

from strokelab.config import Config
from strokelab.perturb import PERTURBATIONS, apply, skipped_frames, to_original
from strokelab.pose import extract_track

W, H, N = 320, 180, 12


def dot_frame(cx: int, cy: int, bg: int = 0) -> np.ndarray:
    frame = np.full((H, W, 3), bg, np.uint8)
    cv2.circle(frame, (cx, cy), 8, (255, 255, 255), -1)
    return frame


def centroid(img: np.ndarray) -> tuple[float, float]:
    """Intensity-weighted centre of bright pixels in edge-based pixel coordinates."""
    g = img.astype(float).mean(axis=2) if img.ndim == 3 else img.astype(float)
    g = np.where(g > 100, g, 0.0)
    ys, xs = np.indices(g.shape)
    return float(((xs + 0.5) * g).sum() / g.sum()), float(((ys + 0.5) * g).sum() / g.sum())


EXPECTED_SIZE = {
    "base": (W, H), "crop_l": (W - 26, H), "crop_r": (W - 26, H), "crop_t": (W, H - 14),
    "down50": (W // 2, H // 2), "up2": (W * 2, H * 2), "bright_p": (W, H), "bright_m": (W, H), "skip3": (W, H),
}


def test_every_documented_id_is_covered():
    assert set(PERTURBATIONS) == set(EXPECTED_SIZE)


@pytest.mark.parametrize("pid", PERTURBATIONS)
def test_transformed_frame_has_the_documented_size(pid):
    out, _ = apply(pid, dot_frame(160, 90), 960)
    assert (out.shape[1], out.shape[0]) == EXPECTED_SIZE[pid]


@pytest.mark.parametrize("pid", PERTURBATIONS)
def test_a_known_point_maps_back_to_its_original_pixel(pid):
    out, box = apply(pid, dot_frame(200, 70), 960)
    cx, cy = centroid(out)
    x, y = to_original(cx / out.shape[1], cy / out.shape[0], box)
    assert (x, y) == pytest.approx((200.5, 70.5), abs=1.0)


@pytest.mark.parametrize("width, height, max_width, expected", [(1920, 1080, 960, (480, 270)), (3840, 2160, 960, (480, 270)), (1280, 720, 960, (480, 270)), (640, 360, 960, (320, 180)), (1920, 1080, 200, (100, 56))])
def test_down50_halves_the_width_the_model_would_see(width, height, max_width, expected):
    out, box = apply("down50", np.zeros((height, width, 3), np.uint8), max_width)
    assert (out.shape[1], out.shape[0]) == expected
    assert box == (0.0, 0.0, float(width), float(height))


def test_brightness_changes_pixels_by_15_percent_and_clips():
    gray = np.full((H, W, 3), 100, np.uint8)
    assert apply("bright_p", gray, 960)[0][0, 0, 0] == 115
    assert apply("bright_m", gray, 960)[0][0, 0, 0] == 85
    assert apply("bright_p", np.full((H, W, 3), 250, np.uint8), 960)[0][0, 0, 0] == 255


def test_only_skip3_skips_frames_and_it_skips_three():
    assert {p: skipped_frames(p) for p in PERTURBATIONS} == {p: 3 if p == "skip3" else 0 for p in PERTURBATIONS}


def test_unknown_id_is_rejected():
    with pytest.raises(ValueError, match="crop_x"):
        apply("crop_x", dot_frame(10, 10), 960)
    with pytest.raises(ValueError, match="crop_x"):
        skipped_frames("crop_x")


def dot_x(k: int) -> int:
    return 60 + 12 * k


@pytest.fixture
def clip(tmp_path):
    path = tmp_path / "dot.mp4"
    out = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), 30.0, (W, H))
    for k in range(N):
        out.write(dot_frame(dot_x(k), 90))
    out.release()
    return path


seen_widths: list[int] = []


@pytest.fixture
def blob_pose_model(tmp_path, monkeypatch):
    """A pose model that reports where the bright blob is in the image it is given."""

    built = []
    seen_widths.clear()

    @contextmanager
    def model(cfg):
        built.append(cfg)

        def detect(rgb, ts):
            seen_widths.append(rgb.shape[1])
            cx, cy = centroid(rgb)
            return [[SimpleNamespace(x=cx / rgb.shape[1], y=cy / rgb.shape[0], visibility=1.0) for _ in range(33)]]

        yield detect

    (tmp_path / "model.task").write_bytes(b"model")
    monkeypatch.setattr("strokelab.pose._pose_model", model)
    monkeypatch.setattr("strokelab.pose_mediapipe.ensure_model", lambda name: tmp_path / "model.task")
    return built


@pytest.mark.parametrize("pid", PERTURBATIONS)
@pytest.mark.parametrize("max_width", [960, 200])
def test_extract_track_reports_original_pixels_for_every_perturbation(clip, tmp_path, blob_pose_model, pid, max_width):
    raw, meta = extract_track(clip, Config(max_width=max_width), cache_dir=tmp_path / "cache", perturbation=pid)
    skip = skipped_frames(pid)
    assert meta.frame_offset == skip
    assert (meta.width, meta.height) == (W, H)
    assert list(raw["frame"]) == list(range(N - skip))
    assert raw["t"].iloc[1] == pytest.approx(1 / 30)
    truth_x = np.array([dot_x(k) + 0.5 for k in range(skip, N)])
    assert raw["nose_x"].to_numpy() == pytest.approx(truth_x, abs=2.0)
    assert raw["nose_y"].to_numpy() == pytest.approx(90.5, abs=2.0)
    assert max(seen_widths) <= max_width
    if pid == "down50":
        assert set(seen_widths) == {round(min(W, max_width) / 2)}


def test_cached_perturbed_run_keeps_the_offset(clip, tmp_path, blob_pose_model):
    cache = tmp_path / "cache"
    first = extract_track(clip, Config(), cache_dir=cache, perturbation="skip3")
    again = extract_track(clip, Config(), cache_dir=cache, perturbation="skip3")
    assert len(blob_pose_model) == 1
    assert again[1].frame_offset == 3 and len(again[0]) == len(first[0]) == N - 3
