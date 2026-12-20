#!/usr/bin/env python3
"""roadmap_drift — name each roadmap item whose page, status or evidence disagrees.

Run from a project root that keeps its roadmap in `.planning/ROADMAP.md` (the roadmap kit's
field format, `templates/benefits-roadmap.md`) and renders `docs/roadmap.html` with the
kit's `tools/roadmap-page.py`.

Two checks, both outside the model:

1. Page vs source. Render the source in memory with the kit's script and compare the
   result with `docs/roadmap.html`. Name every item missing from the page, extra on it,
   shown in another state, or shown in another order. A page that does not match the
   render byte for byte but has the same items gets one PAGE line.
2. Source vs reality. Each item may carry `**Done when**:` and `**Started when**:` lines.
   Each line holds one fact a script can check:
     pr: owner/repo#N                 merged (Done when) / open or merged (Started when)
     commit: <repo path>@<ref>        on the default branch (Done when) / exists (Started when)
     file: <path>                     exists
     card: <path> :: <text>           the file holds that text
   `**Moves when**:` names a fact that, once true, makes the item's Status line out of date
   whatever its state (the build landed, the item was parked).
   An item whose stated status disagrees with its facts is DRIFT. An item that is not done,
   has no facts, and was last checked `--stale-days` or more ago is UNVERIFIED. Its last check
   is its own `**Checked**:` date, else the roadmap's `**Updated**:` date.

Exit 0: nothing found. Exit 1: at least one DRIFT, UNVERIFIED or PAGE line. Exit 2: the
roadmap could not be read. Lines go to stdout, one per finding, so a session can quote them.
"""

import argparse
import importlib.util
import json
import os
import re
import subprocess
import sys
from contextlib import redirect_stderr
from datetime import date
from html.parser import HTMLParser
from io import StringIO
from pathlib import Path

ROADMAP = Path(".planning/ROADMAP.md")
PAGE = Path("docs/roadmap.html")
KIT_SCRIPT = Path("method/tools/roadmap-page.py")
QUEUE = "Queued by you"
STATES = ("done", "now", "next", "paused")
LIMIT = 20_000  # Maximum commits to read per default branch.

FIELD = re.compile(r"^[ \t]*\*\*([^*:\n]+)(?:\*\*:|:\*\*)[ \t]*(.*)$", re.M)
PHASE_ID = r"[0-9]+(?:\.[0-9]+)*"
HEADING = re.compile(rf"Phase ({PHASE_ID}):\s*.+")
CHECK = re.compile(rf"^- \[([ xX])\]\s+(?:\*\*)?Phase ({PHASE_ID})(?=:|\s|\*\*|$)")
ISO = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")


def phase_key(number):
    return tuple(int(part) for part in number.split("."))


def strip_examples(text):
    text = re.sub(r"(?ms)^ {0,3}(`{3,}|~{3,})[^\n]*\n.*?^ {0,3}\1[ \t]*$", "", text)
    return re.sub(r"<!--.*?-->", "", text, flags=re.S)


def blocks(text):
    section, title, body = "", "", []
    for line in text.splitlines():
        if line.startswith(("## ", "### ")):
            yield section, title, "\n".join(body)
            body = []
            if line.startswith("## "):
                section, title = line[3:].strip(), ""
            else:
                title = line[4:].strip()
        else:
            body.append(line)
    yield section, title, "\n".join(body)


def parse_date(value, label):
    value = (value or "").strip()
    if not value:
        return None
    if not ISO.fullmatch(value):
        raise ValueError(f"{label}: expected YYYY-MM-DD, got {value!r}")
    return date.fromisoformat(value)


class Item:
    def __init__(self, kind, nickname, state, fields):
        self.kind = kind            # "phase" or "queue"
        self.nickname = nickname
        self.state = state          # done / now / next; a phase that is open reads "open"
        self.done_when = [v.strip() for k, v in fields if k == "Done when" and v.strip()]
        self.started_when = [v.strip() for k, v in fields if k == "Started when" and v.strip()]
        self.moves_when = [v.strip() for k, v in fields if k == "Moves when" and v.strip()]
        values = dict(fields)
        self.fields = values
        self.checked = parse_date(values.get("Checked"), f"{nickname}: Checked")
        self.derived = False        # True when the state came from checklist order, not a State line


