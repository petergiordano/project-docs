#!/usr/bin/env python3
"""how-it-works hooks. Claude Code passes a hook its input as JSON on stdin; no environment
variable carries the tool input (probe of 2026-12-19, Claude Code 2.1.353).

  python3 hiw_hook.py post-write     PostToolUse, matcher "Write|Edit"
      HOW_IT_WORKS.md written  -> re-render USER-MANUAL.html beside it
      *-SUMMARY.md written     -> tell the model to update Registry, Assumptions, Configurables
  python3 hiw_hook.py session-start  SessionStart
      USER-MANUAL.html missing or older than HOW_IT_WORKS.md -> re-render it
      Fingerprint differs -> report the changes, even if the manual also refreshed

Never blocks: every path exits 0. Text meant for the model goes out as
hookSpecificOutput.additionalContext JSON (PostToolUse) or plain stdout (SessionStart).
"""

import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

RENDER = Path(__file__).resolve().parent.parent / "manual-template" / "render.py"
FINGERPRINT = Path(__file__).resolve().parents[2] / "scripts" / "hiw_fingerprint.py"


def render(source):
    if not RENDER.is_file() or not source.is_file():
        return False
    run = subprocess.run([sys.executable, str(RENDER), "--", str(source)],
                         capture_output=True, text=True, timeout=10)
    return run.returncode == 0


def generated(source):
    """True for a HOW_IT_WORKS.md this skill wrote: it carries the how-it-works-meta block."""
    try:
        return source.is_file() and "<!-- how-it-works-meta" in source.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return False


def post_write(event):
    tool_input = event.get("tool_input") or {}
    path = tool_input.get("file_path") or ""
    if not path:
        return None
    name = os.path.basename(path)
    if name == "HOW_IT_WORKS.md":
        if generated(Path(path)) and render(Path(path)):
            return "[HOW_IT_WORKS] USER-MANUAL.html refreshed."
        return None
    if name.endswith("-SUMMARY.md") and generated(Path(event.get("cwd") or os.getcwd()) / "HOW_IT_WORKS.md"):
        return ("[HOW_IT_WORKS] Phase complete: update Registry, Assumptions and Configurables "
                "in HOW_IT_WORKS.md per its Update Protocol section.")
    return None


def session_start(event):
    root = Path(event.get("cwd") or os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd())
    source, output = root / "HOW_IT_WORKS.md", root / "USER-MANUAL.html"
    if not generated(source):
        return None
    stale = not output.exists() or source.stat().st_mtime > output.stat().st_mtime
    refreshed = stale and render(source)
    if FINGERPRINT.is_file():
        spec = importlib.util.spec_from_file_location("hiw_fingerprint", FINGERPRINT)
        fingerprint = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(fingerprint)
        line = fingerprint.message(root)
        if line:
            return line
    if refreshed:
        return "[HOW_IT_WORKS] USER-MANUAL.html refreshed."


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    try:
        event = json.loads(sys.stdin.read() or "{}")
    except ValueError:
        event = {}
    if mode == "post-write":
        note = post_write(event)
        if note:
            print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse",
                                                     "additionalContext": note}}))
    elif mode == "session-start":
        note = session_start(event)
        if note:
            print(note)
    return 0


if __name__ == "__main__":
    try:
        main()
    except Exception:
        sys.exit(0)  # A malformed event or unreadable file must never block the session.
