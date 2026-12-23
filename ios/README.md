# StrokeLab for iPhone

A native SwiftUI pilot (D50). One screen, one decision: look at the table, place the cue ball where you would leave it, compare with a reference position, then retry or move on.

The app works offline, has no dependencies, asks for no permission and stores nothing. It ships with two invented practice positions. They were not physically tested.

## Run

Needs Xcode 16.4 or later and an iOS 17 or later iPhone simulator.

Open `ios/StrokeLab.xcodeproj`, pick an iPhone simulator and press Run. From the command line:

```bash
xcrun simctl list devices available          # pick a UDID
UDID=<udid>
xcrun simctl boot $UDID; open -a Simulator
xcodebuild build -project ios/StrokeLab.xcodeproj -scheme StrokeLab \
  -destination "id=$UDID" -derivedDataPath .stroke-evidence/ios/DerivedData
xcrun simctl install $UDID .stroke-evidence/ios/DerivedData/Build/Products/Debug-iphonesimulator/StrokeLab.app
xcrun simctl launch $UDID io.github.bruce1508.strokelab
```

To run on a real iPhone, choose your team under Signing & Capabilities in Xcode. Do not commit that change.

If Xcode lists no simulators although a runtime is installed, the SDK and runtime builds differ. `xcrun simctl runtime match list` shows the mismatch and `xcrun simctl runtime match set` fixes it.

## Test

```bash
xcodebuild test -project ios/StrokeLab.xcodeproj -scheme StrokeLab \
  -destination "id=$UDID" -derivedDataPath .stroke-evidence/ios/DerivedData
```

The tests use invented positions and no network. To also walk through every position of a local study and keep screenshots, put `TEST_RUNNER_STROKELAB_WALK_STUDY=<absolute path to the file>` in front of the command. That test is skipped otherwise. It taps the same spot (4.6, 1.4) in every position, so that spot must be free.

## Use a private study (Debug only)

A private study stays in `data/`, which git ignores. Copy it into the app's container after installing a Debug build:

```bash
APP_DATA=$(xcrun simctl get_app_container $UDID io.github.bruce1508.strokelab data)
mkdir -p "$APP_DATA/Library/Application Support/LocalStudy"
cp data/<your study>.json "$APP_DATA/Library/Application Support/LocalStudy/study.json"
xcrun simctl launch --terminate-running-process $UDID io.github.bruce1508.strokelab
```

Delete the `LocalStudy` folder and relaunch to go back to the example. If the file is broken, the app says why and shows the example, without any player's name.

A position can carry a `prompt`, the question shown after comparing (up to 120 characters). Without one the app asks a general question. The rest of the format is in `StrokeLab/RackStudy.swift`.

## Check a Release build

```bash
ios/scripts/check-release.sh .stroke-evidence/ios/release data/<your study>.json
```

It builds Release and fails if the app holds any file or asset beyond the expected ones, the Debug-only override, or an id, name, event or prompt from the private study. Release does not contain the code that reads a local study.

## Code

| File | What it owns |
|---|---|
| `RackStudy.swift` | The study format, its validation, the replay link |
| `TableGeometry.swift` | Diamond units to screen points and back, where the cue ball may rest |
| `ChallengeState.swift` | The steps: choose, compare, retry, next, finish |
| `StudyCopy.swift` | The words on screen and for VoiceOver |
| `StudyLibrary.swift` | The bundled example and the Debug-only override |
| `LabelLayout.swift`, `TableLabels.swift` | Where ball numbers and tags go so they cover no ball, mark or other label |
| `TableDrawing.swift`, `TableMarks.swift`, `PoolTableView.swift` | Drawing, dragging, the loupe, VoiceOver |
| `ChallengeView.swift`, `SummaryView.swift`, `StudyInfoView.swift`, `Controls.swift` | The screens and their buttons |

Coordinates are in diamonds: `x` runs 0 to 8 from head to foot and `y` runs 0 to 4 from left to right. The table is drawn upright with the foot at the top. The ball radius (0.09) and pocket radius (0.17) are drawing approximations, not measurements.

New Swift files must be added to their target in Xcode. The project lists every file by name, so a stray JSON file never enters the app.

## Limits

- Reference positions are estimates or inventions. The gap between two marks is rounded to a quarter diamond and is not a score.
- The straight lines show the view to the next ball. They are not paths.
- Balls that stay on the table are assumed not to have moved during the shot.
- Progress is kept in memory. It survives leaving the app, not quitting it.
- At accessibility text sizes a swipe that starts on the table moves the cue ball. Scroll from beside the table.
- iPhone and portrait only. English only.
