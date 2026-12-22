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
        balls=[{"id": "1", "x": 7.0, "y": 0.0, "frozen_to": "left"}],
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


def zone_drill():
    """Covers the valid paths the other drills miss: a zone as cue ball placement, a zone target, a ball frozen to a ball."""
    d = made_drill()
    d.update(
        id="zone-test",
        zones=[{"id": "start", "x0": 0.5, "y0": 0.5, "x1": 2.0, "y1": 3.5}, {"id": "goal", "x0": 6.0, "y0": 0.0, "x1": 8.0, "y1": 4.0}],
        cue_ball="start",
        balls=[{"id": "1", "x": 4.0, "y": 2.0}, {"id": "2", "x": 4.1, "y": 2.0, "frozen_to": "1"}],
        targets=[{"ball": "1", "zone": "goal"}, {"ball": "2", "pocket": "side_left"}],
    )
    return d


def lag_drill():
    """A cue-ball-only drill: no object ball target, only a cue target zone, cue ball behind the head string."""
    d = made_drill()
    d.update(
        id="lag-test",
        zones=[{"id": "rail", "x0": 0.0, "y0": 0.0, "x1": 0.5, "y1": 4.0}],
        cue_ball="behind_head_string",
        balls=[],
        targets=[],
        cue_targets=["rail"],
    )
    return d


def progressive_drill():
    """Draw distance ladder: the cue ball moves one diamond farther back per level (progressive practice, Bob Jewett)."""
    d = made_drill()
    d.update(
        id="draw-ladder-test",
        level="intermediate",
        zones=[{"id": "back", "x0": 0.0, "y0": 0.0, "x1": 1.0, "y1": 4.0}],
        balls=[{"id": "cue", "x": 7.0, "y": 3.5}, {"id": "1", "x": 7.8, "y": 3.8}],
        cue_targets=["back"],
        scoring={"mode": "progressive"},
        levels=[
            {"label": "1 diamond"},
            {"label": "2 diamonds", "balls": [{"id": "cue", "x": 6.0, "y": 3.5}]},
            {"label": "3 diamonds", "balls": [{"id": "cue", "x": 5.0, "y": 3.5}], "zones": [{"id": "back", "x0": 0.0, "y0": 0.0, "x1": 2.0, "y1": 4.0}]},
        ],
        progression={"start": 1, "up_on_make": 1, "down_on_miss": 1},
        attempts=15,
    )
    return d


def ladder(n):
    """n progressive levels, the cue ball 0.1 diamond farther back on each."""
    return [{"label": f"step {i}", "balls": [{"id": "cue", "x": round(7.0 - 0.1 * i, 1), "y": 3.5}]} for i in range(n)]


