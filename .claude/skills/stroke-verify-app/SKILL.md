---
name: stroke-verify-app
description: "Launch and drive actual StrokeLab CLI or Streamlit UI for new features, bug fixes, user journeys, uploads, persistence and visual behavior."
---
# stroke-verify-app

Read verification/FEATURES.md. In a disposable workspace and DB, launch real app with actual dependencies, bind only localhost. Use `verification/live_app.py` for its supported real-video journey (see FEATURES.md); for other journeys use Playwright test/browser MCP or Claude in Chrome when available; computer use only if needed and approved. First check baseline script, then drive changed feature and relevant surrounding journey. Use a consented local video for real pipeline; never substitute mocked outputs for this claim. Observe screenshots, browser console, visible results, overlay playback and CSV/database parity; validate against acceptance criteria, not mere visibility. Capture evidence locally tied to candidate; no personal data uploads. Clean up only own processes and temp resources. Browser absent or clip missing means relevant checks BLOCKED. Prefer generating deterministic E2E tests for repeatable journeys. See P-Stack create/maintain-verification-skill as upstream recipes; keep this feature map canonical.
