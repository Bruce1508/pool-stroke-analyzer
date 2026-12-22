"""Streamlit UI: upload a session, review shots, label hits and misses, track progress.

Run with:  streamlit run app.py
"""

from __future__ import annotations

import tempfile
from pathlib import Path

import pandas as pd
import streamlit as st

from strokelab.check import check_video
from strokelab.config import Config
from strokelab.metrics import METRIC_COLUMNS, NOT_MEASURED, notes
from strokelab.pipeline import analyze_video
from strokelab.pose import VideoError
from strokelab.render import plot_shot, render_overlay
from strokelab.store import load_shots, metric_vs_outcome, save_session

DB_PATH = Path("strokes.db")
# Plain names for every stored metric; the internal keys stay in the data.
LABEL = {
    "elbow_drop_pre_contact_pct": "Elbow drop before contact (% L)",
    "elbow_drop_post_contact_pct": "Elbow drop after contact (% L)",
    "forearm_angle_contact_deg": "Forearm at contact (deg)",
    "head_lift_pct": "Head lift (% L)",
    "pause_ms": "Pause at the back (ms)",
    "backswing_ms": "Backswing (ms)",
    "forward_ms": "Forward stroke (ms)",
    "tempo_ratio": "Back/forward time",
    "follow_through_pct": "Follow-through (% L)",
    "finish_hold_ms": "Finish hold (ms)",
    "peak_speed_Lps": "Peak speed (L/s)",
}
# The shot table's columns, in order.
SHOW = {
    "shot": "Shot",
    "practice_strokes": "Practice strokes",
    **{k: LABEL[k] for k in ("elbow_drop_pre_contact_pct", "forearm_angle_contact_deg", "head_lift_pct", "pause_ms", "finish_hold_ms", "tempo_ratio")},
}


def trend(per_session: pd.Series, label: str, fmt: str = "{:.2f}") -> None:
    """A line needs two points; with one value show it instead of an empty chart."""
    values = per_session.dropna()
    if len(values) > 1:
        st.line_chart(values, y_label=label, x_label="Session")
    elif len(values) == 1:
        st.metric(label, fmt.format(values.iloc[0]))
        st.caption("Only one session has a value so far. Save more sessions to see a trend.")
    else:
        st.info(f"No {label} values yet.")


OUTCOMES = ["unlabeled", "hit", "miss"]


def forget(*keys: str) -> None:
    """Drop the named state and the shot labels, which belong to one analysis."""
    for key in [*keys, *(k for k in st.session_state if str(k).startswith("label-"))]:
        st.session_state.pop(key, None)


def keep_label(n: int, key: str) -> None:
    """Copy a shot's choice into the analysis's outcomes when its radio changes."""
    st.session_state.setdefault("outcomes", {})[n] = st.session_state[key]


def process(upload, cfg: Config, setup_key: tuple | None, check: bool) -> None:
    """Check the clip when `check` is set, then analyze it unless the check failed."""
    forget("analysis", "overlay", "video_name", "saved", "outcomes", *(("setup_check", "setup_key") if check else ()))
    bar = st.progress(0.0, text="Detecting pose")
    try:
        with tempfile.TemporaryDirectory() as work:
            video = Path(work) / upload.name
            video.write_bytes(upload.getbuffer())
            if check:
                results = check_video(video, cfg, lambda i, n: bar.progress(min(i / n, 1.0) * 0.8, text=f"Pose {i}/{n}"))
                if not all(r.ok for r in results):
                    st.session_state["setup_check"], st.session_state["setup_key"] = results, setup_key
                    return
            a = analyze_video(video, cfg, lambda i, n: bar.progress(min(i / n, 1.0) * 0.8, text=f"Pose {i}/{n}"))
            overlay = render_overlay(
                a, video, Path(work) / "overlay.mp4",
                progress=lambda i, n: bar.progress(0.8 + 0.2 * min(i / n, 1.0), text="Rendering overlay"),
            ).read_bytes()
    except VideoError as e:
        st.error(str(e).replace(str(video), upload.name))
    else:
        if check:
            st.session_state["setup_check"], st.session_state["setup_key"] = results, setup_key
        st.session_state["analysis"] = a
        # Each analysis gets fresh label widgets, so a browser never shows a choice made for the previous one.
        st.session_state["analysis_run"] = st.session_state.get("analysis_run", 0) + 1
        st.session_state["overlay"] = overlay
        st.session_state["video_name"] = upload.name
    finally:
        bar.empty()


st.set_page_config(page_title="Pool stroke analyzer", layout="wide")
st.title("Pool stroke analyzer")

tab_analyze, tab_history, tab_insights = st.tabs(["Analyze", "History", "What matters"])