def read_roadmap(text):
    """Return (updated date, items in document order)."""
    text = strip_examples(text)
    checks = {}
    for line in text.splitlines():
        match = CHECK.match(line)
        if match:
            checks.setdefault(phase_key(match[2]), []).append(match[1] != " ")
    updated, items = None, []
    for section, title, body in blocks(text):
        pairs = [(k.strip(), v.strip()) for k, v in FIELD.findall(body)]
        fields = dict(pairs)
        if not section and not title:
            updated = parse_date(fields.get("Updated"), "Updated")
        elif section == QUEUE and title:
            state = fields.get("State", "").lower()
            if state not in STATES:
                raise ValueError(f"{title}: State must be done, now, next or paused")
            items.append(Item("queue", title, state, pairs))
        elif (match := HEADING.fullmatch(title)) and fields.get("Nickname"):
            ticks = checks.get(phase_key(match[1]), [])
            state = "done" if ticks and all(ticks) else "open"
            stated = fields.get("State", "").lower()
            if state == "open" and stated:
                if stated not in STATES or stated == "done":
                    raise ValueError(f"{fields['Nickname']}: State must be now, next or paused; tick the checklist for done")
                state = stated
            item = Item("phase", fields["Nickname"], state, pairs)
            item.stated = bool(stated)
            items.append(item)
    # An open phase with no State shows as the kit draws it (kit v1.44.1): if any open phase
    # states now, every unstated one is next; otherwise the first unstated one is now.
    first = not any(i.kind == "phase" and i.state == "now" and getattr(i, "stated", False) for i in items)
    for item in items:
        if item.state == "open":
            item.state, first = ("now" if first else "next"), False
            item.derived = True
    return updated, items


# ---------------------------------------------------------------- facts

def resolve(path, root):
    path = Path(os.path.expanduser(path.strip()))
    return path if path.is_absolute() else root / path


def git(repo, *args, stdin=None):
    return subprocess.run(["git", "-C", str(repo), *args], input=stdin, capture_output=True, text=True, timeout=5)


def default_branch(repo):
    head = git(repo, "symbolic-ref", "--quiet", "refs/remotes/origin/HEAD")
    if head.returncode == 0 and head.stdout.strip():
        return head.stdout.strip()
    for name in ("main", "master"):
        if git(repo, "rev-parse", "--verify", "--quiet", name).returncode == 0:
            return name
    return "HEAD"


class CommitChecks:
    """Batch ref lookups and read each default branch's history once per run."""

    def __init__(self, root, facts, done=()):
        self.refs = {}
        self.shas = {}
        self.histories = {}
        grouped = {}
        for fact in facts:
            kind, _, value = fact.partition(":")
            if kind.strip().lower() != "commit":
                continue
            repo_text, sep, ref = value.strip().rpartition("@")
            if sep and repo_text and ref:
                repo = resolve(repo_text, root)
                # Preserve Git's failure for paths such as missing/.. even if
                # normalizing them would produce a valid repository.
                try:
                    key = repo.resolve(strict=True)
                except (OSError, RuntimeError):
                    key = repo
                self.refs[fact] = (repo, key, ref)
                grouped.setdefault(key, {})[ref] = None
        # Read a branch's history only where it replaces two or more merge-base calls.
        needs = {}
        for fact in done:
            if fact in self.refs:
                needs[self.refs[fact][1]] = needs.get(self.refs[fact][1], 0) + 1
        self.walk = {key for key, count in needs.items() if count > 1}

        for key, refs in grouped.items():
            queries = "".join(f"{ref}^{{commit}}\n" for ref in refs)
            result = git(key, "cat-file", "--batch-check", stdin=queries)
            # Git replies in input order, including one "missing" line per failed peel.
            for ref, line in zip(refs, result.stdout.splitlines()):
                if match := re.fullmatch(r"([0-9a-f]+) commit [0-9]+", line):
                    self.shas[key, ref] = match[1]

    def history(self, key):
        if key not in self.histories:
            branch = default_branch(key)
            result = git(key, "rev-list", f"--max-count={LIMIT}", branch)
            # Discard partial output on failure. A full batch cannot prove absence.
            lines = result.stdout.splitlines() if result.returncode == 0 else []
            complete = result.returncode == 0 and len(lines) < LIMIT
            self.histories[key] = branch, set(lines), complete
        return self.histories[key]

    def check(self, fact, mode):
        if fact not in self.refs:
            return None, f"commit fact needs 'repo@ref': {fact}"
        repo, key, ref = self.refs[fact]
        sha = self.shas.get((key, ref))
        if sha is None:
            return False, f"{ref} is not in {repo}"
        if mode == "started":
            return True, f"{ref} exists in {repo}"
        if key not in self.walk:
            branch = self.histories.setdefault(key, (default_branch(key), set(), False))[0]
            merged = git(key, "merge-base", "--is-ancestor", ref, branch).returncode == 0
            return merged, f"{ref} {'is' if merged else 'is not'} on {branch} in {repo}"
        branch, commits, complete = self.history(key)
        merged = sha in commits
        if not merged and not complete:
            merged = git(key, "merge-base", "--is-ancestor", ref, branch).returncode == 0
        return merged, f"{ref} {'is' if merged else 'is not'} on {branch} in {repo}"