@pytest.mark.parametrize("make", [made_drill, points_drill, run_drill, zone_drill, lag_drill, progressive_drill])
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
    ("targets.1.ball", lambda d: d["targets"].append({"ball": "cue", "pocket": "head_left"}), made_drill),
    ("more than one target", lambda d: d["targets"].append({"ball": "1", "pocket": "head_left"}), made_drill),
    ("needs a target", set_("cue_targets", []), lag_drill),
    ("needs a target", set_("targets", []), made_drill),
    ("targets.0", lambda d: d["targets"].__setitem__(0, {"ball": "1", "pocket": "foot_middle"}), made_drill),
    ("targets.0", lambda d: d["targets"].__setitem__(0, {"ball": "1", "pocket": "foot_left", "zone": "A"}), points_drill),
    ("zones.0.id", lambda d: d["zones"].__setitem__(0, {"id": "1", "x0": 6.0, "y0": 1.0, "x1": 7.0, "y1": 3.0}), points_drill),
    ("zones.0.id", lambda d: d["zones"].__setitem__(0, {"id": "fixed", "x0": 6.0, "y0": 1.0, "x1": 7.0, "y1": 3.0}), points_drill),
    ("zones.0.id", lambda d: d["zones"].__setitem__(0, {"id": "A\n", "x0": 6.0, "y0": 1.0, "x1": 7.0, "y1": 3.0}), points_drill),
    ("outside the playing surface", lambda d: d["zones"].__setitem__(0, {"id": "A", "x0": -0.5, "y0": 1.0, "x1": 7.0, "y1": 3.0}), points_drill),
    ("outside the playing surface", lambda d: d["zones"].__setitem__(0, {"id": "A", "x0": 6.0, "y0": 1.0, "x1": 7.0, "y1": 4.5}), points_drill),
    ("balls.0.frozen_to", lambda d: d["balls"][0].__setitem__("frozen_to", "cushion"), points_drill),
    ("scoring", lambda d: d["scoring"].__setitem__("points", {"1": 1}), made_drill),
    ("points table", lambda d: d["scoring"].__setitem__("points", {}), points_drill),
    ("version", set_("version", 2.0), made_drill),
    ("attempts", set_("attempts", 10.0), made_drill),
    ("order", set_("order", "all"), run_drill),
    ("levels", lambda d: d.pop("levels"), progressive_drill),
    ("levels", lambda d: d.__setitem__("levels", d["levels"][:1]), progressive_drill),
    ("only for progressive", set_("levels", [{"label": "a"}, {"label": "b", "balls": [{"id": "1", "x": 5.0, "y": 2.0}]}]), made_drill),
    ("progression", lambda d: d.pop("progression"), progressive_drill),
    ("only for progressive", set_("progression", {"start": 1, "up_on_make": 1, "down_on_miss": 1}), made_drill),
    ("progression.start", lambda d: d["progression"].__setitem__("start", 4), progressive_drill),
    ("progression.up_on_make", lambda d: d["progression"].__setitem__("up_on_make", 0), progressive_drill),
    ("progression.down_on_miss", lambda d: d["progression"].__setitem__("down_on_miss", 4), progressive_drill),
    ("progression.start", lambda d: d["progression"].__setitem__("start", 0), progressive_drill),
    ("progression.up_on_make", lambda d: d["progression"].__setitem__("up_on_make", 4), progressive_drill),
    ("progression.down_on_miss", lambda d: d["progression"].__setitem__("down_on_miss", 0), progressive_drill),
    ("is too long", lambda d: d.__setitem__("levels", ladder(21)), progressive_drill),
    ("attempts", lambda d: d.pop("attempts"), progressive_drill),
    ("each_attempt", set_("reset", "never"), progressive_drill),
    ("unknown ball", lambda d: d["levels"][1]["balls"].append({"id": "9", "x": 1.0, "y": 1.0}), progressive_drill),
    ("unknown zone", lambda d: d["levels"][2]["zones"].__setitem__(0, {"id": "front", "x0": 7.0, "y0": 0.0, "x1": 8.0, "y1": 4.0}), progressive_drill),
    ("outside the playing surface", lambda d: d["levels"][2]["zones"].__setitem__(0, {"id": "back", "x0": 0.0, "y0": 0.0, "x1": 9.0, "y1": 4.0}), progressive_drill),
    ("empty zone", lambda d: d["levels"][2]["zones"].__setitem__(0, {"id": "back", "x0": 2.0, "y0": 0.0, "x1": 1.0, "y1": 4.0}), progressive_drill),
    ("levels.1.balls.0.x", lambda d: d["levels"][1]["balls"][0].__setitem__("x", 8.5), progressive_drill),
    ("duplicate level label", lambda d: d["levels"][1].__setitem__("label", "1 diamond"), progressive_drill),
    ("same layout", lambda d: d["levels"].append({"label": "4 diamonds"}), progressive_drill),
    ("same layout", lambda d: d["levels"][1]["balls"][0].__setitem__("x", 7.0), progressive_drill),
    ("same layout", lambda d: d["levels"][1]["balls"][0].__setitem__("x", 7), progressive_drill),
    ("more than once", lambda d: d["levels"][2]["zones"].append({"id": "back", "x0": 0.0, "y0": 0.0, "x1": 3.0, "y1": 4.0}), progressive_drill),
    ("frozen_to", lambda d: d["levels"][1]["balls"][0].__setitem__("frozen_to", "cue"), progressive_drill),
    ("frozen_to", lambda d: d["levels"][1]["balls"][0].__setitem__("frozen_to", "9"), progressive_drill),
    ("more than once", lambda d: d["levels"][1]["balls"].append({"id": "cue", "x": 6.5, "y": 3.5}), progressive_drill),
    ("unknown zone", lambda d: d["targets"].__setitem__(0, {"ball": "1", "zone": "Z"}), made_drill),
    ("unknown zone", set_("cue_targets", ["Z"]), points_drill),
    ("unknown zone", set_("cue_ball", "nowhere"), zone_drill),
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


