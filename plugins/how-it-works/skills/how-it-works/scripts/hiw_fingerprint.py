#!/usr/bin/env python3
"""Compare HOW_IT_WORKS.md's embedded fingerprint with the project.

--root DIR prints drift and exits 1, or stays quiet and exits 0.
--hook reads the session cwd from stdin and always exits 0.
"""

import argparse
import json
import re
import sys
from pathlib import Path

EXCL = {"node_modules", "__pycache__", ".next", "dist", "build", ".vercel"}
CONFIGS = ["package.json", "pyproject.toml", "Cargo.toml", "go.mod", "Makefile", "Dockerfile",
           "docker-compose.yml", "vercel.json", "tsconfig.json"]
ENTRIES = ["src/index.ts", "src/index.js", "src/main.ts", "src/main.js", "app/page.tsx", "app/page.jsx"]
FRAMEWORKS = {"next", "react", "vue", "angular", "express", "fastapi", "flask", "django",
              "prisma", "drizzle", "typescript", "svelte", "hono", "shadcn", "zod", "trpc"}
OUTPUTS = {"docs": {"roadmap.html"}}


def changes(root):
    doc = root / "HOW_IT_WORKS.md"
    if not doc.is_file():
        return []
    match = re.search(r"<!--\s*how-it-works-meta\n(.*?)-->", doc.read_text(encoding="utf-8"), re.S)
    if not match or "fingerprint:" not in match[1]:
        return []
    fields = dict(re.findall(r"^[ \t]*(\w+):[ \t]*(.*)$", match[1], re.M))

    def stored(key):
        value = fields.get(key, "")
        if not value.startswith("["):
            return []
        return [s.strip().strip("\"'") for s in value[1:-1].split(",") if s.strip()]

    out = []

    def diff(label, old, new):
        added = [x for x in new if x not in old]
        removed = [x for x in old if x not in new]
        if added:
            out.append(f"new {label} {', '.join(added)}")
        if removed:
            out.append(f"removed {label} {', '.join(removed)}")

    dirs = {p.name for p in root.iterdir() if not p.name.startswith(".") and p.name not in EXCL and p.is_dir()}
    previous = stored("top_level_dirs")
    for name, outputs in OUTPUTS.items():
        folder = root / name
        if name in dirs and not folder.is_symlink():
            files = list(folder.iterdir())
            if files and all(p.name in outputs and p.is_file() for p in files):
                dirs.remove(name)
                previous = [d for d in previous if d != name]
    diff("folder", previous, sorted(dirs))
    diff("config", [c for c in stored("config_files") if c in CONFIGS],
         sorted(c for c in CONFIGS if (root / c).exists()))
    entries = stored("entry_points")
    gone = [e for e in entries if not (root / e).exists()]
    if gone:
        out.append(f"removed entry point {', '.join(gone)}")
    new = [e for e in ENTRIES if (root / e).exists() and e not in entries]
    if new:
        out.append(f"new entry point {', '.join(new)}")

    pkg = root / "package.json"
    if pkg.is_file():
        try:
            data = json.loads(pkg.read_text(encoding="utf-8"))
        except ValueError:
            return out
        deps = {**(data.get("dependencies") or {}), **(data.get("devDependencies") or {})}
        stack = {f for f in FRAMEWORKS if f in deps or f"@{f}/core" in deps}
        if "tailwindcss" in deps:
            stack.add("tailwind")
        diff("stack", stored("tech_stack"), sorted(stack))
        for key in ("test", "build"):
            old = fields.get(f"{key}_command", "null")
            value = (data.get("scripts") or {}).get(key)
            if (None if old == "null" else old.strip("\"'")) != value:
                out.append(f"{key} command now {value or 'none'}")
    return out


def message(root):
    details = changes(root)
    if details:
        reason = " ".join("; ".join(details).splitlines())
        return f"how-it-works: HOW_IT_WORKS.md is behind the repo ({reason}). Ask to refresh it."


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=".")
    parser.add_argument("--hook", action="store_true")
    args = parser.parse_args()
    try:
        root = (json.loads(sys.stdin.read() or "{}").get("cwd") if args.hook else None) or args.root
        line = message(Path(root))
        if line:
            print(line)
        return 1 if line and not args.hook else 0
    except Exception as exc:
        if args.hook:
            return 0
        print(f"hiw_fingerprint: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
