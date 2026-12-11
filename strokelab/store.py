"""SQLite history of sessions and shots, plus metric-vs-outcome analysis."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

from .metrics import METRIC_COLUMNS

SCHEMA = """
CREATE TABLE IF NOT EXISTS sessions (
    id INTEGER PRIMARY KEY,
    created_at TEXT NOT NULL,
    video_name TEXT,
    fps REAL,
    arm TEXT,
    notes TEXT
);
CREATE TABLE IF NOT EXISTS shots (
    id INTEGER PRIMARY KEY,
    session_id INTEGER NOT NULL REFERENCES sessions(id),
    shot_index INTEGER NOT NULL,
    time_s REAL,
    outcome TEXT,              -- 'hit', 'miss' or NULL
    flags TEXT,                -- JSON list
    metrics TEXT               -- JSON object
);
"""

OUTCOMES = ("hit", "miss")


def connect(db_path: str | Path) -> sqlite3.Connection:
    con = sqlite3.connect(str(db_path))
    con.executescript(SCHEMA)
    return con


def _clean(v):
    if isinstance(v, (np.floating, float)):
        return None if np.isnan(v) else float(v)
    if isinstance(v, np.integer):
        return int(v)
    return v


def save_session(
    db_path: str | Path,
    metrics: pd.DataFrame,
    video_name: str,
    fps: float,
    arm: str,
    outcomes: list[str | None] | None = None,
    notes: str = "",
) -> int:
    outcomes = outcomes or [None] * len(metrics)
    with connect(db_path) as con:
        cur = con.execute(
            "INSERT INTO sessions (created_at, video_name, fps, arm, notes) VALUES (?, ?, ?, ?, ?)",
            (datetime.now().isoformat(timespec="seconds"), video_name, fps, arm, notes),
        )
        session_id = cur.lastrowid
        for (_, row), outcome in zip(metrics.iterrows(), outcomes):
            values = {k: _clean(row[k]) for k in METRIC_COLUMNS + ["practice_strokes"] if k in row}
            con.execute(
                "INSERT INTO shots (session_id, shot_index, time_s, outcome, flags, metrics) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (
                    session_id,
                    int(row["shot"]),
                    _clean(row["time_s"]),
                    outcome if outcome in OUTCOMES else None,
                    json.dumps(list(row["flags"])),
                    json.dumps(values),
                ),
            )
    return session_id


def load_shots(db_path: str | Path) -> pd.DataFrame:
    with connect(db_path) as con:
        rows = con.execute(
            "SELECT s.id, s.session_id, x.created_at, x.video_name, s.shot_index, s.time_s, "
            "s.outcome, s.flags, s.metrics FROM shots s JOIN sessions x ON x.id = s.session_id "
            "ORDER BY x.created_at, s.shot_index"
        ).fetchall()
    records = []
    for sid, sess, created, name, idx, t, outcome, flags, metrics in rows:
        rec = {"id": sid, "session_id": sess, "created_at": created, "video_name": name,
               "shot": idx, "time_s": t, "outcome": outcome, "flags": json.loads(flags)}
        rec.update(json.loads(metrics))
        records.append(rec)
    df = pd.DataFrame(records)
    if not df.empty:
        df["created_at"] = pd.to_datetime(df["created_at"])
    return df


def set_outcome(db_path: str | Path, shot_id: int, outcome: str | None) -> None:
    with connect(db_path) as con:
        con.execute("UPDATE shots SET outcome = ? WHERE id = ?",
                    (outcome if outcome in OUTCOMES else None, shot_id))


def metric_vs_outcome(shots: pd.DataFrame, metrics: list[str] = METRIC_COLUMNS) -> pd.DataFrame:
    """For each metric: means for hits and misses, and the point-biserial correlation.

    `n_hit` and `n_miss` count measured shots only; `n_not_measured` counts labeled shots hidden as Not measured (D21),
    which are left out of the means and r.
    Positive r means larger values go with hits. With fewer than ~30 labeled shots
    per group, treat the numbers as hints, not conclusions.
    """
    labeled = shots[shots["outcome"].isin(OUTCOMES)] if not shots.empty else shots
    out = []
    for m in metrics:
        if m not in labeled:
            continue
        d = labeled[[m, "outcome"]].dropna()
        not_measured = int(labeled[m].isna().sum())
        hit = d[d["outcome"] == "hit"][m]
        miss = d[d["outcome"] == "miss"][m]
        r = p = np.nan
        if len(hit) >= 2 and len(miss) >= 2 and d[m].std() > 0:
            r, p = stats.pointbiserialr((d["outcome"] == "hit").astype(int), d[m])
        out.append({"metric": m, "n_hit": len(hit), "n_miss": len(miss), "n_not_measured": not_measured,
                    "mean_hit": hit.mean(), "mean_miss": miss.mean(), "r": r, "p_value": p})
    res = pd.DataFrame(out)
    if not res.empty:
        res = res.reindex(res["r"].abs().sort_values(ascending=False).index)
    return res
