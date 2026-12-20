#!/usr/bin/env python3
"""vision_cross — find decisions that cross a vision line, and write the owner's ask for each.

A decision crosses a line when it does something the vision refuses (R), starts something it
says is not yet built without its unlock (N), adds surface that fails a gate (G), settles or
contradicts an open hypothesis (H), trips an assumption's canary (A), or makes a present-tense
fact false (F). Line ids come from vision_lines.py.

Two steps, so the labels can come from any model and be checked by hand:

  vision_cross.py label --root DIR [--since D | --all | --decision P ...] --model qwen3.8:27b-q8_0 > labels.json
      Asks a local Ollama model, one call per decision, which line ids it crosses.
  vision_cross.py ask --labels labels.json [--root DIR]
      Prints the ask for each crossing decision, at most 5 lines each, and exits 1 when any.

A labels file is {"decisions": [{"path", "title", "crosses": [{"id", "why"}]}]}. Write it by hand
or from the session's own model when the local model is not good enough (SKILL.md, crossing check).
"""

import argparse
import importlib.util
import json
import re
import sys
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
OLLAMA = "http://localhost:11434/api/chat"
MAX_DECISION_CHARS = 9000

PROMPT = """You check one project decision against the lines of the project's vision document.

A decision CROSSES a line when any of these is true:
- R (refusal): the decision builds or allows what the line refuses.
- N (not yet): the decision starts the deferred thing before its stated unlock is met.
- G (investment gate): the decision adds scope, automation or standing surface that does not meet the gate.
- H (open hypothesis): the decision settles, depends on, or contradicts the hypothesis.
- A (assumption): the decision trips the canary or stops the assumption from holding.
- F (present-tense fact): the decision makes the fact false or out of date.
A decision that merely agrees with a line, or is unrelated to it, does NOT cross it.
Be strict: cite only lines the decision text clearly bears on.

VISION LINES:
{lines}

DECISION ({path}):
{decision}

Answer with JSON only: {{"crosses": [{{"id": "<line id>", "why": "<one plain sentence>"}}]}}
Use an empty list when the decision crosses no line."""


def load_lines_module():
    spec = importlib.util.spec_from_file_location("vision_lines", HERE / "vision_lines.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def ask_ollama(model, prompt):
    body = json.dumps({"model": model, "stream": False, "format": "json", "think": False,
                       "options": {"temperature": 0, "num_ctx": 16384},
                       "messages": [{"role": "user", "content": prompt}]}).encode()
    request = urllib.request.Request(OLLAMA, data=body, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=600) as response:
        content = json.loads(response.read())["message"]["content"]
    return json.loads(content)


def label(args):
    vl = load_lines_module()
    root = Path(args.root).resolve()
    argv = ["--root", str(root), "--json"]
    if args.all:
        argv.append("--all")
    elif args.since:
        argv += ["--since", args.since]
    elif args.decision:
        argv += ["--decision", *args.decision]
    import io
    from contextlib import redirect_stdout
    buffer = io.StringIO()
    with redirect_stdout(buffer):
        if vl.main(argv) != 0:
            return 2
    data = json.loads(buffer.getvalue())
    valid = {line["id"] for line in data["lines"]}
    listing = "\n".join(f"{line['id']}: {line['text']}" for line in data["lines"])
    out = {"model": args.model, "vision_last_updated": data["last_updated"], "decisions": []}
    for d in data["decisions"]:
        text = (root / d["path"]).read_text(encoding="utf-8", errors="replace")[:MAX_DECISION_CHARS]
        try:
            answer = ask_ollama(args.model, PROMPT.format(lines=listing, path=d["path"], decision=text))
            crosses = [c for c in answer.get("crosses", []) if isinstance(c, dict) and c.get("id") in valid]
            error = None
        except Exception as exc:  # a failed call is reported, never read as "no crossing"
            crosses, error = [], str(exc)[:200]
        row = {"path": d["path"], "title": d["title"], "crosses": crosses}
        if error:
            row["error"] = error
        out["decisions"].append(row)
        print(f"labeled {d['path']}: {[c['id'] for c in crosses]}{' ERROR' if error else ''}", file=sys.stderr)
    print(json.dumps(out, indent=1))
    return 0


def number(path, title):
    match = re.search(r"(\d{3,4})", Path(path).name)
    return f"ADR {match[1]}" if match else title


def render_ask(row, texts):
    ids = [c["id"] for c in row["crosses"]]
    first = row["crosses"][0]
    quoted = texts.get(first["id"], "")
    quoted = quoted if len(quoted) <= 90 else quoted[:87] + "..."
    return [
        f"{number(row['path'], row['title'])} crosses vision line {', '.join(ids)}: \"{quoted}\"",
        f"Why: {first.get('why', '').strip()}",
        "A  Revise the vision line",
        "B  Reshape the decision",
        "C  Record an exception in the decision, citing the vision line",
    ]


def ask(args):
    labels = json.loads(Path(args.labels).read_text())
    texts = {}
    if args.root:
        vl = load_lines_module()
        vision = Path(args.root).resolve() / vl.VISION
        texts = {line["id"]: line["text"] for line in vl.vision_lines(vision.read_text(encoding="utf-8"))}
    crossing = [row for row in labels["decisions"] if row.get("crosses")]
    errors = [row for row in labels["decisions"] if row.get("error")]
    for row in crossing:
        print("\n".join(render_ask(row, texts)))
        print()
    for row in errors:
        print(f"UNCHECKED {row['path']}: {row['error']}")
    if not crossing and not errors:
        print("vision_cross: no decision crosses a vision line")
    return 1 if crossing or errors else 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True)
    lab = sub.add_parser("label")
    lab.add_argument("--root", default=".")
    lab.add_argument("--model", default="qwen3.8:27b-q8_0")
    group = lab.add_mutually_exclusive_group()
    group.add_argument("--since")
    group.add_argument("--all", action="store_true")
    group.add_argument("--decision", nargs="+")
    a = sub.add_parser("ask")
    a.add_argument("--labels", required=True)
    a.add_argument("--root")
    args = parser.parse_args(argv)
    return label(args) if args.cmd == "label" else ask(args)


if __name__ == "__main__":
    sys.exit(main())
