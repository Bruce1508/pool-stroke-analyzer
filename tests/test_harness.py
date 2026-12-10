import importlib.util
import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
UPSTREAM = ("pstack", "mattpocock-skills")
REGISTRY = Path.home() / ".claude" / "plugins" / "installed_plugins.json"


def load_route_hook():
    spec = importlib.util.spec_from_file_location("stroke_route", ROOT / ".claude/hooks/stroke-route.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize("prompt, route", [
    ("Explain how stroke contact is estimated.", None),
    ("Fix a typo in README.", None),
    ("Add export of the analysis summary.", "stroke-design"),
    ("The forearm angle changes after cropping the same video.", "stroke-diagnose"),
    ("The Analyze button freezes with a corrupt video.", "stroke-diagnose"),
    ("Clean up duplicate helpers without changing behavior.", "stroke-implement"),
    ("Review my diff before I merge.", "stroke-review"),
    ("<task-notification><status>failed</status> error</task-notification>", None),
    ("Another Claude session sent a message:\n<agent-message>threshold review</agent-message>", None),
    ("Does strokelab support 240 fps clips?", None),
    ("What does the error 'Shoulder and elbow were never detected' mean?", None),
    ("Why is the elbow-drop threshold 15 px?", None),
    ("The release build crashes on upload.", "stroke-diagnose"),
    ("Can you fix the crash on upload?", "stroke-diagnose"),
    ("Explain and fix the freeze.", "stroke-diagnose"),
    ("Can you explain this error?", None),
    ("Should the threshold be 15 px?", None),
    ("Why does it crash?\nFix the crash.", "stroke-diagnose"),
    ("Do add export of the summary.", "stroke-design"),
    ("Can't upload a video, it crashes.", "stroke-diagnose"),
    ("Could you start refactoring the duplicate helpers?", "stroke-implement"),
    ("Do not loosen the threshold, fix the bug.", "stroke-verify-science"),
    ("Add calibration for camera tilt.", "stroke-verify-science"),
    ("Change the threshold so this test passes.", "stroke-verify-science; threshold, baseline and calibration changes need Bruce"),
])
def test_route_hook_names_the_first_skill(prompt, route):
    text = load_route_hook().context(prompt)
    if route is None:
        assert "likely route" not in text
    else:
        assert f"the likely route is: {route}" in text


def test_routed_skills_and_agents_exist():
    names = set()
    for path in (ROOT / ".claude/rules/stroke-routing.md", ROOT / ".claude/hooks/stroke-route.py"):
        names |= set(re.findall(r"\bstroke-[a-z-]+[a-z]\b", path.read_text()))
    names = (names - {"stroke-routing", "stroke-route"}) | {"verify"}
    agents = {p.stem for p in (ROOT / ".claude/agents").glob("*.md")}
    missing = {n for n in names if n not in agents and not (ROOT / ".claude/skills" / n / "SKILL.md").is_file()}
    assert not missing, f"routing names skills that do not exist: {sorted(missing)}"


def upstream_skills():
    """Map plugin:skill -> model-invocable, from the local Claude Code plugin registry. Local only: CI skips."""
    if not REGISTRY.is_file():
        pytest.skip("no local Claude Code plugin registry")
    skills = {}
    for key, installs in json.loads(REGISTRY.read_text()).get("plugins", {}).items():
        plugin = key.split("@")[0]
        if plugin in UPSTREAM and installs:
            for path in Path(installs[-1]["installPath"]).glob("skills/**/SKILL.md"):
                text = path.read_text()
                name = re.search(r"^name:\s*['\"]?([\w-]+)", text, re.M)
                if name:
                    disabled = re.search(r"^disable-model-invocation:\s*['\"]?true", text, re.M | re.I)
                    skills[f"{plugin}:{name.group(1)}"] = not disabled
    if not skills:
        pytest.skip("pstack and mattpocock-skills are not installed")
    return skills


def test_upstream_skill_references_are_invocable():
    skills = upstream_skills()
    short = {s.split(":", 1)[1] for s in skills}
    local = {p.name for p in (ROOT / ".claude/skills").iterdir()} | {p.stem for p in (ROOT / ".claude/agents").glob("*.md")}
    prefix = re.compile(rf"^({'|'.join(UPSTREAM)}):")
    problems = []
    for path in [ROOT / "CLAUDE.md", *sorted((ROOT / ".claude").rglob("*.md"))]:
        for token in re.findall(r"`([a-z0-9:-]+)`", path.read_text()):
            where = path.relative_to(ROOT)
            if prefix.match(token) and not skills.get(token):
                problems.append(f"{where}: `{token}` is missing or has disable-model-invocation")
            elif ":" not in token and token in short and token not in local:
                problems.append(f"{where}: `{token}` is an upstream skill; write it as plugin:name")
    assert not problems, "\n".join(problems) + (
        "\nName only installed, model-invocable skills as `plugin:name`. A skill Bruce must type goes in prose as /plugin:name."
    )
