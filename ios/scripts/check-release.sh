#!/bin/zsh
# Builds Release for the simulator and fails if the app contains anything private.
# Usage: ios/scripts/check-release.sh <build folder> <private study.json>
# The words to look for are read from the private study at run time, so this file names none of them.
set -euo pipefail
here=${0:A:h}
build=${1:?usage: check-release.sh <build folder> <private study.json>}
study=${2:?usage: check-release.sh <build folder> <private study.json>}

xcodebuild build -quiet -project "$here/../StrokeLab.xcodeproj" -scheme StrokeLab -configuration Release \
  -destination 'generic/platform=iOS Simulator' -derivedDataPath "$build" CODE_SIGNING_ALLOWED=NO

python3 - "$here/../StrokeLab" "$build/Build/Products/Release-iphonesimulator/StrokeLab.app" "$study" <<'PY'
import json
import math
import pathlib
import subprocess
import sys

source, app, study = map(pathlib.Path, sys.argv[1:])
files = [path for path in app.rglob("*") if path.is_file()]
problems = []

# Only these files belong in the app. Anything else, whatever its type, is a finding.
expected = ["StrokeLab", "Info.plist", "PkgInfo", "Assets.car", "AppIcon60x60@2x.png", "AppIcon76x76@2x~ipad.png", "example.practice.json"]
names = [str(path.relative_to(app)) for path in files]
problems += [f"unexpected file {name}" for name in names if name not in expected]
problems += [f"missing file {item}" for item in expected if item not in names]
catalog = json.loads(subprocess.check_output(["xcrun", "assetutil", "--info", str(app / "Assets.car")]))
assets = {item["Name"] for item in catalog if "Name" in item}
problems += [f"unexpected asset {name}" for name in sorted(assets - {"AccentColor", "AppIcon"})]

# The Debug-only override must not be compiled in. The first check notices when it is renamed.
override = {"LocalStudy", "STROKELAB_LOCAL_STUDY"}
library = (source / "StudyLibrary.swift").read_text()
problems += [f"{word} is no longer the override's name" for word in sorted(override) if word not in library]

data = json.loads(study.read_text())


def positions(study):
    points = [case[key] for case in study["cases"] for key in ("cueStart", "cueReference")]
    points += [ball["position"] for case in study["cases"] for ball in case["objects"]]
    return {(point["x"], point["y"]) for point in points}


# Within half a ball is the same position, so rounding a private one to a decimal does not hide it.
example = positions(json.loads((app / "example.practice.json").read_text()))
shared = {point for point in example if any(math.dist(point, other) < 0.09 for other in positions(data))}
problems += [f"the example shares the position {point} with the private study" for point in sorted(shared)]

values = [data.get(key) for key in ("id", "videoId", "event")]
values += [name for player in data.get("players") or [] for name in (player, player.split()[-1])]
values += [case.get(key) for case in data["cases"] for key in ("id", "prompt")]
private = {value for value in values if value}

# The compiler can store a short string as instructions, so the source is searched too.
places = [(path, override | private) for path in files]
places += [(path, private) for path in source.rglob("*") if path.is_file()]
for path, words in places:
    content = path.read_bytes()
    texts = [content.decode(encoding, "ignore").casefold() for encoding in ("utf-8", "utf-16-le")]
    problems += [f"{path.name} contains {word!r}" for word in sorted(words) if any(word.casefold() in text for text in texts)]

print(f"checked {len(files)} app files, {len(assets)} assets and the source for {len(override | private)} words")
print("\n".join(problems) or "PASS")
sys.exit(bool(problems))
PY
