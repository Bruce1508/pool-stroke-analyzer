# Drills

The open drill library of the strokelab practice platform (D35, PRD R11 and R12).

## Licence

Each drill file names its licence in its `licence` field. Two values are allowed:

- `CC-BY-4.0`: Creative Commons Attribution 4.0 International. This is the licence of every drill written for this project. The full text is in [LICENSE](LICENSE).
- `CC0-1.0`: only for a drill taken from a source that dedicated it to the public domain under CC0. The file names that source.

The copyright of a drill stays with its `author`. The code of this repository is under Apache-2.0 ([../LICENSE](../LICENSE)).

To reuse a CC BY 4.0 drill, also commercially: credit the drill's `author`, name the licence and link to it, say whether you changed the drill, and keep any notices that come with it. We ask that you also link to this repository. The [licence text](LICENSE), section 3, is the binding version of these conditions.

## Rules for drills

- Write the drill yourself, or take it from a CC0 source and name that source in the file.
- Do not copy drills from Billiard University exams, the Video Encyclopedia of Pool Practice, books or paid apps. They are not licensed for reuse.
- Every drill file names its `author`, `source` and `licence`.

The drill format is [schemas/drill.schema.json](../schemas/drill.schema.json), described in [docs/ARCHITECTURE.md](../docs/ARCHITECTURE.md) (Drill contract). Check the library with `python -m tools.drillcheck`. The full contribution guide comes with A2 ([docs/BACKLOG.md](../docs/BACKLOG.md), Track A).
