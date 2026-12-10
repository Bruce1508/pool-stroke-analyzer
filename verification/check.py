"""Executable baseline. Scope: pytest and synthetic CLI, not real-video accuracy."""
from __future__ import annotations
import csv
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import tempfile
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[1]

def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)

def identity():
    sha = git("rev-parse", "HEAD").decode().strip()
    h = hashlib.sha256(git("diff", "--binary", "HEAD", "--"))
    for raw in sorted(git("ls-files", "--others", "--exclude-standard", "-z").split(b"\0")):
        if not raw:
            continue
        path = ROOT / os.fsdecode(raw)
        h.update(raw + b"\0")
        if path.is_symlink():
            h.update(os.fsencode(os.readlink(path)))
        elif path.is_file():
            with path.open("rb") as handle:
                for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                    h.update(chunk)
    return {"sha": sha, "diff_fingerprint": h.hexdigest()}

def run_check(name, args, evidence):
    record = {"id": name, "command": args}
    try:
        proc = subprocess.run(args, cwd=ROOT, env={**os.environ, "MPLBACKEND": "Agg"},
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=600)
        log = evidence / (name + ".log")
        log.write_bytes(proc.stdout)
        record.update(exit_code=proc.returncode, status="PASS" if proc.returncode == 0 else "FAIL", log=log.name)
    except (OSError, subprocess.TimeoutExpired) as exc:
        record.update(status="BLOCKED", reason=str(exc))
    print(name, record["status"], flush=True)
    return record

def inspect_demo(out):
    import cv2
    with (out / "shots.csv").open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    if len(rows) != 2:
        raise ValueError(f"Expected two synthetic demo shots, got {len(rows)}")
    for filename in ("synthetic.mp4", "overlay.mp4", "keypoints_raw.csv", "config.json"):
        if not (out / filename).is_file() or not (out / filename).stat().st_size:
            raise ValueError(f"Missing or empty {filename}")
    if len(list(out.glob("shot_*.png"))) != 2:
        raise ValueError("Expected two shot charts")
    cap = cv2.VideoCapture(str(out / "overlay.mp4"))
    try:
        ok, frame = cap.read()
        if not ok or frame is None or not frame.size:
            raise ValueError("Overlay cannot be decoded")
    finally:
        cap.release()
    return {"id": "demo-artifacts", "status": "PASS", "shots": len(rows), "overlay_first_frame_decoded": True}

def main():
    before = identity()
    evidence = Path(tempfile.mkdtemp(prefix="run-", dir=(ROOT / ".stroke-evidence").resolve()))
    report = {"candidate": before, "time_utc": datetime.now(timezone.utc).isoformat(),
              "python": sys.version, "platform": platform.platform(), "scope": "synthetic baseline only", "checks": []}
    checks = report["checks"]
    checks.append(run_check("pytest", [sys.executable, "-m", "pytest", "-ra"], evidence))
    out = evidence / "demo"
    checks.append(run_check("synthetic-demo", [sys.executable, "-m", "strokelab", "demo", "--out", str(out)], evidence))
    if checks[-1]["status"] == "PASS":
        try:
            checks.append(inspect_demo(out))
        except Exception as exc:
            checks.append({"id": "demo-artifacts", "status": "FAIL", "reason": str(exc)})
    else:
        checks.append({"id": "demo-artifacts", "status": "BLOCKED", "reason": "Demo did not complete"})
    after = identity()
    if before != after:
        checks.append({"id": "candidate-identity", "status": "FAIL", "reason": "Source changed during run"})
    statuses = {c["status"] for c in checks}
    report["status"] = "FAIL" if "FAIL" in statuses else "BLOCKED" if "BLOCKED" in statuses else "PASS"
    report["not_verified"] = ["real pose pipeline", "browser user journeys", "scientific accuracy", "independent code review"]
    (evidence / "report.json").write_text(json.dumps(report, indent=2) + "\n")
    print(f"Baseline {report['status']}: {evidence / 'report.json'}")
    return 0 if report["status"] == "PASS" else 1

if __name__ == "__main__":
    (ROOT / ".stroke-evidence").mkdir(exist_ok=True)
    raise SystemExit(main())
