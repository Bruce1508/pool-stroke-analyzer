"""Write a reliability report as JSON (for checks) and Markdown (for people). Numbers only."""

from __future__ import annotations

import json
from pathlib import Path


def _fmt(x) -> str:
    if x is None:
        return "-"
    if isinstance(x, dict):
        return f"{x['frames']:g} fr" if x["ms"] is None else f"{x['frames']:g} fr / {x['ms']:.1f} ms"
    return f"{x:.2f}"


def to_markdown(r: dict) -> str:
    s = r["settings"]
    lines = [
        f"# Reliability: {r['clip']}", "",
        f"**Verdict: {r['verdict']}**. {r['fps']:.0f} fps, {r['video_s']:.1f} s, clip sha256 `{r['clip_sha256']}`, "
        f"arm {s['arm']}, backend {s.get('backend', 'mediapipe')}, model {s['model']}, max_width {s['max_width']}, filter {s['filter']}.", "",
        "## Metrics (spread = max minus min across perturbations)", "",
        "| Metric | Threshold | Median spread | Worst spread | Shots measured | Status |", "|---|---|---|---|---|---|",
    ]
    for name, m in r["metrics"].items():
        lines.append(f"| `{name}` | {_fmt(m['threshold'])} | {_fmt(m.get('median_spread'))} | {_fmt(m.get('worst_spread'))} | {m['shots_measured']}/{m['shots_total']} | {m['status']} |")
    lines += ["", "## Perturbations", "", "| ID | Status | Shots | Pose s per video s |", "|---|---|---|---|"]
    for pid, p in r["perturbations"].items():
        if p["status"] != "run":
            lines.append(f"| `{pid}` | {p['status']}: {p['reason']} | - | - |")
        else:
            rt = "cached" if p["cached"] else _fmt(p["pose_s_per_video_s"])
            lines.append(f"| `{pid}` | run | {p['shots']} | {rt} |")
    if r["unmatched_shots"]:
        lines += ["", "## Shots that vanished or appeared", ""]
        lines += [f"- `{u['perturbation']}`: shot at {u['shot_time_s']} s {u['what']}" for u in r["unmatched_shots"]]
    j = r["jitter"]
    lines += ["", "## Jitter (in-stance frames outside strokes)", "",
              f"Elbow {_fmt(j['elbow_pct'])}% L, wrist {_fmt(j['wrist_pct'])}% L over {j['frames']} frames. "
              f"Target {j['target_pct']}% L: {'ok' if j['ok'] else 'not ok' if j['ok'] is False else 'not measured'}. Does not change the verdict."]
    return "\n".join(lines) + "\n"


def write_report(r: dict, out_dir: Path) -> tuple[Path, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    js, md = out_dir / f"{r['clip']}.json", out_dir / f"{r['clip']}.md"
    js.write_text(json.dumps(r, indent=2, sort_keys=True, allow_nan=False) + "\n")
    md.write_text(to_markdown(r))
    return js, md
