import numpy as np
import pandas as pd
import pytest

from strokelab.config import Config
from strokelab.pipeline import analyze_track
from strokelab.store import load_shots, metric_vs_outcome, save_session
from strokelab.synthetic import ShotSpec, make_session

GOOD = ShotSpec(practice_strokes=2)
BAD = ShotSpec(practice_strokes=3, pause_s=0.0, elbow_drop_pre_px=15, head_lift_px=12, hold_s=0.1)


def run(shots, **kw):
    raw, meta, truth = make_session(shots, **kw)
    return analyze_track(raw, meta, Config()), truth


@pytest.mark.parametrize("fps", [240, 120])
@pytest.mark.parametrize("mirror", [False, True])
def test_finds_shots_and_practice_strokes(fps, mirror):
    a, truth = run([GOOD, BAD], fps=fps, noise_px=2.0, mirror=mirror)
    assert len(a.shots) == 2
    assert [s.practice_count for s in a.shots] == [t["practice_strokes"] for t in truth]


@pytest.mark.parametrize("fps", [240, 120])
def test_metrics_match_ground_truth(fps):
    a, truth = run([GOOD, BAD], fps=fps, noise_px=2.0)
    for (_, m), t in zip(a.metrics.iterrows(), truth):
        assert abs(m["contact_frame"] - t["contact_frame"]) <= 0.015 * fps
        assert m["elbow_drop_pre_contact_pct"] == pytest.approx(t["elbow_drop_pre_contact_pct"], abs=2.5)
        assert m["forearm_angle_contact_deg"] == pytest.approx(t["forearm_angle_contact_deg"], abs=4)
        assert m["head_lift_pct"] == pytest.approx(t["head_lift_pct"], abs=2.5)
        assert m["pause_ms"] == pytest.approx(t["pause_ms"], abs=100)


def test_flags_separate_good_and_bad_strokes():
    a, _ = run([GOOD, BAD], fps=240, noise_px=1.0)
    good, bad = a.metrics["flags"]
    assert good == []
    assert {"elbow_drop_early", "head_lift", "no_pause", "no_finish_hold"} <= set(bad)


def test_low_fps_warns():
    a, _ = run([GOOD], fps=30, noise_px=1.0)
    assert any("fps" in w for w in a.warnings)


def test_missing_arm_is_reported_not_crashing():
    raw, meta, _ = make_session([GOOD], fps=120)
    raw.loc[:, ["elbow_vis", "wrist_vis"]] = 0.0
    with pytest.raises(ValueError):
        analyze_track(raw, meta, Config())


def test_store_roundtrip_and_insights(tmp_path):
    db = tmp_path / "s.db"
    rng = np.random.default_rng(0)
    rows = []
    for i in range(40):
        hit = i % 2 == 0
        rows.append({"shot": i + 1, "time_s": float(i), "flags": [], "practice_strokes": 2,
                     "elbow_drop_pre_contact_pct": rng.normal(1 if hit else 8, 1.5),
                     "pause_ms": rng.normal(250, 50)})
    df = pd.DataFrame(rows)
    save_session(db, df, "x.mp4", 240, "right", ["hit" if i % 2 == 0 else "miss" for i in range(40)])
    shots = load_shots(db)
    assert len(shots) == 40 and set(shots["outcome"]) == {"hit", "miss"}
    res = metric_vs_outcome(shots)
    top = res.iloc[0]
    assert top["metric"] == "elbow_drop_pre_contact_pct" and top["r"] < -0.5
