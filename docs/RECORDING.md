# Recording protocol

The analysis is only as good as the clip. Two clips recorded without this protocol gave metrics that disagreed between two runs of the same clip. Follow every step.

## Equipment

- A phone that records video at 60 fps or more. Every recent phone does. 60 fps is the supported rate (D30); 120 or 240 fps is better but not required.
- A tripod or a stand. Handheld clips add camera shake that looks like arm motion.
- Short sleeves or a shirt that contrasts with the background, so the elbow is visible.

## Phone settings

- Normal video at **60 fps, 1080p** (on iPhone: Settings, Camera, Record Video, 1080p HD at 60 fps). Slow motion at 120 or 240 fps also works if you have it.
- **Landscape.**
- Lock focus and exposure before recording (on iPhone: press and hold on the player until "AE/AF Lock" shows).
- After transfer, confirm the file still reports 60 fps or more (`ffprobe` or the setup check). Some sharing paths convert video to 30 fps or repeat frames.

## Camera position (side view)

```
        bridge hand ──── cue ────► stroking arm
                  [ table ]
                                       ▲
                                     camera (on the stroking-arm side, perpendicular to the cue)
```

1. On the **stroking-arm side** of the player. Right-handed player: camera on the player's right.
2. Lens axis **perpendicular to the cue line**. Standing at the camera, the cue runs left to right across the frame.
3. Lens at **table-rail height**, level. Use a level app or the grid lines.
4. Close enough that the **player's upper body and stroking arm fill at least half the frame height**. Legs may be cut off.
5. Nobody walks between the camera and the player. Nobody else stands in frame if possible.
6. Mark the tripod feet positions on the floor with tape. Use the same spot every session.

## Clips to record each session

1. **Still clip, 5 s.** Get down in your shooting stance and hold still. Used for the jitter check.
2. **Session clip.** The straight-in drill below, 10 to 30 shots, one continuous recording.

## Straight-in drill (gives objective labels)

1. Cue ball on the head spot.
2. Shoot straight over the foot spot into the far end rail, medium speed, center ball.
3. **Hit:** the cue ball comes back and touches the cue tip, or passes within one ball width of it.
4. **Miss:** anything else.
5. After each shot, say **"hit"** or **"miss"** out loud. The label is then in the audio track.
6. Stand fully up between shots. The analysis uses standing up to separate shots.

## File naming and log

Put files in `data/` (gitignored). Name: `YYYY-MM-DD_s<N>_<view><fps>`, for example `2026-12-12_s1_side240.mov` and `2026-12-12_s1_still240.mov`.

Add one row per session clip to `data/sessions.csv`:

```
file,date,fps,view,drill,shots,outcomes,notes
2026-12-12_s1_side240.mov,2026-12-12,240,side,straight-in,20,"hit,miss,hit,...",table 3 Seneca lounge
```

`outcomes` is the hit/miss list in shot order, taken from the audio. It feeds `analyze --outcomes`.

## Checklist before pressing record

- [ ] Tripod, landscape, 60 fps or more
- [ ] Camera on the stroking-arm side, perpendicular to the cue, level, at rail height
- [ ] Upper body and arm fill half the frame height
- [ ] Focus and exposure locked
- [ ] Still clip recorded