def check_fact(fact, mode, root, offline, checks=None):
    """Return (True | False | None, note). None means the fact could not be checked."""
    kind, _, value = fact.partition(":")
    kind, value = kind.strip().lower(), value.strip()
    if kind == "file":
        path = resolve(value, root)
        return path.exists(), f"{path} {'exists' if path.exists() else 'is missing'}"
    if kind == "card":
        path_text, sep, needle = value.partition(" :: ")
        if not sep or not needle.strip():
            return None, f"card fact needs 'path :: text': {fact}"
        path = resolve(path_text, root)
        if not path.is_file():
            return False, f"{path} is missing"
        found = needle.strip() in path.read_text(encoding="utf-8", errors="replace")
        return found, f"{path} {'holds' if found else 'lacks'} {needle.strip()!r}"
    if kind == "commit":
        if checks is None:
            checks = CommitChecks(root, [fact])
        return checks.check(fact, mode)
    if kind == "pr":
        match = re.fullmatch(r"([\w.-]+/[\w.-]+)#([0-9]+)", value)
        if not match:
            return None, f"pr fact needs owner/repo#N: {fact}"
        if offline:
            return None, f"{value} not checked (--offline)"
        gh = os.environ.get("ROADMAP_DRIFT_GH", "gh")
        try:
            run = subprocess.run([gh, "pr", "view", match[2], "-R", match[1], "--json", "state,mergedAt"],
                                 capture_output=True, text=True, timeout=20)
        except FileNotFoundError:
            return None, f"{value} not checked (no GitHub CLI `{gh}` on PATH)"
        except (OSError, subprocess.TimeoutExpired) as exc:
            return None, f"{value} could not be read: {exc}"
        if run.returncode != 0:
            reason = " ".join(run.stderr.split())[:120]
            return None, f"{value} could not be read: {reason}"
        try:
            state = json.loads(run.stdout)["state"]
        except (ValueError, KeyError, TypeError):
            return None, f"{value} could not be read: missing PR state"
        if state not in ("OPEN", "CLOSED", "MERGED"):
            return None, f"{value} could not be read: unknown PR state"
        met = state == "MERGED" if mode == "done" else state in ("OPEN", "MERGED")
        return met, f"{value} is {state.lower()}"
    return None, f"unknown fact kind {kind!r}: {fact}"


def judge(item, root, offline, checks=None):
    """Return a list of (label, message) findings for one item."""
    done_results = [check_fact(f, "done", root, offline, checks) for f in item.done_when]
    start_results = [check_fact(f, "started", root, offline, checks) for f in item.started_when]
    move_results = [check_fact(f, "started", root, offline, checks) for f in item.moves_when]
    findings = []
    for result, note in done_results + start_results + move_results:
        if result is None:
            findings.append(("UNCHECKED", f"{item.nickname}: {note}"))
    done_known = [r for r, _ in done_results if r is not None]
    start_known = [r for r, _ in start_results if r is not None]
    proved_done = bool(done_results) and len(done_known) == len(done_results) and all(done_known)
    proved_started = any(start_known) or proved_done
    notes = "; ".join(n for r, n in done_results + start_results if r is not None)
    said = f"shows {item.state} by checklist order" if item.derived else f"says {item.state}"

    if proved_done and item.state != "done":
        findings.append(("DRIFT", f"{item.nickname}: {said}, but done: {notes}"))
    elif item.state == "done" and done_known and not all(done_known):
        findings.append(("DRIFT", f"{item.nickname}: says done, but not done: {notes}"))
    elif item.state == "next" and proved_started:
        findings.append(("DRIFT", f"{item.nickname}: {said}, but started: {notes}"))
    elif item.state == "now" and start_results and len(start_known) == len(start_results) and not any(start_known) \
            and not proved_done:
        hint = " (write State: next until it starts)" if item.kind == "phase" else " (State: next until it starts)"
        findings.append(("DRIFT", f"{item.nickname}: {said}, but nothing started: {notes}{hint}"))
    elif any(r for r, _ in move_results):
        moved = "; ".join(n for r, n in move_results if r)
        findings.append(("DRIFT", f"{item.nickname}: Status line is out of date: {moved}"))
    return findings


