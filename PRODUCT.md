# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

The primary user is a self-coached amateur pool player who practices alone one to three times a week. At the table, they need a drill they can set up, a quick way to score each attempt on a phone, and a reason to come back. A coach is a secondary user for future video review.

## Product Purpose

strokelab helps players decide what to practice and see how their own results change. Practice comes first. A new player should be able to open a link and save three attempts in three minutes without help. The longer-term goal is for at least one in three players who opt into statistics to log another session in a second week.

## Positioning

The drill library, scoring and progress history are free and open source. A player can practice without an account, subscription, camera or cue sensor. A separate research track asks what changes in the player's elbow, forearm, head and timing between hits and misses.

## Operating Context

1. Open **strokelab drills** on a phone. After the first visit, the practice app works offline.
2. Choose a drill by title and difficulty. Use its table diagram, instructions and scoring rules to set up the shot.
3. Tap **Made** or **Missed**, or record points. On a progressive drill, the next layout follows the result. Undo a mistake or resume an unfinished session.
4. End the session to compare the score with recent results and a personal best for the same drill version.
5. Use **Your data** to export a private JSON backup or import it on another device. Reimporting the same file adds no duplicates.

## Capabilities and Constraints

- **Practice (Track A).** Attempts are saved locally. Browser storage can be cleared. On iPhone, Safari and the Home Screen app can have separate histories. Explain how to back up and transfer sessions without promising permanent storage.
- **Privacy.** No accounts or cloud sync in v1. Planned session statistics are pseudonymous, off by default and deletable. Importing a file can never opt someone in.
- **Stroke analysis (Track B).** The Python pipeline studies side-view video. All current stroke metrics are experimental. Keep them out of the practice app. Future browser analysis must keep video on the device and show only metrics marked stable in [the metric register](docs/METRICS.md).
- Live match analysis, shot planning, rankings, snooker and carom are outside v1.

## Evidence on Hand

- [Ten original drills](drills/) span beginner through advanced. Keep author, source and licence with each drill. Original drills use CC BY 4.0. The [code licence](LICENSE) is Apache-2.0.
- [Reliability reports](reports/reliability/) document measurement tests. They do not establish that a change in technique improves a player's results.
- [First-use checks](ROADMAP.md) on iPhone Safari and Android Chrome and the [return-rate target](PRD.md) are evaluation criteria. Do not present them as achieved results.

## Product Principles

1. Keep practice useful even if the player never records a video.
2. Make scoring quick between shots and mistakes easy to correct.
3. Compare players with their own history. Keep different drill versions separate.
4. When a measurement is unreliable, say “Not measured” and explain why. Describe observations without prescribing a universal stroke.
5. Give a player reading a future stroke report one thing to practice and a drill to try.