def rotating_points_drill():
    d = points_drill()
    d.update(schema_version=2, version=2, cue_targets=["A", "B"])
    d["zones"].append({"id": "B", "x0": 2.0, "y0": 1.0, "x1": 3.0, "y1": 2.0})
    d["scoring"].update(points={"1": 1, "A": 2, "B": 1},
                        outcomes=[["1"], ["1", "A"], ["1", "B"]], rotate_cue_targets=True)
    return d


def test_points_library_keeps_v1_only_in_archive(tmp_path):
    old = points_drill()
    path = tmp_path / "position-test.json"
    write(path, old)
    assert any("schema_version" in e for e in check_library(tmp_path))
    write(tmp_path / "archive" / "position-test@v1.json", old)
    current = rotating_points_drill()
    write(path, current)
    assert check_library(tmp_path) == []


def test_points_outcomes_allow_rotating_and_fixed_targets():
    current = rotating_points_drill()
    assert check_drill(current) == []
    del current["scoring"]["rotate_cue_targets"]
    assert check_drill(current) == []


@pytest.mark.parametrize("change", [
    lambda d: d["scoring"].pop("outcomes"),
    lambda d: d["scoring"].pop("points"),
    lambda d: d["scoring"].update(mode="made_of_attempts"),
    lambda d: d["scoring"].update(outcomes=[]),
    lambda d: d["scoring"]["outcomes"].append([]),
    lambda d: d["scoring"]["outcomes"].append(["1", "1"]),
    lambda d: d["scoring"]["outcomes"].append(["A", "1"]),
    lambda d: d["scoring"]["outcomes"].append(["unknown"]),
    lambda d: d["scoring"]["outcomes"].append(["1", "A", "B"]),
    lambda d: d["scoring"]["outcomes"].pop(),
    lambda d: d["scoring"]["outcomes"].pop(0),
    lambda d: d["scoring"]["points"].update({"1": 0}),
    lambda d: d["scoring"].update(rotate_cue_targets=False),
    lambda d: d.update(cue_targets=["A"]),
    lambda d: d.update(cue_targets=["A", "A"]),
    lambda d: d.update(schema_version=1),
])
def test_invalid_points_outcomes_are_rejected(change):
    assert check_drill(broken(rotating_points_drill, change))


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


def test_library_rejects_nan_and_infinity(tmp_path):
    text = json.dumps(made_drill()).replace('"x": 2.0', '"x": NaN')
    (tmp_path / "straight-in-test.json").write_text(text, encoding="utf-8")
    assert any("NaN is not valid JSON" in e for e in check_library(tmp_path))


def test_library_reports_a_top_level_array_and_a_file_that_is_not_utf8(tmp_path):
    (tmp_path / "a.json").write_text("[1, 2]", encoding="utf-8")
    (tmp_path / "b.json").write_bytes(b"\xff\xfe\x00")
    errors = check_library(tmp_path)
    assert any(e.startswith("a.json: (root)") and "object" in e for e in errors)
    assert any(e.startswith("b.json: not valid JSON") for e in errors)


def test_library_rejects_a_missing_folder(tmp_path):
    assert check_library(tmp_path / "nope") == [f"{tmp_path / 'nope'}: not a folder"]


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


INSTALL = "7d3f0e1c-9a2b-4c5d-8e6f-1a2b3c4d5e6f"


def export():
    return {
        "schema_version": 1,
        "exported_at": "2026-12-17T20:00:00.123Z",
        "install_id": INSTALL,
        "install_ids": [INSTALL],
        "stats_enabled": False,
        "sessions": [session()],
    }


def test_a_valid_session_and_export_pass():
    assert check_session(session()) == []
    assert check_export(export()) == []


def test_a_progressive_drill_may_have_20_levels_and_steps_of_3():
    d = progressive_drill()
    d["levels"] = ladder(20)
    d["progression"].update(up_on_make=3, down_on_miss=3)
    assert check_drill(d) == []