# ---------------------------------------------------------------- page vs source

class Steps(HTMLParser):
    """Collect (trail, nickname, state) for every step on a page."""

    def __init__(self, html):
        super().__init__()
        self.steps, self.trail, self.state, self.depth, self.nick = [], "", None, 0, None
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        classes = (dict(attrs).get("class") or "").split()
        if tag == "ol" and "trail" in classes:
            self.trail = "queue" if "queue" in classes else "phase"
        if tag == "li" and "step" in classes:
            self.state = next((c for c in classes if c in STATES), "")
        if self.state is not None and "nick" in classes:
            self.nick, self.depth = tag, 0
            self.steps.append([self.trail, "", self.state])
        if self.nick == tag:
            self.depth += 1

    def handle_data(self, data):
        if self.nick:
            self.steps[-1][1] += data

    def handle_endtag(self, tag):
        if tag == self.nick:
            self.depth -= 1
            if not self.depth:
                self.nick = None
                self.steps[-1][1] = " ".join(self.steps[-1][1].split())
        if tag == "li":
            self.state = None


def _render_module():
    spec = importlib.util.spec_from_file_location(
        "roadmap_render", Path(__file__).resolve().parent / "roadmap_render.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


render_kit = _render_module()
load_kit = render_kit.load


def page_findings(root, kit):
    if not kit or not Path(kit).is_file():
        return [("PAGE", f"no renderer at {kit or 'any kit path'}; cannot compare the page with its source")]
    page = root / PAGE
    if not page.is_file():
        return [("PAGE", f"{PAGE} is missing; render it")]
    try:
        expected = render_kit.build(root, Path(kit).resolve())
    except (OSError, ValueError, KeyError) as exc:
        return [("PAGE", f"the source does not render: {exc}")]
    drawn = {n: st for _, n, st in Steps(expected).steps}
    _, items = read_roadmap((root / ROADMAP).read_text(encoding="utf-8"))
    cannot = [("PAGE", f"{i.nickname}: in the source, but this kit's template cannot draw it; "
                       "use a kit that can (ROADMAP_KIT)") for i in items if i.nickname not in drawn]
    cannot += [("PAGE", f"{i.nickname}: the source says {i.state}, but this kit draws it as "
                        f"{drawn[i.nickname]}; use a kit that reads State lines (kit v1.45 or later, ROADMAP_KIT)")
               for i in items if i.nickname in drawn and drawn[i.nickname] != i.state]
    if cannot:
        return cannot
    actual = page.read_text(encoding="utf-8")
    if actual == expected:
        return []
    want = [tuple(s) for s in Steps(expected).steps]
    have = [tuple(s) for s in Steps(actual).steps]
    found = []
    want_map = {(t, n): s for t, n, s in want}
    have_map = {(t, n): s for t, n, s in have}
    for key, state in want_map.items():
        if key not in have_map:
            found.append(("PAGE", f"{key[1]}: in the source, missing from the page"))
        elif have_map[key] != state:
            found.append(("PAGE", f"{key[1]}: page shows {have_map[key] or 'no state'}, source gives {state}"))
    for key in have_map:
        if key not in want_map:
            found.append(("PAGE", f"{key[1]}: on the page, missing from the source"))
    common = [k for k in ((t, n) for t, n, _ in want) if k in have_map]
    if not found and common != [k for k in ((t, n) for t, n, _ in have) if k in want_map]:
        found.append(("PAGE", "items appear in a different order than the source gives"))
    if not found:
        found.append(("PAGE", f"{PAGE} differs from a fresh render (text or look); render it"))
    return found


# ---------------------------------------------------------------- main

def _align_module():
    spec = importlib.util.spec_from_file_location(
        "roadmap_align", Path(__file__).resolve().parent / "roadmap_align.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run(root, kit, today, stale_days, offline, skip_page, commits=None, parsed=None):
    updated, items = parsed or read_roadmap((root / ROADMAP).read_text(encoding="utf-8"))
    findings = [] if skip_page else page_findings(root, kit)
    checks = CommitChecks(root, [fact for item in items
                                 for fact in item.done_when + item.started_when + item.moves_when],
                          done=[fact for item in items for fact in item.done_when])
    for item in items:
        item_findings = judge(item, root, offline, checks)
        findings += item_findings
        has_facts = item.done_when or item.started_when or item.moves_when
        last = item.checked or updated
        if item.state != "done" and not has_facts and last and (today - last).days >= stale_days:
            findings.append(("UNVERIFIED", f"{item.nickname}: {'shows' if item.derived else 'says'} {item.state}"
                                           f" with no fact to check; last checked {(today - last).days} days ago"))
    align = _align_module()
    findings += align.item_warnings(items, root)
    if updated and not offline:
        findings += align.commit_signal(root, items, updated)
    if commits:
        since = commits.get("since") or (updated.isoformat() if updated else None)
        if since:
            findings += align.commit_warnings(root, items, since, commits["model"], commits.get("save"))
    return findings


def session_start(default_root):
    """Only the installed kit may run automatically when a project opens."""
    try:
        event = json.loads(sys.stdin.read() or "{}")
        root = Path(event.get("cwd") or os.environ.get("CLAUDE_PROJECT_DIR") or default_root).resolve()
        if not (root / ROADMAP).is_file():
            return 0
        os.environ["GIT_NO_LAZY_FETCH"] = "1"
        kit = render_kit.find_kit(root)
        parsed = read_roadmap((root / ROADMAP).read_text(encoding="utf-8"))
        # The renderer can also warn on stderr. The hook has a one-line budget.
        with redirect_stderr(StringIO()):
            findings = run(root, kit, date.today(), 7, offline=True,
                           skip_page=kit != render_kit.BUNDLED, parsed=parsed)
        nicknames = sorted((i.nickname for i in parsed[1]), key=len, reverse=True)
        names = {}
        page = False
        for label, message in findings:
            if label in ("UNCHECKED", "WARN", "NOTE"):
                continue  # advisory lines wait for "docs check"; the session line is for drift only
            name = next((n for n in nicknames if message.startswith(n + ": ")), None)
            if name:
                names[name] = None
            elif label == "PAGE":
                page = True
        if names:
            noun = "item" if len(names) == 1 else "items"
            possessive = "its" if len(names) == 1 else "their"
            print(f"roadmap: {len(names)} {noun} out of step with {possessive} evidence "
                  f'({", ".join(names)}). Say "docs check" for details.')
        elif page:
            print('roadmap: docs/roadmap.html is out of step with its source. Say "docs check" for details.')
    except Exception:
        return 0  # A bad event or broken project must never prevent a session from starting.
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", default=".", help="project root (default: current directory)")
    parser.add_argument("--kit", help="path to roadmap-page.py (default: the lookup in roadmap_render.py)")
    parser.add_argument("--today", help="date to judge staleness against (YYYY-MM-DD)")
    parser.add_argument("--stale-days", type=int, default=7)
    parser.add_argument("--offline", action="store_true", help="skip PR facts and the remote commit check")
    parser.add_argument("--hook", action="store_true", help="offline SessionStart summary from stdin JSON")
    parser.add_argument("--no-page", action="store_true", help="skip the page-vs-source check")
    parser.add_argument("--commits", action="store_true",
                        help="warn on commits that match no roadmap item (local model labels them)")
    parser.add_argument("--since", help="with --commits: first day to read (default: the roadmap's Updated)")
    parser.add_argument("--model", default="qwen3.8:27b-q8_0", help="with --commits: the Ollama model")
    parser.add_argument("--commit-labels", help="with --commits: save the labels to this JSON file")
    args = parser.parse_args(argv)
    if args.hook:
        return session_start(args.root)
    root = Path(args.root).resolve()
    kit = render_kit.find_kit(root, args.kit) or (Path(args.kit).expanduser() if args.kit else None)
    try:
        today = parse_date(args.today, "--today") or date.today()
        commits = ({"since": args.since, "model": args.model, "save": args.commit_labels}
                   if args.commits else None)
        findings = run(root, kit, today, args.stale_days, args.offline, args.no_page, commits)
    except (OSError, ValueError) as exc:
        print(f"roadmap_drift: {exc}", file=sys.stderr)
        return 2
    for label, message in findings:
        print(f"{label} {message}")
    blocking = [f for f in findings if f[0] not in ("UNCHECKED", "WARN", "NOTE")]
    if not blocking:
        warns = sum(1 for f in findings if f[0] == "WARN")
        print("roadmap_drift: no drift" + (f" ({warns} warning{'s' if warns != 1 else ''})" if warns else ""))
    return 1 if blocking else 0


if __name__ == "__main__":
    sys.exit(main())
