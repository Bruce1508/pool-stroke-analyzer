"""Streamlit UI: upload a session, review shots, label hits and misses, track progress.

Run with:  streamlit run app.py
"""

from __future__ import annotations

import tempfile
from pathlib import Path

import pandas as pd
import streamlit as st

from strokelab.config import Config
from strokelab.metrics import FLAG_TEXT, METRIC_COLUMNS, NOT_MEASURED
from strokelab.pipeline import analyze_video
from strokelab.pose import VideoError
from strokelab.render import plot_shot, render_overlay
from strokelab.store import load_shots, metric_vs_outcome, save_session

DB_PATH = Path("strokes.db")
SHOW = {
    "shot": "Shot",
    "practice_strokes": "Practice strokes",
    "elbow_drop_pre_contact_pct": "Elbow drop before contact (% L)",
    "forearm_angle_contact_deg": "Forearm at contact (deg)",
    "head_lift_pct": "Head lift (% L)",
    "pause_ms": "Pause (ms)",
    "finish_hold_ms": "Finish hold (ms)",
    "tempo_ratio": "Back/forward time",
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


st.set_page_config(page_title="Pool stroke analyzer", layout="wide")
st.title("Pool stroke analyzer")

with st.sidebar:
    arm = st.radio("Stroking arm", ["right", "left"], horizontal=True)
    model = st.selectbox("Pose model", ["full", "lite", "heavy"], help="lite is faster, heavy is more accurate")
    st.caption(
        "Film from the side of your stroking arm, camera level with the table, on a tripod. "
        "Slow motion (120 or 240 fps) gives usable timing numbers."
    )

tab_analyze, tab_history, tab_insights = st.tabs(["Analyze", "History", "What matters"])

with tab_analyze:
    upload = st.file_uploader("Session video", type=["mp4", "mov", "m4v", "avi"])
    if upload and st.button("Analyze", type="primary"):
        for key in ("analysis", "overlay", "video_name"):
            st.session_state.pop(key, None)
        cfg = Config(arm=arm, model=model)
        bar = st.progress(0.0, text="Detecting pose")
        try:
            with tempfile.TemporaryDirectory() as work:
                video = Path(work) / upload.name
                video.write_bytes(upload.getbuffer())
                a = analyze_video(video, cfg, lambda i, n: bar.progress(min(i / n, 1.0) * 0.8, text=f"Pose {i}/{n}"))
                overlay = render_overlay(
                    a, video, Path(work) / "overlay.mp4",
                    progress=lambda i, n: bar.progress(0.8 + 0.2 * min(i / n, 1.0), text="Rendering overlay"),
                ).read_bytes()
        except VideoError as e:
            st.error(str(e).replace(str(video), upload.name))
        else:
            st.session_state["analysis"] = a
            st.session_state["overlay"] = overlay
            st.session_state["video_name"] = upload.name
        finally:
            bar.empty()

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
            table["Flags"] = [", ".join(FLAG_TEXT[f] for f in fl) or "None" for fl in a.metrics["flags"]]
            table["Outcome"] = "unlabeled"
            edited = st.data_editor(
                table,
                hide_index=True,
                disabled=[c for c in table.columns if c != "Outcome"],
                column_config={"Outcome": st.column_config.SelectboxColumn(options=["unlabeled", "hit", "miss"])},
                use_container_width=True,
            )
            if st.button("Save session"):
                outcomes = [o if o in ("hit", "miss") else None for o in edited["Outcome"]]
                sid = save_session(DB_PATH, a.metrics, st.session_state["video_name"], a.meta.fps, a.cfg.arm, outcomes)
                st.success(f"Saved as session {sid}")
            shot_no = st.selectbox("Chart for shot", [s.index for s in a.shots])
            st.pyplot(plot_shot(a, shot_no))

with tab_history:
    shots = load_shots(DB_PATH) if DB_PATH.exists() else pd.DataFrame()
    if shots.empty:
        st.info("No saved sessions yet.")
    else:
        metric = st.selectbox("Metric", METRIC_COLUMNS, key="hist_metric")
        per_session = shots.groupby("created_at")[metric].median()
        trend(per_session, metric)
        st.caption("Median of the final strokes in each session.")
        hits = shots.dropna(subset=["outcome"])
        if not hits.empty:
            rate = hits.groupby("created_at")["outcome"].apply(lambda s: (s == "hit").mean())
            trend(rate, "Hit rate", "{:.0%}")

with tab_insights:
    shots = load_shots(DB_PATH) if DB_PATH.exists() else pd.DataFrame()
    if shots.empty or shots["outcome"].isna().all():
        st.info("Label shots as hit or miss in the Analyze tab first.")
    else:
        res = metric_vs_outcome(shots)
        n = int(res[["n_hit", "n_miss"]].min(axis=1).max()) if not res.empty else 0
        if n < 30:
            st.warning(f"Only {n} labeled shots in the smaller group. Treat this as a hint, not a result.")
        st.dataframe(res.round(3), hide_index=True, use_container_width=True)
        st.caption("r > 0: larger values go with hits. r < 0: larger values go with misses.")