def test_progressive_levels_may_differ_only_in_a_zone():
    d = progressive_drill()
    d["levels"] = [{"label": "wide"}, {"label": "narrow", "zones": [{"id": "back", "x0": 0.0, "y0": 0.0, "x1": 0.5, "y1": 4.0}]}]
    assert check_drill(d) == []


def test_a_progressive_drill_may_start_at_its_last_level():
    d = progressive_drill()
    d["progression"]["start"] = len(d["levels"])
    assert check_drill(d) == []


@pytest.mark.parametrize("frozen", ["left", "1"])
def test_a_level_ball_may_be_frozen_to_a_rail_or_a_base_ball(frozen):
    d = progressive_drill()
    d["levels"][1]["balls"][0]["frozen_to"] = frozen
    assert check_drill(d) == []


def test_a_session_level_of_20_is_valid():
    s = session()
    s["attempts"][0]["level"] = 20
    assert check_session(s) == []


def test_a_session_level_above_20_is_rejected():
    s = session()
    s["attempts"][0]["level"] = 21
    assert any("attempts.0.level" in e for e in check_session(s))


def test_a_progressive_session_records_the_level_of_each_attempt():
    s = session()
    s["attempts"] = [{"t_ms": 0, "made": True, "level": 1}, {"t_ms": 30000, "made": False, "level": 2}]
    assert check_session(s) == []


def test_a_session_without_end_and_score_is_valid():
    s = session()
    del s["ended_at"], s["score"]
    assert check_session(s) == []


@pytest.mark.parametrize(
    "expected, change",
    [
        ("install_id", lambda e: e.pop("install_id")),
        ("install_id", set_("install_ids", [])),
        ("install_ids", set_("install_ids", [INSTALL, INSTALL])),
        ("install_ids", set_("install_ids", [INSTALL, "7d3f0e1c-9a2b-1c5d-8e6f-1a2b3c4d5e6f"])),
        ("stats_enabled", lambda e: e.pop("stats_enabled")),
        ("duplicate session id", lambda e: e["sessions"].append(session())),
        ("exported_at", set_("exported_at", "2026-13-45T25:61:99+99:99")),
        ("exported_at: not a real date", set_("exported_at", "2026-02-30T20:00:00Z")),
        ("sessions.0", lambda e: e["sessions"][0].__setitem__("ended_at", "2026-12-17T19:00:00-05:00")),
    ],
    ids=["no-current", "current-not-listed", "dup-ids", "not-v4", "no-stats", "dup-session", "bad-date", "feb30", "ended-early"],
)
def test_a_broken_export_is_rejected(expected, change):
    errors = check_export(broken(export, change))
    assert any(expected in e for e in errors), errors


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
        set_("id", "0f8c1a52-5b5c-4b0e-9a55-0c8f1e2a3b4c\n"),
        set_("started_at", "2026-12-17T19:05:00z"),
        set_("ended_at", "2026-12-17T19:00:00-05:00"),
        set_("drill_version", 1.0),
        set_("started_at", "2026-02-30T19:05:00-05:00"),
        set_("ended_at", "2026-02-30T19:05:00-05:00"),
        set_("started_at", "2026-12-17T19:05:00.5-05:00"),
        lambda s: s["attempts"][0].__setitem__("level", 0),
    ],
    ids=["uuid", "offset", "t_ms", "run", "note", "version", "extra", "newline", "lower-z", "ended-early", "float-version", "feb30-start", "feb30-end", "one-digit-fraction", "level-zero"],
)
def test_a_broken_session_is_rejected(change):
    assert check_session(broken(session, change))


def test_an_export_with_a_broken_session_is_rejected():
    assert check_export(broken(export, lambda e: e["sessions"].__setitem__(0, broken(session, set_("id", "x")))))


def test_cli_exit_code_follows_the_errors(tmp_path, capsys):
    from tools.drillcheck import main

    assert main([str(tmp_path)]) == 0
    write(tmp_path / "x.json", {"schema_version": 1})
    assert main([str(tmp_path)]) == 1
    assert "required property" in capsys.readouterr().out
