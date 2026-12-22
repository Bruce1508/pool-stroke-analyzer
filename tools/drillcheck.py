"""Check drill files, sessions and exports against schemas/ and the rules a JSON Schema cannot express.

Run `python -m tools.drillcheck [folder]` to check a drill library (default: drills/). Exit code 1 on any error.
"""
from __future__ import annotations

import json
import re
import sys
from datetime import datetime
from pathlib import Path

from jsonschema import Draft202012Validator, ValidationError, validators
from referencing import Registry, Resource

ROOT = Path(__file__).resolve().parent.parent
SCHEMAS = ROOT / "schemas"
SURFACE_X, SURFACE_Y = 8.0, 4.0  # playing surface in diamond units on every regulation table
RAILS = {"head", "foot", "left", "right"}
CUE_PLACEMENTS = {"fixed", "ball_in_hand", "behind_head_string"}


def _load(name: str) -> dict:
    return json.loads((SCHEMAS / f"{name}.schema.json").read_text(encoding="utf-8"))


def _whole_string_pattern(validator, pattern, instance, schema):
    """ECMAScript `$` (used by the web app) does not match before a final newline; Python's does. Require the match to end the string."""
    if validator.is_type(instance, "string"):
        m = re.search(pattern, instance)
        if m is None or (pattern.endswith("$") and m.end() != len(instance)):
            yield ValidationError(f"{instance!r} does not match {pattern!r}")


def _is_integer(checker, instance) -> bool:
    """JSON Schema counts 2.0 as an integer. File names (`@v2.json`) need a real integer, so reject floats on purpose."""
    return isinstance(instance, int) and not isinstance(instance, bool)


_Validator = validators.extend(
    Draft202012Validator,
    validators={"pattern": _whole_string_pattern},
    type_checker=Draft202012Validator.TYPE_CHECKER.redefine("integer", _is_integer),
)
_SCHEMA = {name: _load(name) for name in ("drill", "session", "export")}
_REGISTRY = Registry().with_resources((s["$id"], Resource.from_contents(s)) for s in _SCHEMA.values())
_VALIDATOR = {name: _Validator(s, registry=_REGISTRY) for name, s in _SCHEMA.items()}


def _reject_constant(name: str) -> float:
    raise ValueError(f"{name} is not valid JSON")


def _schema_errors(name: str, data: object) -> list[str]:
    errors = sorted(_VALIDATOR[name].iter_errors(data), key=lambda e: list(e.absolute_path))
    return [f"{'.'.join(map(str, e.absolute_path)) or '(root)'}: {e.message}" for e in errors]


def _zone_errors(zones: list[dict]) -> list[str]:
    out, seen = [], set()
    for z in zones:
        if z["id"] in seen:
            out.append(f"zones: duplicate zone id {z['id']}")
        seen.add(z["id"])
        if not (z["x0"] < z["x1"] and z["y0"] < z["y1"]):
            out.append(f"zones: empty zone {z['id']} (x0 < x1 and y0 < y1 required)")
        if min(z["x0"], z["y0"]) < 0 or max(z["x0"], z["x1"]) > SURFACE_X or max(z["y0"], z["y1"]) > SURFACE_Y:
            out.append(f"zones: zone {z['id']} is outside the playing surface")
    return out


def _ball_errors(d: dict, ball_ids: list[str]) -> list[str]:
    out = []
    for dup in sorted({b for b in ball_ids if ball_ids.count(b) > 1}):
        out.append(f"balls: duplicate ball id {dup}")
    for b in d["balls"]:
        frozen = b.get("frozen_to")
        if frozen is not None and (frozen == b["id"] or (frozen not in RAILS and frozen not in ball_ids)):
            out.append(f"balls: ball {b['id']} has frozen_to {frozen}, which is not a rail or another ball")
    if d["cue_ball"] == "fixed" and "cue" not in ball_ids:
        out.append("cue_ball: placement is fixed but there is no cue ball in balls")
    if d["cue_ball"] != "fixed" and "cue" in ball_ids:
        out.append(f"balls: cue ball listed but placement is {d['cue_ball']}")
    return out


def _reference_errors(d: dict, object_balls: set[str], zone_ids: set[str]) -> list[str]:
    out = []
    if d["cue_ball"] not in CUE_PLACEMENTS and d["cue_ball"] not in zone_ids:
        out.append(f"cue_ball: unknown zone {d['cue_ball']}, and not a placement either")
    if not d["targets"] and not d.get("cue_targets"):
        out.append("targets: a drill needs a target ball or a cue_targets zone")
    targeted = [t["ball"] for t in d["targets"]]
    for dup in sorted({b for b in targeted if targeted.count(b) > 1}):
        out.append(f"targets: ball {dup} has more than one target")
    for t in d["targets"]:
        if t["ball"] not in object_balls:
            out.append(f"targets: unknown ball {t['ball']}")
        if "zone" in t and t["zone"] not in zone_ids:
            out.append(f"targets: unknown zone {t['zone']}")
    for z in d.get("cue_targets", []):
        if z not in zone_ids:
            out.append(f"cue_targets: unknown zone {z}")
    if isinstance(d["order"], list):
        if len(set(d["order"])) != len(d["order"]):
            out.append("order: a ball appears twice")
        if not set(d["order"]) <= object_balls:
            out.append(f"order: unknown ball {sorted(set(d['order']) - object_balls)}")
    return out


