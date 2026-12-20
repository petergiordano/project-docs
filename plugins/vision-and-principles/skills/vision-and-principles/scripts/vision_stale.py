#!/usr/bin/env python3
"""vision_stale — how many decisions has the vision not yet absorbed?

Counts decision files (docs/adr/, decisions/, .planning/decisions/) added on or after the
vision's last_updated, dated by the commit that added each file (SKILL.md Step 2's rule; an
uncommitted file counts as new). Prints one line:

  vision 13 decisions behind (last_updated 2026-08-27; newest decisions/0030-...md, 2026-12-14)

Prose sources (ledgers, logs) are not counted here; a full revise still reads them.

  vision_stale.py [--root DIR]          print the line; exit 1 when behind, 0 when current
  vision_stale.py --hook                SessionStart hook: read cwd from stdin JSON, print the
                                        line only when behind, always exit 0
"""

import argparse
import importlib.util
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def lines_module():
    spec = importlib.util.spec_from_file_location("vision_lines", HERE / "vision_lines.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def status(root):
    """Return (behind count, line) or (None, reason) when there is no vision."""
    vl = lines_module()
    vision = root / vl.VISION
    if not vision.is_file():
        return None, f"no {vl.VISION} at {root}"
    fields = vl.frontmatter(vision.read_text(encoding="utf-8"))
    last = fields.get("last_updated") or vl.added_date(root, vl.VISION)
    newer = [d for d in vl.decisions(root) if d["added"] >= last]
    if not newer:
        return 0, f"vision current (last_updated {last}; no decision added since)"
    newest = max(newer, key=lambda d: (d["added"], d["path"]))
    return len(newer), (f"vision {len(newer)} decision{'s' if len(newer) != 1 else ''} behind "
                        f"(last_updated {last}; newest {newest['path']}, {newest['added']}). "
                        "Run vision-and-principles to revise it.")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", default=".")
    parser.add_argument("--hook", action="store_true")
    args = parser.parse_args(argv)
    if args.hook:
        try:
            event = json.loads(sys.stdin.read() or "{}")
        except ValueError:
            event = {}
        root = Path(event.get("cwd") or args.root).resolve()
        try:
            behind, line = status(root)
        except Exception:
            return 0
        if behind:
            print(line)
        return 0
    behind, line = status(Path(args.root).resolve())
    print(line if behind is not None else f"vision_stale: {line}")
    if behind is None:
        return 2
    return 1 if behind else 0


if __name__ == "__main__":
    sys.exit(main())
