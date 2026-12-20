#!/usr/bin/env python3
"""vision_lines — list the lines a decision can cross, and the decisions to check.

Reads VISION_AND_PRINCIPLES.md at a repo root and gives every checkable line a stable id:

  R<n>  ## What we refuse to build        (a permanent refusal)
  N<n>  ## What we are not building yet   (a sequenced refusal and its unlock)
  G<n>  ## Investment gates
  H<n>  ## Open hypotheses
  A<n>  ## Load-bearing assumptions       (one per table row)
  F<n>  ## The first instance             (a present-tense fact; it belongs in HOW_IT_WORKS.md)

Ids count within each section in document order, so they stay stable until that section's
list changes. Then it lists decision files from the sources in SKILL.md Step 3 that carry one
decision per file (docs/adr/, decisions/, .planning/decisions/), dated by the commit that added
each file; an uncommitted file is dated today.

Usage:
  vision_lines.py [--root DIR] [--since YYYY-MM-DD | --all] [--decision PATH ...] [--json]
With no --since/--all/--decision, decisions dated on or after the vision's last_updated are listed.
"""

import argparse
import json
import os
import re
import subprocess
import sys
from datetime import date
from pathlib import Path

VISION = "VISION_AND_PRINCIPLES.md"
SECTIONS = {
    "What we refuse to build": "R",
    "What we are not building yet": "N",
    "Investment gates": "G",
    "Open hypotheses": "H",
    "Load-bearing assumptions": "A",
    "The first instance": "F",
}
DECISION_DIRS = ("docs/adr", "decisions", ".planning/decisions")


def plain(text):
    text = re.sub(r"\*\*|`", "", text)
    return " ".join(text.split())


def frontmatter(text):
    match = re.match(r"(?s)^---\n(.*?)\n---\n", text)
    fields = {}
    if match:
        for line in match[1].splitlines():
            key, _, value = line.partition(":")
            fields[key.strip()] = value.strip()
    return fields


def vision_lines(text):
    """Return [{"id", "section", "text"}] for every checkable line."""
    lines, section, prefix, item = [], None, None, None
    counts = {}

    def close():
        nonlocal item
        if item and item["text"]:
            item["text"] = plain(item["text"])
            lines.append(item)
        item = None

    for raw in text.splitlines():
        heading = re.match(r"^## (.+?)\s*$", raw)
        if heading:
            close()
            section = heading[1]
            prefix = SECTIONS.get(section)
            continue
        if not prefix:
            continue
        if prefix == "A":
            cells = [c.strip() for c in raw.strip().strip("|").split("|")] if raw.lstrip().startswith("|") else []
            if len(cells) >= 2 and not set(cells[0]) <= set("-: ") and cells[0].lower() != "assumption":
                counts[prefix] = counts.get(prefix, 0) + 1
                lines.append({"id": f"A{counts[prefix]}", "section": section,
                              "text": plain(f"{cells[0]} (canary: {cells[1]})")})
            continue
        start = re.match(r"^\s*(?:[-*]|\d+\.)\s+(.*)$", raw)
        if start:
            close()
            counts[prefix] = counts.get(prefix, 0) + 1
            item = {"id": f"{prefix}{counts[prefix]}", "section": section, "text": start[1]}
        elif item and raw.strip() and not raw.startswith(("---", "**Table")):
            item["text"] += " " + raw.strip()
        elif not raw.strip():
            close()
    close()
    return lines


def added_date(root, path):
    run = subprocess.run(["git", "-C", str(root), "log", "--diff-filter=A", "--follow",
                          "--format=%as", "--", str(path)], capture_output=True, text=True)
    dates = run.stdout.split()
    return dates[-1] if dates else date.today().isoformat()


def added_dates(root, paths, folders):
    """Trace current names back through one log, keeping the oldest add for each."""
    dates = dict.fromkeys(paths, date.today().isoformat())
    if not dates:
        return dates
    git = ["git", "-C", str(root)]
    prefix = ""
    try:
        # --relative would hide rename sources above a nested project root.
        if not (root / ".git").exists():
            top = subprocess.run([*git, "rev-parse", "--show-prefix"], capture_output=True)
            if top.returncode:
                return dates
            prefix = os.fsdecode(top.stdout).rstrip("\n")
        # Limit the history to these folders, but show whole diffs so moves into
        # them appear as renames instead of adds. Keep both parents of merges.
        log = subprocess.run([*git, "log", "--full-history", "--full-diff", "--no-relative",
                              "-M", "--diff-filter=AR", "--format=%x01%as", "--name-status",
                              "-z", "--", *folders], capture_output=True)
    except FileNotFoundError:
        return dates

    tracked = {prefix + path: [path] for path in dates}
    inside = tuple(prefix + folder + "/" for folder in folders)
    outside = set()
    fields = iter(os.fsdecode(log.stdout).split("\0"))
    for field in fields:
        status = field.lstrip("\n")
        if status.startswith("\x01"):
            day = status[1:]
        elif status == "A":
            for path in tracked.get(next(fields), ()):
                dates[path] = day
        elif status.startswith("R"):
            source, target = next(fields), next(fields)
            current = tracked.pop(target, [])
            if not current:
                continue
            for path in current:
                dates[path] = day
            if source.startswith(inside):
                tracked.setdefault(source, []).extend(current)
            else:
                outside.update(current)
    for path in outside:
        dates[path] = added_date(root, path)
    return dates


def decisions(root):
    folders = [folder for folder in DECISION_DIRS if (root / folder).is_dir()]
    paths = {str(path.relative_to(root)): path
             for folder in folders for path in sorted((root / folder).glob("*.md"))
             if path.name.lower() not in ("readme.md", "index.md", "template.md")}
    dates = added_dates(root, paths, folders)
    found = []
    for rel, path in paths.items():
        title = next((l[2:].strip() for l in path.read_text(errors="replace").splitlines()
                      if l.startswith("# ")), path.stem)
        found.append({"path": rel, "title": title, "added": dates[rel]})
    return found


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", default=".")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--since")
    group.add_argument("--all", action="store_true")
    group.add_argument("--decision", nargs="+")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    root = Path(args.root).resolve()
    path = root / VISION
    if not path.is_file():
        print(f"vision_lines: no {VISION} at {root}", file=sys.stderr)
        return 2
    text = path.read_text(encoding="utf-8")
    fields = frontmatter(text)
    lines = vision_lines(text)
    if args.decision:
        chosen = [{"path": p, "title": Path(p).stem, "added": added_date(root, p)} for p in args.decision]
    else:
        since = None if args.all else (args.since or fields.get("last_updated"))
        chosen = [d for d in decisions(root) if not since or d["added"] >= since]
    result = {"vision": VISION, "last_updated": fields.get("last_updated"), "lines": lines,
              "decisions": chosen}
    if args.json:
        print(json.dumps(result, indent=1))
    else:
        for line in lines:
            print(f"{line['id']:4} {line['text']}")
        print()
        for d in chosen:
            print(f"{d['added']}  {d['path']}  {d['title']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