def _level_errors(d: dict, ball_ids: list[str], zone_ids: set[str]) -> list[str]:
    """Progressive levels change only balls and zones that exist in the base layout."""
    out, mode = [], d["scoring"]["mode"]
    levels = d.get("levels")
    if mode != "progressive":
        if levels is not None or "progression" in d:
            out.append(f"levels: levels and progression are only for progressive scoring, not {mode}")
        return out
    if levels is None:
        return ["levels: progressive scoring needs levels"]
    if "progression" not in d:
        out.append("progression: progressive scoring needs a progression")
    elif d["progression"]["start"] > len(levels):
        out.append(f"progression.start: {d['progression']['start']} is beyond the last level {len(levels)}")
    if d["reset"] != "each_attempt":
        out.append("reset: progressive drills need reset each_attempt")
    labels = [lv["label"] for lv in levels]
    for dup in sorted({x for x in labels if labels.count(x) > 1}):
        out.append(f"levels: duplicate level label {dup}")
    layouts: dict[tuple, int] = {}
    for i, lv in enumerate(levels, start=1):
        moved_balls = [b["id"] for b in lv.get("balls", [])]
        moved_zones = [z["id"] for z in lv.get("zones", [])]
        for b in lv.get("balls", []):
            if b["id"] not in ball_ids:
                out.append(f"levels: level {i} moves unknown ball {b['id']}")
            frozen = b.get("frozen_to")
            if frozen is not None and (frozen == b["id"] or (frozen not in RAILS and frozen not in ball_ids)):
                out.append(f"levels: level {i} ball {b['id']} has frozen_to {frozen}, which is not a rail or another ball")
        for z in moved_zones:
            if z not in zone_ids:
                out.append(f"levels: level {i} changes unknown zone {z}")
        for dup in sorted({x for x in moved_balls + moved_zones if (moved_balls + moved_zones).count(x) > 1}):
            out.append(f"levels: level {i} changes {dup} more than once")
        out += [e.replace("zones:", f"levels: level {i}", 1) for e in _zone_errors(lv.get("zones", [])) if "duplicate zone id" not in e]
        key = _layout_key(d, lv)
        if key in layouts:
            out.append(f"levels: levels {layouts[key]} and {i} have the same layout")
        layouts.setdefault(key, i)
    return out


def _layout_key(d: dict, level: dict) -> tuple:
    """The layout a level plays: each level entry replaces the base entry with the same id. Compared by value, so 7 equals 7.0."""
    balls = {b["id"]: b for b in d["balls"]} | {b["id"]: b for b in level.get("balls", [])}
    zones = {z["id"]: z for z in d["zones"]} | {z["id"]: z for z in level.get("zones", [])}
    return tuple(frozenset(frozenset(e.items()) for e in m.values()) for m in (balls, zones))


def _outcome_errors(d: dict, zone_ids: set[str]) -> list[str]:
    scoring, targets = d["scoring"], d.get("cue_targets", [])
    target_ids = set(targets)
    table = scoring["points"]
    outcomes = {frozenset(keys) for keys in scoring["outcomes"]}
    out = []
    if len(outcomes) != len(scoring["outcomes"]):
        out.append("scoring: duplicate outcome (key order does not matter)")
    if set().union(*outcomes) != set(table):
        out.append("scoring: outcomes must use exactly the points table keys")
    if scoring.get("rotate_cue_targets"):
        if len(targets) < 2 or len(target_ids) != len(targets) or target_ids != zone_ids.intersection(table):
            out.append("scoring: rotation needs two or more distinct cue_targets covering all scored zones")
    for keys in scoring["outcomes"]:
        if not any(table.get(key) for key in keys):
            out.append(f"scoring: outcome {keys} needs a positive score")
        if len(target_ids.intersection(keys)) > 1:
            out.append(f"scoring: outcome {keys} includes multiple cue targets")
        # Each tap must leave a legal selection, starting from the empty set.
        if len(keys) > 1 and not any(frozenset(keys) - {key} in outcomes for key in keys):
            out.append(f"scoring: outcome {keys} cannot be reached one key at a time")
    return out


