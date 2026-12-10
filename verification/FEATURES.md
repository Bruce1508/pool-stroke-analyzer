# Live feature map (current Python/Streamlit phase)

Use `streamlit run app.py --server.address 127.0.0.1 --server.port <free-port>` in a disposable checkout/copy with an isolated database; inspect app.py for its DB path before start. Prefer real local browser via Playwright or Claude Chrome. Never click outside localhost or send videos to remote services. Do not use the developer's real database. Use a consented clip under data/ and read docs/RECORDING.md. CLI syntax verified from repo, check current `--help` before running.

| Feature | Drive | Evidence / assertions |
|---|---|---|
| Synthetic demo | `python -m strokelab demo --out <temp>` | Two expected shots in CSV; rendered overlay decodes; charts exist; does not exercise real pose |
| CLI real analysis | `python -m strokelab analyze <clip> --arm right --out <temp>` | Exit code, independently expected shot count, warnings, CSV, decoded overlay, settings |
| Upload + analysis | Analyze tab, choose arm/model, upload approved video, click Analyze | Progress completes; expected shots, warnings and values; no uncaught exception; overlay plays and chart corresponds to shot |
| History | Save labeled session in disposable DB, switch History and restart | Counts, outcomes and metrics persist; no duplicate session unless intentionally saved |
| Insights | Use disposable DB with known labeled data; open What matters | Correct comparison/direction, sample warning or empty state as appropriate; no unsupported causal claims |
| Invalid input | Missing/corrupt video, no person/stroke, insufficient visibility, unsupported filming | Explicit controlled failure/uncertainty; no bogus metrics or stale previous result |
| Visual | Inspect overlay frames at known event times and chart axes/units | Alignment with source and timestamps; no clipping, misleading labels, unreadable UI |

Record actual interactions, console errors, screenshots and logs. `check.py` only executes a baseline demo + tests; it is not automated browser E2E. An initial opt-in Playwright driver is provided in `verification/live_app.py`. Install Playwright separately in the development venv (`python -m pip install playwright`, `python -m playwright install chromium`), then run `python verification/live_app.py --clip data/approved.mp4 --expected-shots N --label-revision LABEL_ID --arm right --consented-local-clip` with independently known positive shot count. It runs a copied app in a disposable directory, asserts visible count, video decodability, save and actual database counts. It is not yet validated on this checkout, does not establish metric accuracy, and uses current Streamlit test IDs that may need adjustment. Check console errors and screenshots independently; build additional journeys from this map. Update this map when UI changes; do not invent selectors or behavior. No browser/fixture means BLOCKED for affected journey.
