"""Inject a short routing reminder. This is context, not enforcement."""
import json
import sys

try:
    event = json.load(sys.stdin)
except (ValueError, OSError):
    raise SystemExit(0)
if event.get("hook_event_name") == "UserPromptSubmit":
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "UserPromptSubmit",
        "additionalContext": "StrokeLab: classify task under stroke-routing.md; automatically invoke matching skills. For source changes independently review and run local verify before declaring done; real app/science checks as applicable. Missing required evidence = BLOCKED. No autonomous merge. Read-only questions need no full workflow."
    }}))
