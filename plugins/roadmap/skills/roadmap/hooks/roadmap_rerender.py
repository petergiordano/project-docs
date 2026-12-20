#!/usr/bin/env python3
"""PostToolUse hook: re-render docs/roadmap.html when .planning/ROADMAP.md is written.

Install per project in .claude/settings.json (the roadmap skill's adopt mode offers it), with
the absolute path of this file:

  "hooks": {"PostToolUse": [{"matcher": "Write|Edit|MultiEdit",
    "hooks": [{"type": "command",
               "command": "python3 <this skill's directory>/hooks/roadmap_rerender.py"}]}]}

A plugin that bundles the skill can register it instead. It acts only in a project whose
docs/roadmap.html the kit rendered (the page opens with the kit's comment), so it never
creates a page nobody asked for or overwrites a hand-made one. It renders
offline with the roadmap kit and then reminds the session to republish the page wherever it
is published. It never blocks the edit: a render failure comes back as a note to fix the
source.
"""

import importlib.util
import json
import sys
from pathlib import Path

# The first comment of every page the kit renders.
KIT_MARKER = "Edit .planning/ROADMAP.md and run"


def main():
    try:
        event = json.load(sys.stdin)
    except ValueError:
        return 0
    path = (event.get("tool_input") or {}).get("file_path") or ""
    if not path.replace("\\", "/").endswith(".planning/ROADMAP.md"):
        return 0
    root = Path(path).resolve().parent.parent
    page = root / "docs" / "roadmap.html"
    if not page.is_file() or KIT_MARKER not in page.read_text(encoding="utf-8", errors="replace")[:2000]:
        return 0
    scripts = Path(__file__).resolve().parent.parent / "scripts"
    spec = importlib.util.spec_from_file_location("roadmap_render", scripts / "roadmap_render.py")
    render = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(render)

    script = render.find_kit(root)
    if not script:
        note = "roadmap: no roadmap kit found, so docs/roadmap.html was not re-rendered."
    else:
        try:
            html = render.build(root, script)
            (root / "docs").mkdir(exist_ok=True)
            (root / "docs" / "roadmap.html").write_text(html, encoding="utf-8")
            note = ("roadmap: docs/roadmap.html re-rendered from .planning/ROADMAP.md. "
                    "If the page is published anywhere, republish it (roadmap skill, refresh "
                    "step 4) before you end the turn.")
        except (OSError, ValueError, KeyError) as exc:
            note = f"roadmap: .planning/ROADMAP.md does not render ({exc}). Fix the source."
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse",
                                             "additionalContext": note}}))
    return 0


if __name__ == "__main__":
    try:
        main()
    except Exception:
        sys.exit(0)  # Keep edits working even on malformed events or unreadable files.
