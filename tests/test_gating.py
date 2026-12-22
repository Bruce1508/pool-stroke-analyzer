import numpy as np
import pytest

from strokelab.config import Config
from strokelab.metrics import NOT_MEASURED, fmt
from strokelab.pipeline import analyze_track
from strokelab.synthetic import ShotSpec, make_session

POSITION = {
    "elbow": {"elbow_drop_pre_contact_pct", "elbow_drop_post_contact_pct", "forearm_angle_contact_deg"},
    "wrist": {"forearm_angle_contact_deg", "follow_through_pct"},
    "head": {"head_lift_pct"},
}
ALL_POSITION = set().union(*POSITION.values())
KEPT = ["contact_frame", "time_s", "pause_ms", "backswing_ms", "forward_ms", "tempo_ratio", "finish_hold_ms", "peak_speed_Lps"]
SPEC = ShotSpec(practice_strokes=1)


def analysis(noise_px=0.0, noisy=(), cfg=None, spec=SPEC):
    """A synthetic session with noise_px everywhere, or only on the named points ('elbow', 'wrist', 'head')."""
    raw, meta, _ = make_session([spec], fps=240, noise_px=0.0 if noisy else noise_px)
    rng = np.random.default_rng(7)
    cols = {"elbow": ["elbow"], "wrist": ["wrist"], "head": ["nose", "ear"]}
    for point in noisy:
        for p in cols[point]:
            for axis in ("x", "y"):
                raw[f"{p}_{axis}"] += rng.normal(0, noise_px, len(raw))
    return analyze_track(raw, meta, cfg or Config())


def hidden(a) -> set[str]:
    m = a.metrics.iloc[0]
    return {c for c in ALL_POSITION if np.isnan(m[c])}


def test_clean_keypoints_hide_nothing():
    m = analysis(noise_px=1.0).metrics.iloc[0]
    assert not [c for c in ALL_POSITION if np.isnan(m[c])] and m["not_measured"] == []
    assert max(m["local_jitter_elbow_pct"], m["local_jitter_wrist_pct"], m["local_jitter_head_pct"]) < Config().max_local_jitter_pct


def test_5_px_noise_hides_the_position_metrics_and_keeps_timing():
    a = analysis(noise_px=5.0)
    m = a.metrics.iloc[0]
    assert hidden(a) == ALL_POSITION
    assert all(np.isfinite(m[c]) for c in KEPT)
    assert len(m["not_measured"]) == 3 and all("local jitter" in r for r in m["not_measured"])
    assert min(m["local_jitter_elbow_pct"], m["local_jitter_wrist_pct"], m["local_jitter_head_pct"]) > 2.0


@pytest.mark.parametrize("point", ["elbow", "wrist", "head"])
def test_noise_on_one_point_hides_only_the_metrics_that_need_it(point):
    assert hidden(analysis(noise_px=6.0, noisy=(point,))) == POSITION[point]


def test_a_hidden_metric_raises_no_rule_flag():
    bad = ShotSpec(practice_strokes=1, elbow_drop_pre_px=15)
    clean = analysis(noise_px=0.5, spec=bad).metrics.iloc[0]
    noisy = analysis(noise_px=6.0, noisy=("elbow",), spec=bad).metrics.iloc[0]
    assert "elbow_drop_early" in clean["flags"] and "elbow_drop_early" not in noisy["flags"]
    assert noisy["not_measured"] and "elbow" in noisy["not_measured"][0]


def test_the_limit_comes_from_config():
    assert hidden(analysis(noise_px=5.0, cfg=Config(max_local_jitter_pct=100.0))) == set()


def test_fmt_shows_not_measured_for_nan_only():
    assert fmt(np.nan, ".1f") == NOT_MEASURED == "Not measured"
    assert fmt(3.14159, ".1f") == "3.1" and fmt(0.0, ".1f") == "0.0"


def test_cli_summary_and_overlay_text_say_not_measured(capsys):
    from strokelab.cli import print_summary
    from strokelab.render import shot_lines

    a = analysis(noise_px=5.0)
    print_summary(a)
    out = capsys.readouterr().out
    assert "Not measured" in out and "local jitter" in out
    lines = shot_lines(a.shots[0], a.metrics.iloc[0])
    assert any("Elbow drop before contact: Not measured" == line for line in lines)
    assert any(line.startswith("Pause:") and "Not measured" not in line for line in lines)


