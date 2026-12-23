# CLAUDE.md

strokelab measures a pool player's stroke mechanics (elbow, forearm, head, timing) from a side-view phone video. Python pipeline today. Next: an open practice platform (`web/` Vue 3 + Vite, `api/` FastAPI, `drills/`, D35), with stroke analysis joining it only through the science gate. Owner: Bruce.

## Read in this order

1. [PRD.md](PRD.md): what the product is and is not
2. [ROADMAP.md](ROADMAP.md): current phase and its exit check
3. [docs/BACKLOG.md](docs/BACKLOG.md): the next task. Work top to bottom unless Bruce says otherwise.
4. When touching the pipeline: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md), [docs/METRICS.md](docs/METRICS.md)
5. When changing anything that affects a metric: [docs/RELIABILITY.md](docs/RELIABILITY.md)
6. Before a design choice: [docs/DECISIONS.md](docs/DECISIONS.md). Add an entry when you make one.

## Commands

```bash
pip install -r requirements.txt
python -m pytest                                   # must pass before every commit
python -m strokelab demo                           # synthetic clip, no camera
python -m strokelab analyze data/clip.mp4 --arm right --out out/
python -m strokelab analyze --keypoints out/keypoints_raw.csv --out out_rerun/   # rerun without pose
python -m strokelab jitter data/still.mp4 --arm right
python -m strokelab insights strokes.db
streamlit run app.py
python -m tools.drillcheck                         # check drills/ against schemas/
cd web && npm ci && npx playwright install chromium   # web app setup (Node 22.12+)
cd web && npm run licences && npm test && npm run build && npm run e2e
# iPhone pilot (D50): build, test and private study steps are in ios/README.md
```

Real clips live in `data/` (gitignored). If `data/` is empty, say so and work with synthetic data. Do not invent results for clips you have not run.

## Rules

- **Evidence before claims.** A metric becomes "stable" in METRICS.md only with a harness report that meets the thresholds. Otherwise it stays "experimental".
- **Never loosen a test or threshold to make it pass.** If a test fails, find out why and report it.
- **Report measured numbers** with the clip name, fps and settings. State what you could not test.
- **Keep synthetic tests.** Add real-clip tests only for properties that hold on any clip (shot count, contact frame within 2 frames across perturbations). Skip them when `data/` is missing.
- **Licenses:** no GPL or AGPL dependencies, which rules out Ultralytics YOLO. Check a new dependency's license before adding it and record it in DECISIONS.md.
- **Ask Bruce before** adding a heavy dependency (PyTorch, mmcv) or anything that needs a GPU.
- **Never commit** video, `.db` files, keypoints of real people, or anything in `data/`.
- One idea per commit. Commit message: imperative, short, no marketing words.

## Code conventions

- Python 3.10+, type hints, dataclasses. Pure functions on DataFrames and arrays where possible.
- Every tunable number lives in `strokelab/config.py` with a comment. No magic numbers in modules.
- Units: lengths in % L (percent of upper-arm length measured in the same clip), time in ms, angles in degrees. Image y points down.
- A pose backend returns the same DataFrame columns as `pose.extract_track`. The rest of the pipeline does not know which backend ran.
- Keep each module under about 250 lines. Split before it grows past that.

## Definition of done for a task

1. Tests pass, and the new behavior has a test.
2. If the task can change a metric: harness run on the clips in `data/`, before and after numbers in the commit message or a report in `reports/`.
3. Docs updated: METRICS.md status, README Limitations, BACKLOG.md checkbox, DECISIONS.md if a choice was made.
4. Committed.

## Writing style

Docs, code comments and commit messages are in English. Short declarative sentences. No "crucial", "robust", "seamless", "leverage", "enhance". No em dashes.

Reply to Bruce in Vietnamese unless he writes in English. Keep code terms in English.

## Agent skills

### Issue tracker

GitHub Issues on Bruce1508/pool-stroke-analyzer; `docs/BACKLOG.md` still sets the order. See `docs/agents/issue-tracker.md`.

### Triage labels

The five default labels: needs-triage, needs-info, ready-for-agent, ready-for-human, wontfix. See `docs/agents/triage-labels.md`.

### Domain docs

Single-context: `GLOSSARY.md` (created lazily) and `docs/DECISIONS.md` as the decision log. See `docs/agents/domain.md`.

<!-- strokelab-harness:start -->
## Quality-first autonomous workflow
Apply `.claude/rules/stroke-routing.md` automatically; the user does not need to name skills. Apply the required StrokeLab skills at each gate. P-Stack skills, and Matt Pocock skills that only a user can start, run only when Bruce types them (for example `/pstack:poteto-mode`); do not plan around them. If a skill is unavailable, read its local SKILL.md or follow the documented fallback; never pretend it ran. Existing project docs remain authoritative for product and science. Use read-only independent reviewers on the exact candidate diff. Before declaring code complete, invoke `/verify` and `stroke-review`; before a PR, `stroke-ship`. Missing evidence is BLOCKED, not PASS. Never merge or push to main autonomously. Do not edit verification policy or thresholds to pass a gate. See `verification/README.md`.
<!-- strokelab-harness:end -->
