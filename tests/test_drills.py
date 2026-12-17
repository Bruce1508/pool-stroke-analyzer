"""Drill, session and export contracts (D35, PRD R11 and R16, docs/ARCHITECTURE.md Drill contract)."""
import copy
import json
from pathlib import Path

import pytest

from tools.drillcheck import check_drill, check_export, check_library, check_session

ROOT = Path(__file__).resolve().parent.parent


def made_drill():
    return {
        "schema_version": 1,
        "id": "straight-in-test",
        "version": 1,
        "title": "Straight-in test drill",
        "level": "beginner",
        "tables": [7, 8, 9],
        "zones": [],
        "balls": [{"id": "cue", "x": 2.0, "y": 2.0}, {"id": "1", "x": 6.0, "y": 2.0}],
        "cue_ball": "fixed",
        "targets": [{"ball": "1", "pocket": "foot_left"}],
        "order": "any",
        "reset": "each_attempt",
        "attempts": 10,
        "scoring": {"mode": "made_of_attempts"},
        "instructions": "Shoot the 1 ball into the foot left corner.",
        "author": "Test Author",
        "source": "Written for this project",
        "licence": "CC-BY-4.0",
    }


def points_drill():
    d = made_drill()
    d.update(
        id="position-test",
        zones=[{"id": "A", "x0": 6.0, "y0": 1.0, "x1": 7.0, "y1": 3.0}],
        cue_ball="ball_in_hand",
        balls=[{"id": "1", "x": 7.0, "y": 0.0, "frozen_to": "right"}],
        targets=[{"ball": "1", "pocket": "any_pocket"}],
        cue_targets=["A"],
        scoring={"mode": "points", "points": {"1": 1, "A": 2}},
    )
    return d


def run_drill():
    d = made_drill()
    d.update(
        id="run-test",
        balls=[{"id": str(i), "x": 1.0 + i * 0.5, "y": 1.5} for i in range(1, 6)],
        cue_ball="ball_in_hand",
        targets=[{"ball": str(i), "pocket": "any_pocket"} for i in range(1, 6)],
        order=["1", "2", "3", "4", "5"],
        reset="each_run",
        scoring={"mode": "run_until_miss"},
    )
    del d["attempts"]
    return d


@pytest.mark.parametrize("make", [made_drill, points_drill, run_drill])
def test_valid_drills_of_every_scoring_mode_pass(make):
    assert check_drill(make()) == []


def broken(make, change):
    d = copy.deepcopy(make())
    change(d)
    return d


def set_(key, value):
    return lambda d: d.__setitem__(key, value)


CASES = [
    ("schema_version", set_("schema_version", 2), made_drill),
    ("licence", set_("licence", "MIT"), made_drill),
    ("licence", lambda d: d.pop("licence"), made_drill),
    ("author", set_("author", ""), made_drill),
    ("Additional properties", set_("colour", "red"), made_drill),
    ("8.5", lambda d: d["balls"][1].__setitem__("x", 8.5), made_drill),
    ("-0.1", lambda d: d["balls"][1].__setitem__("y", -0.1), made_drill),
    ("duplicate ball id", lambda d: d["balls"].append({"id": "1", "x": 5.0, "y": 1.0}), made_drill),
    ("cue ball listed", lambda d: d["balls"].append({"id": "cue", "x": 1.0, "y": 1.0}), points_drill),
    ("no cue ball", lambda d: d.__setitem__("balls", [d["balls"][1]]), made_drill),
    ("unknown ball", lambda d: d["targets"].append({"ball": "9", "pocket": "head_left"}), made_drill),
    ("target the cue ball", lambda d: d["targets"].append({"ball": "cue", "pocket": "head_left"}), made_drill),
    ("unknown zone", lambda d: d["targets"].__setitem__(0, {"ball": "1", "zone": "Z"}), made_drill),
    ("unknown zone", set_("cue_targets", ["Z"]), points_drill),
    ("unknown zone", set_("cue_ball", "Z"), points_drill),
    ("outside the playing surface", lambda d: d["zones"].__setitem__(0, {"id": "A", "x0": 6.0, "y0": 1.0, "x1": 9.0, "y1": 3.0}), points_drill),
    ("empty zone", lambda d: d["zones"].__setitem__(0, {"id": "A", "x0": 7.0, "y0": 1.0, "x1": 6.0, "y1": 3.0}), points_drill),
    ("duplicate zone id", lambda d: d["zones"].append({"id": "A", "x0": 1.0, "y0": 1.0, "x1": 2.0, "y1": 2.0}), points_drill),
    ("frozen_to", lambda d: d["balls"][0].__setitem__("frozen_to", "7"), points_drill),
    ("frozen_to", lambda d: d["balls"][0].__setitem__("frozen_to", "1"), points_drill),
    ("points table", lambda d: d["scoring"].pop("points"), points_drill),
    ("points table", lambda d: d["scoring"]["points"].__setitem__("Q", 3), points_drill),
    ("attempts", set_("attempts", 5), run_drill),
    ("each_run", set_("reset", "each_attempt"), run_drill),
    ("attempts", lambda d: d.pop("attempts"), made_drill),
    ("each_run", set_("reset", "each_run"), made_drill),
    ("order", set_("order", ["1", "1", "2", "3", "4"]), run_drill),
    ("order", set_("order", ["1", "2", "3", "4", "9"]), run_drill),
    ("tables", set_("tables", [6]), made_drill),
    ("id", set_("id", "Bad Id"), made_drill),
]