def _scoring_errors(d: dict, object_balls: set[str], zone_ids: set[str]) -> list[str]:
    out, mode = [], d["scoring"]["mode"]
    if mode == "run_until_miss":
        if "attempts" in d:
            out.append("attempts: run_until_miss drills have no attempts")
        if d["reset"] != "each_run":
            out.append("reset: run_until_miss needs reset each_run")
    else:
        if "attempts" not in d:
            out.append(f"attempts: {mode} needs attempts")
        if d["reset"] == "each_run":
            out.append("reset: each_run is only for run_until_miss")
    table = d["scoring"].get("points")
    if mode == "points" and not table:
        out.append("scoring: points scoring needs a points table")
    if mode != "points" and table is not None:
        out.append(f"scoring: a points table is only for points scoring, not {mode}")
    for key in sorted(set(table or {}) - object_balls - zone_ids):
        out.append(f"scoring: points table names unknown ball or zone {key}")
    if "outcomes" in d["scoring"]:
        out += _outcome_errors(d, zone_ids)
    return out


def check_drill(data: object) -> list[str]:
    """Schema errors, or if there are none, the cross-field rules of the drill contract."""
    errors = _schema_errors("drill", data)
    if errors:
        return errors
    assert isinstance(data, dict)
    ball_ids = [b["id"] for b in data["balls"]]
    object_balls = {b for b in ball_ids if b != "cue"}
    zone_ids = {z["id"] for z in data["zones"]}
    return (
        _zone_errors(data["zones"])
        + _ball_errors(data, ball_ids)
        + _reference_errors(data, object_balls, zone_ids)
        + _scoring_errors(data, object_balls, zone_ids)
        + _level_errors(data, ball_ids, zone_ids)
    )


def _times(data: dict, fields: tuple[str, ...]) -> tuple[dict[str, datetime], list[str]]:
    """Parse the timestamps the pattern accepted. The pattern allows day 31 in any month, so parsing can still fail."""
    parsed, errors = {}, []
    for f in fields:
        if f in data:
            try:
                parsed[f] = datetime.fromisoformat(data[f].replace("Z", "+00:00"))  # Python 3.10 does not read "Z"
            except ValueError:
                errors.append(f"{f}: not a real date")
    return parsed, errors


def check_session(data: object) -> list[str]:
    errors = _schema_errors("session", data)
    if errors:
        return errors
    assert isinstance(data, dict)
    t, errors = _times(data, ("started_at", "ended_at"))
    if not errors and "ended_at" in t and t["ended_at"] < t["started_at"]:
        errors.append("ended_at: earlier than started_at")
    return errors


def check_export(data: object) -> list[str]:
    errors = _schema_errors("export", data)
    if errors:
        return errors
    assert isinstance(data, dict)
    _, out = _times(data, ("exported_at",))
    if data["install_id"] not in data["install_ids"]:
        out.append("install_id: not listed in install_ids")
    ids = [s["id"] for s in data["sessions"]]
    for dup in sorted({i for i in ids if ids.count(i) > 1}):
        out.append(f"sessions: duplicate session id {dup}")
    for i, session in enumerate(data["sessions"]):  # needed: a $ref to the session schema uses the plain validator
        out += [f"sessions.{i}.{e}" for e in check_session(session)]
    return out


def check_library(folder: Path) -> list[str]:
    """Every drill file in `folder` and `folder/archive`, their names, and their versions."""
    if not folder.is_dir():
        return [f"{folder}: not a folder"]
    out: list[str] = []
    seen: dict[tuple[str, int], Path] = {}
    current: dict[str, int] = {}
    archived: list[tuple[str, int, Path]] = []
    files = [(p, False) for p in sorted(folder.glob("*.json"))] + [(p, True) for p in sorted((folder / "archive").glob("*.json"))]
    for path, in_archive in files:
        rel = path.relative_to(folder)
        try:
            data = json.loads(path.read_text(encoding="utf-8"), parse_constant=_reject_constant)
        except (UnicodeDecodeError, ValueError) as e:
            out.append(f"{rel}: not valid JSON ({e})")
            continue
        errors = check_drill(data)
        out += [f"{rel}: {e}" for e in errors]
        if errors:
            continue
        if not in_archive and data["scoring"]["mode"] == "points" and data["schema_version"] == 1:
            out.append(f"{rel}: current points drills need schema_version 2 with explicit outcomes")
        key = (data["id"], data["version"])
        expected = f"{key[0]}@v{key[1]}.json" if in_archive else f"{key[0]}.json"
        if path.name != expected:
            out.append(f"{rel}: file name must be {expected}")
        if key in seen:
            out.append(f"{rel}: same id and version as {seen[key].relative_to(folder)}")
        seen[key] = path
        if in_archive:
            archived.append((*key, rel))
        else:
            current[key[0]] = key[1]
    for drill_id, version, rel in archived:
        if drill_id in current and version > current[drill_id]:
            out.append(f"{rel}: archived version {version} is newer than the current version {current[drill_id]}")
    return out


def main(argv: list[str]) -> int:
    folder = Path(argv[0]) if argv else ROOT / "drills"
    errors = check_library(folder)
    for e in errors:
        print(e)
    print(f"{len(errors)} error(s) in {folder}")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
