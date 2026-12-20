#!/usr/bin/env python3
"""Run the installed project documentation checks. Exit 0 clean, 1 findings, 2 error."""

import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

CHECKS = {
    "how-it-works": ("HOW_IT_WORKS.md", "hiw_fingerprint.py"),
    "roadmap": (".planning/ROADMAP.md", "roadmap_drift.py"),
    "vision-and-principles": ("VISION_AND_PRINCIPLES.md", "vision_stale.py"),
}


def install_root(skill):
    """Resolve relative to this install. Never search the project or a user's home."""
    if skill.parent.name != "skills":
        return skill.parent                         # adjacent skills
    plugin = skill.parent.parent
    if plugin.name == skill.name and plugin.parent.name == "plugins":
        return plugin.parent                       # marketplace clone
    if plugin.parent.name == skill.name:
        return plugin.parent.parent                # versioned cache
    return skill.parent


def version_key(path):
    return [int(n) for n in re.findall(r"\d+", path.name)]


def find_script(name, filename):
    skill = Path(__file__).resolve().parents[1]
    override = os.environ.get("PROJECT_DOCS_HOME")
    if override:
        home = Path(override).expanduser().resolve()
    elif skill.name == name:
        home = skill.parent
    else:
        home = install_root(skill)
    base = home / name
    candidates = [base, base / "skills" / name, home / "plugins" / name / "skills" / name]
    if base.is_dir():
        candidates.extend(v / "skills" / name for v in sorted(base.iterdir(), key=version_key, reverse=True))
    for folder in candidates:
        script = folder / "scripts" / filename
        if script.is_file():
            return script


def check(script, root):
    result = subprocess.run([sys.executable, str(script), "--root", str(root)],
                            text=True, capture_output=True)
    # The roadmap renderer writes rename warnings to stderr alongside PAGE findings.
    diagnostics = result.stderr.splitlines()
    if result.returncode not in (0, 1) or any(not s.startswith("warning: ") for s in diagnostics):
        raise ValueError(diagnostics[-1] if diagnostics else result.stdout.strip() or f"exit {result.returncode}")
    # roadmap_drift keeps advisory lines on exit 0. The other checkers only
    # print findings on exit 1, and vision_stale also prints a clean receipt.
    return [line for line in result.stdout.splitlines() if line and
            not line.startswith(("roadmap_drift: no drift", "vision current ("))]


def plural(count, noun):
    return f"{count} {noun}{'s' if count != 1 else ''}"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=".", help="project directory")
    args = parser.parse_args(argv)
    root = Path(args.root).resolve()
    counts = {}
    checked = errors = 0
    if not root.is_dir():
        print(f"docs check: {root} is not a directory")
        errors += 1
    for name, (doc, filename) in CHECKS.items():
        if not (root / doc).is_file():
            continue
        try:
            script = find_script(name, filename)
            if not script:
                print(f"docs check: {doc} not checked (the {name} plugin isn't installed)")
                counts[name] = 1
                continue
            lines = check(script, root)
        except (OSError, ValueError) as exc:
            print(f"docs check: {doc} check failed: {exc}")
            errors += 1
            continue
        checked += 1
        if lines:
            counts[name] = len(lines)
            for line in lines:
                print(line)

    if counts or errors:
        summary = f"{plural(checked, 'doc')} checked, {plural(sum(counts.values()), 'finding')}"
        if counts:
            summary += " (" + ", ".join(f"{name} {n}" for name, n in counts.items()) + ")"
        if errors:
            summary += f", {plural(errors, 'error')}"
        print(f"docs check: {summary}")
        return 2 if errors else 1
    if checked:
        prefix = "all " if checked > 1 else ""
        print(f"docs check: {prefix}{plural(checked, 'doc')} in step")
    else:
        print("docs check: no docs found")
    return 0


if __name__ == "__main__":
    sys.exit(main())