def _with_elbow_noise(frames_of, sigma=6.0):
    """Clean session, then elbow noise on the frames `frames_of(contact, fps)` picks."""
    clean = analysis(noise_px=0.0)
    contact = int(clean.metrics.iloc[0]["contact_frame"])
    raw, meta, _ = make_session([SPEC], fps=240, noise_px=0.0)
    rng = np.random.default_rng(3)
    idx = frames_of(contact, 240)
    for axis in ("x", "y"):
        raw.loc[idx, f"elbow_{axis}"] += rng.normal(0, sigma, len(idx))
    return analyze_track(raw, meta, Config()).metrics.iloc[0]


def test_noise_more_than_a_second_before_contact_does_not_hide_the_shot():
    m = _with_elbow_noise(lambda c, fps: range(0, c - int(1.2 * fps)))
    assert np.isfinite(m["elbow_drop_pre_contact_pct"]) and m["not_measured"] == []


def test_noise_within_a_second_of_contact_hides_the_elbow_metrics():
    m = _with_elbow_noise(lambda c, fps: range(c - fps, c + fps))
    assert np.isnan(m["elbow_drop_pre_contact_pct"]) and "elbow" in m["not_measured"][0]


def test_an_elbow_that_is_never_visible_near_contact_is_not_measured_with_that_reason():
    clean = analysis(noise_px=0.0)
    c = int(clean.metrics.iloc[0]["contact_frame"])
    raw, meta, _ = make_session([SPEC], fps=240, noise_px=0.0)
    raw.loc[c - 240 : c + 240, "elbow_vis"] = 0.1
    m = analyze_track(raw, meta, Config()).metrics.iloc[0]
    assert any("no visible frames" in r and "elbow" in r for r in m["not_measured"])
    assert np.isnan(m["elbow_drop_pre_contact_pct"])


def test_a_flickering_ear_does_not_hide_a_steady_head():
    raw, meta, _ = make_session([SPEC], fps=240, noise_px=0.0)
    raw.loc[(raw.index // 5) % 3 != 0, "ear_vis"] = 0.3
    m = analyze_track(raw, meta, Config()).metrics.iloc[0]
    assert m["local_jitter_head_pct"] < 1.0 and np.isfinite(m["head_lift_pct"])


def test_the_shot_chart_labels_hidden_metrics_and_the_insights_table_counts_them():
    import pandas as pd

    from strokelab.render import plot_shot
    from strokelab.store import metric_vs_outcome

    clean, noisy = analysis(noise_px=1.0), analysis(noise_px=5.0)
    assert [t.get_text() for t in plot_shot(noisy, 1).axes[2].get_legend().get_texts()] == [
        "Elbow drop (Not measured)", "Head rise (Not measured)"]
    assert [t.get_text() for t in plot_shot(clean, 1).axes[2].get_legend().get_texts()] == ["Elbow drop", "Head rise"]
    shots = pd.DataFrame({
        "outcome": ["hit", "hit", "miss", "miss", "miss"],
        "head_lift_pct": [1.0, 2.0, np.nan, 3.0, 4.0],
    })
    row = metric_vs_outcome(shots, ["head_lift_pct"]).iloc[0]
    assert (row["n_hit"], row["n_miss"], row["n_not_measured"]) == (2, 2, 1)


def test_overlay_text_shows_no_placeholder_rule_flags():
    """METRICS.md, Flags: thresholds are placeholders, so flags are not shown to users."""
    from strokelab.metrics import FLAG_TEXT
    from strokelab.render import shot_lines

    for noise in (0.0, 5.0):
        a = analysis(noise_px=noise)
        for shot, (_, m) in zip(a.shots, a.metrics.iterrows()):
            lines = shot_lines(shot, m)
            assert not {FLAG_TEXT[f] for f in FLAG_TEXT if f != "low_confidence"} & set(lines)
            assert "No flags" not in lines and "Experimental values" in lines