with tab_analyze:
    st.caption(
        "Film from the side of your stroking arm, camera level with the table, on a tripod. "
        "Video at 60 fps or more gives usable timing numbers."
    )
    pick, side = st.columns([3, 1])
    with side:
        arm = st.radio("Stroking arm", ["right", "left"], horizontal=True)
    with pick:
        upload = st.file_uploader("Session video", type=["mp4", "mov", "m4v", "avi"])
    with st.expander("Advanced"):
        model = st.selectbox("Pose model", ["full", "lite", "heavy"], key="model", help="lite is faster, heavy is more accurate")
    setup_key = (upload.file_id, arm, model) if upload else None
    # A check or a result is shown and saved only for the exact upload, arm and model it was made with.
    if st.session_state.get("setup_key") != setup_key:
        forget("setup_check", "setup_key", "analysis", "overlay", "video_name", "saved", "outcomes")
    cfg = Config(arm=arm, model=model)
    if upload and st.button("Analyze", type="primary"):
        process(upload, cfg, setup_key, check=True)
    checks = st.session_state.get("setup_check", [])
    failed = next((r for r in checks if not r.ok), None)
    if failed:
        st.warning(f"Setup check failed: {failed.detail}")
        st.info(f"Fix: {failed.fix}")
        if st.button("Analyze anyway"):
            process(upload, cfg, setup_key, check=False)
    elif checks:
        st.success("Setup checks passed. Measurements are experimental.")

    a = st.session_state.get("analysis")
    if a is not None:
        for w in a.warnings:
            st.warning(w)
        left, right = st.columns([3, 2])
        with left:
            st.video(st.session_state["overlay"])
        with right:
            st.metric("Shots found", len(a.shots))
            st.caption(f"{a.meta.fps:.0f} fps, upper arm {a.kin.L:.0f} px")
        if not a.metrics.empty:
            shown = a.metrics[list(SHOW)].round(1)
            table = shown.astype(object).where(shown.notna(), NOT_MEASURED).rename(columns=SHOW)
            table["Measurement notes"] = ["; ".join(notes(m)) for _, m in a.metrics.iterrows()]
            saved = st.session_state.get("saved")
            shots = [int(n) for n in a.metrics["shot"]]
            # Labels are set beside each shot's chart below and kept here, since Streamlit forgets a widget that is not on screen.
            outcomes = st.session_state.setdefault("outcomes", {})
            labels = [o or "unlabeled" for o in saved[1]] if saved else [outcomes.get(n, "unlabeled") for n in shots]
            table.insert(1, "Outcome", labels)
            st.dataframe(table, hide_index=True, use_container_width=True)
            st.caption("Every value is experimental: none has passed the repeatability check yet.")
            shot_no = st.selectbox("Shot", shots, key="shot")
            chart, label = st.columns([3, 1])
            with chart:
                st.pyplot(plot_shot(a, shot_no))
            with label:
                key = f"label-{st.session_state.get('analysis_run', 0)}-{shot_no}"
                st.radio(
                    f"Outcome of shot {shot_no}", OUTCOMES, index=OUTCOMES.index(labels[shots.index(shot_no)]), key=key,
                    on_change=keep_label, args=(shot_no, key), disabled=bool(saved),
                )
            # One save per analysis: a second copy of the same shots would inflate the hit and miss counts.
            if saved:
                st.success(f"Saved as session {saved[0]}. Outcomes are fixed once saved.")
            elif st.button("Save session"):
                outcomes = [o if o in ("hit", "miss") else None for o in labels]
                sid = save_session(DB_PATH, a.metrics, st.session_state["video_name"], a.meta.fps, a.cfg.arm, outcomes)
                st.session_state["saved"] = (sid, outcomes)
                st.rerun()

with tab_history:
    shots = load_shots(DB_PATH) if DB_PATH.exists() else pd.DataFrame()
    if shots.empty:
        st.info("No saved sessions yet.")
    else:
        metric = st.selectbox("Metric", METRIC_COLUMNS, key="hist_metric", format_func=LABEL.get)
        per_session = shots.groupby("created_at")[metric].median()
        trend(per_session, LABEL[metric])
        st.caption("Median of the final strokes in each session.")
        hits = shots.dropna(subset=["outcome"])
        if not hits.empty:
            rate = hits.groupby("created_at")["outcome"].apply(lambda s: (s == "hit").mean())
            trend(rate, "Hit rate", "{:.0%}")

with tab_insights:
    shots = load_shots(DB_PATH) if DB_PATH.exists() else pd.DataFrame()
    labeled = not shots.empty and shots["outcome"].notna().any()
    res = metric_vs_outcome(shots) if labeled else pd.DataFrame()
    if res.empty:
        st.info("Label shots as hit or miss in the Analyze tab first.")
    else:
        MIN_PER_GROUP = Config().min_measured_per_group
        smaller = res[["n_hit", "n_miss"]].min(axis=1)
        res.insert(0, "measure", res["metric"].map(LABEL))
        res.insert(2, "sample", ["too few to compare" if n < 2 else f"fewer than {MIN_PER_GROUP} per group: a hint" if n < MIN_PER_GROUP else f"{MIN_PER_GROUP} or more per group" for n in smaller])
        sparse = int((smaller < MIN_PER_GROUP).sum())
        if sparse:
            st.warning(
                f"{sparse} of {len(res)} metrics have fewer than {MIN_PER_GROUP} measured shots in the smaller of the hit and miss groups. "
                "Treat those rows as hints, not results."
            )
        names = {"measure": "Measure", "sample": "Sample", "n_hit": "Hits measured", "n_miss": "Misses measured", "n_not_measured": "Labeled, not measured",
                 "mean_hit": "Mean on hits", "mean_miss": "Mean on misses", "r": "r (hit vs miss)", "p_value": "p"}
        st.dataframe(res.round(3), hide_index=True, use_container_width=True, column_config={"metric": None, **names})
        st.caption("r > 0: larger values go with hits. r < 0: larger values go with misses.")
