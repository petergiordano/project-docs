#!/usr/bin/env python3
"""roadmap_render — render docs/roadmap.html with the roadmap kit, from any project.

The look lives in one place: the kit's `tools/roadmap-page.py` and
`templates/benefits-roadmap.html`. A project that installed the kit under `method/` uses its
own copy. Any other project borrows a kit from outside it, so no project ever holds a copy
of the template.

Kit lookup, first hit wins:
  1. --kit <path to roadmap-page.py>
  2. <project>/method/tools/roadmap-page.py
  3. $ROADMAP_KIT (a roadmap-page.py, or a kit root that holds method/tools/)
  4. the kit bundled beside this skill (`kit/tools/roadmap-page.py`), when the skill ships one

Usage (from anywhere):
  python3 roadmap_render.py [--root DIR] [--kit PATH] [--check]
Exit 0 on success, 1 when the source does not render, 3 when the page was rendered but the
kit's template could not draw some items (each is named on stderr; do not publish it).
--check writes nothing.
"""

import argparse
import importlib.util
import os
import sys
from pathlib import Path

SCRIPT_REL = Path("method/tools/roadmap-page.py")
TEMPLATE_REL = Path("method/templates/benefits-roadmap.html")
BUNDLED = Path(__file__).resolve().parent.parent / "kit" / "tools" / "roadmap-page.py"


def _as_script(path):
    path = Path(os.path.expanduser(str(path)))
    if path.is_dir():
        path = path / SCRIPT_REL
    return path if path.is_file() else None


def find_kit(root, explicit=None):
    """Return the roadmap-page.py to use, or None."""
    if explicit:
        return _as_script(explicit)
    candidates = [root / SCRIPT_REL]
    if os.environ.get("ROADMAP_KIT"):
        candidates.append(os.environ["ROADMAP_KIT"])
    candidates.append(BUNDLED)
    for candidate in candidates:
        script = _as_script(candidate)
        if script:
            return script
    return None


def load(script):
    """Import the kit's script and point it at the template beside it."""
    spec = importlib.util.spec_from_file_location("roadmap_page", script)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    template = Path(script).resolve().parent.parent / "templates" / TEMPLATE_REL.name
    if template.is_file():
        module.TEMPLATE = template
    return module


def build(root, script):
    """Render the page for the project at root; return the HTML."""
    module = load(script)
    previous = Path.cwd()
    try:
        os.chdir(root)
        return module.build_page()
    finally:
        os.chdir(previous)


def undrawn_items(root, html):
    """Names of source items missing from the rendered page: a section the template cannot draw."""
    here = Path(__file__).resolve().parent
    spec = importlib.util.spec_from_file_location("roadmap_drift_names", here / "roadmap_drift.py")
    drift = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(drift)
    _, items = drift.read_roadmap((root / ".planning" / "ROADMAP.md").read_text(encoding="utf-8"))
    drawn = {n: st for _, n, st in drift.Steps(html).steps}
    return ([i.nickname for i in items if i.nickname not in drawn]
            + [f"{i.nickname} as {i.state} (drawn as {drawn[i.nickname]})"
               for i in items if i.nickname in drawn and drawn[i.nickname] != i.state])


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", default=".")
    parser.add_argument("--kit")
    parser.add_argument("--check", action="store_true", help="validate the source; write nothing")
    args = parser.parse_args(argv)
    root = Path(args.root).resolve()
    script = find_kit(root, args.kit)
    if not script:
        print("roadmap_render: no roadmap kit found (pass --kit or set ROADMAP_KIT to a "
              "roadmap-page.py)", file=sys.stderr)
        return 1
    try:
        html = build(root, script)
        undrawn = undrawn_items(root, html)
        for name in undrawn:
            print(f"roadmap_render: warning: {name} is in the source, but {script} cannot draw it. "
                  "Point ROADMAP_KIT at a kit that can before you publish.", file=sys.stderr)
        if not args.check:
            page = root / "docs" / "roadmap.html"
            page.parent.mkdir(exist_ok=True)
            page.write_text(html, encoding="utf-8")
    except (OSError, ValueError, KeyError) as exc:
        print(f"roadmap_render: {exc}", file=sys.stderr)
        return 1
    print(f"roadmap_render: {'checked' if args.check else 'wrote docs/roadmap.html'} with {script}")
    return 3 if undrawn else 0


if __name__ == "__main__":
    sys.exit(main())
