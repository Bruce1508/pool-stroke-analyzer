"""Properties that hold on any good clip. Skipped when data/ has no clips. Metric values do not belong here."""

import json
from pathlib import Path
from urllib.error import URLError

import pytest

from strokelab.cli import VIDEO_SUFFIXES
from strokelab.config import Config
from strokelab.pose_mediapipe import ensure_model
from strokelab.reliability import run_clip

DATA = Path(__file__).resolve().parent.parent / "data"
MANIFEST = DATA / "manifest.json"
ENTRIES = {c["file"]: c for c in json.loads(MANIFEST.read_text())["clips"]} if MANIFEST.exists() else {}
ARMS = {name: c.get("arm", "right") for name, c in ENTRIES.items()}
# Only clips the manifest labels with at least one shot: a still jitter clip has no stroke to find.
CLIPS = sorted(
    p for p in DATA.glob("*")
    if p.suffix.lower() in VIDEO_SUFFIXES and ((ENTRIES.get(p.name, {}).get("labels") or {}).get("shots") or 0) >= 1
) if DATA.is_dir() else []

pytestmark = pytest.mark.skipif(not CLIPS, reason="no clips labelled with a shot in data/manifest.json")


@pytest.mark.parametrize("clip", CLIPS, ids=lambda p: p.name)
def test_shot_count_and_contact_survive_crop_and_brightness(clip, tmp_path):
    cfg = Config(arm=ARMS.get(clip.name, "right"))
    try:
        ensure_model(cfg.model)
    except (OSError, URLError) as e:
        pytest.skip(f"pose model unavailable: {e}")
    r = run_clip(clip, cfg, Path("cache"), perturbations=("base", "crop_l", "bright_m"))
    ran = [p for p, v in r["perturbations"].items() if v["status"] == "run"]
    assert {"base", "bright_m"} <= set(ran), r["perturbations"]
    assert r["shot_count_ok"], (r["shot_counts"], r["unmatched_shots"])
    assert r["metrics"]["contact_time"]["worst_spread"]["frames"] <= 2