@pytest.mark.parametrize("expected, change, make", CASES, ids=[f"{i}-{c[0]}" for i, c in enumerate(CASES)])
def test_each_broken_drill_is_rejected_with_a_named_reason(expected, change, make):
    errors = check_drill(broken(make, change))
    assert errors, "a broken drill passed"
    assert any(expected in e for e in errors), errors


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data), encoding="utf-8")


def test_library_accepts_current_and_archived_versions(tmp_path):
    d = made_drill()
    write(tmp_path / "straight-in-test.json", {**d, "version": 2})
    write(tmp_path / "archive" / "straight-in-test@v1.json", d)
    assert check_library(tmp_path) == []


def test_library_rejects_a_file_name_that_does_not_match_the_id(tmp_path):
    write(tmp_path / "other-name.json", made_drill())
    assert any("file name" in e for e in check_library(tmp_path))


def test_library_rejects_an_archive_name_that_does_not_match_id_and_version(tmp_path):
    write(tmp_path / "archive" / "straight-in-test@v2.json", made_drill())
    assert any("file name" in e for e in check_library(tmp_path))


def test_library_rejects_the_same_id_and_version_twice(tmp_path):
    d = made_drill()
    write(tmp_path / "straight-in-test.json", d)
    write(tmp_path / "archive" / "straight-in-test@v1.json", d)
    assert any("same id and version" in e for e in check_library(tmp_path))


def test_library_rejects_an_archived_version_newer_than_the_current_one(tmp_path):
    d = made_drill()
    write(tmp_path / "straight-in-test.json", d)
    write(tmp_path / "archive" / "straight-in-test@v3.json", {**d, "version": 3})
    assert any("newer" in e for e in check_library(tmp_path))


def test_library_reports_a_file_that_is_not_json(tmp_path):
    (tmp_path / "bad.json").write_text("{not json", encoding="utf-8")
    assert any("not valid JSON" in e for e in check_library(tmp_path))


def test_the_committed_drill_library_is_valid():
    assert check_library(ROOT / "drills") == []


def session():
    return {
        "schema_version": 1,
        "id": "0f8c1a52-5b5c-4b0e-9a55-0c8f1e2a3b4c",
        "drill_id": "straight-in-test",
        "drill_version": 1,
        "started_at": "2026-12-17T19:05:00-05:00",
        "ended_at": "2026-12-17T19:20:00-05:00",
        "attempts": [{"t_ms": 0, "made": True}, {"t_ms": 41000, "made": False, "note": "cut it thin"}],
        "score": 1,
    }


def test_a_valid_session_and_export_pass():
    assert check_session(session()) == []
    export = {
        "schema_version": 1,
        "exported_at": "2026-12-17T20:00:00Z",
        "install_ids": ["7d3f0e1c-9a2b-4c5d-8e6f-1a2b3c4d5e6f"],
        "stats_enabled": False,
        "sessions": [session()],
    }
    assert check_export(export) == []


@pytest.mark.parametrize(
    "change",
    [
        set_("id", "not-a-uuid"),
        set_("started_at", "2026-12-17T19:05:00"),
        lambda s: s["attempts"][0].__setitem__("t_ms", -1),
        lambda s: s["attempts"][0].__setitem__("run", 0),
        lambda s: s["attempts"][1].__setitem__("note", "x" * 201),
        set_("drill_version", 0),
        set_("extra", 1),
    ],
    ids=["uuid", "offset", "t_ms", "run", "note", "version", "extra"],
)
def test_a_broken_session_is_rejected(change):
    assert check_session(broken(session, change))


def test_an_export_with_a_broken_session_is_rejected():
    export = {"schema_version": 1, "exported_at": "2026-12-17T20:00:00Z", "install_ids": [], "stats_enabled": False, "sessions": [broken(session, set_("id", "x"))]}
    assert check_export(export)


def test_cli_exit_code_follows_the_errors(tmp_path, capsys):
    from tools.drillcheck import main

    assert main([str(tmp_path)]) == 0
    write(tmp_path / "x.json", {"schema_version": 1})
    assert main([str(tmp_path)]) == 1
    assert "required property" in capsys.readouterr().out
