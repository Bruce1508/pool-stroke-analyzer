"""Inject a routing reminder that names the likely route. This is context, not enforcement."""
import json
import re
import sys

BASE = ("StrokeLab: classify task under stroke-routing.md; automatically invoke matching skills. "
        "For source changes independently review and run local verify before declaring done; real app/science "
        "checks as applicable. Missing required evidence = BLOCKED. No autonomous merge. "
        "Read-only questions need no full workflow.")

# ponytail: keyword match, misses paraphrases; the routing table stays the authority.
ROUTES = [
    (r"\b(threshold|baseline|golden|calibrat\w*)\b", "stroke-verify-science; threshold, baseline and calibration changes need Bruce"),
    (r"\b(crash\w*|bug|freez\w*|broken|fail\w*|error|wrong|flaky|regress\w*|changes? after)\b", "stroke-diagnose, then stroke-implement"),
    (r"\b(review|merge|pull request|pr|ship|release)\b", "stroke-review (spawns independent reviewer agents), then stroke-ship"),
    (r"\b(refactor\w*|clean ?up|duplicat\w*|simplif\w*)\b", "stroke-implement, then stroke-unslop and stroke-review"),
    (r"\b(add|implement|build|support|feature|export)\b", "stroke-design if behavior is ambiguous, then stroke-plan and stroke-implement"),
]
QUESTION = re.compile(
    r"^\s*(what|why|how|where|which|who|explain|does|do|is|are|can|could|should|would)\b(?!['’])"
    r"(?!.*\b(fix|change|add|implement|refactor|remove|update|rename|delete|make|write|create|clean|simplif|review|merge|ship|patch)\w*)",
    re.I | re.S)


def context(prompt: str) -> str:
    # Harness payloads are not requests; questions stay read-only.
    if re.search(r"<(task-notification|agent-message)\b", prompt) or QUESTION.match(prompt):
        return BASE
    for pattern, route in ROUTES:
        if re.search(pattern, prompt, re.I):
            return f"{BASE} If this asks for a change, the likely route is: {route}. Invoke its first skill with the Skill tool before other work."
    return BASE


if __name__ == "__main__":
    try:
        event = json.load(sys.stdin)
    except (ValueError, OSError):
        raise SystemExit(0)
    if event.get("hook_event_name") == "UserPromptSubmit":
        print(json.dumps({"hookSpecificOutput": {
            "hookEventName": "UserPromptSubmit",
            "additionalContext": context(event.get("prompt", "")),
        }}))
