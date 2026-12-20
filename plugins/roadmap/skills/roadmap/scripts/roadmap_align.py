#!/usr/bin/env python3
"""roadmap_align — does the roadmap serve the vision, and does the owner try what ships?

Warnings only: nothing here changes roadmap_drift's exit code.

Fields read on any queue item or nicknamed phase (all optional, all ignored by the renderer):
  **Serves**: <principle>            a principle of VISION_AND_PRINCIPLES.md, by number ("3"),
                                     by checked number and title ("3 · Title"), or by title
  **Try**: <one-minute step>         what the owner does to see it work
  **Owner tried**: YYYY-MM-DD — love|ok|meh

Warnings:
  WARN <item>: shipped, untried              a done item with no Owner tried line
  WARN <item>: serves no principle           an open item with no Serves line
  WARN <item>: Serves "<x>" names no principle in VISION_AND_PRINCIPLES.md
  WARN <item>: Owner tried is not "YYYY-MM-DD — love|ok|meh"
  WARN N of M non-bookkeeping commits since D match no roadmap item   (with --commits)

Compare merged PRs to evidence, or count local work when GitHub is unavailable.
The optional --commits check labels each commit with a local Ollama model.
Its labels can be saved with --commit-labels for a hand check; a failed call is reported as
unchecked, never as on-roadmap.
"""

import json
import os
import re
import subprocess
import urllib.request
from datetime import timedelta
from pathlib import Path

VISION = "VISION_AND_PRINCIPLES.md"
TRIED = re.compile(r"^([0-9]{4}-[0-9]{2}-[0-9]{2})\s*(?:—|–|-{1,2})\s*(love|ok|meh)\s*$", re.I)
OLLAMA = "http://localhost:11434/api/chat"
BATCH = 15
CHECKED_SERVES = re.compile(r"(\d+)\s*·\s*(.+)")

# A commit is bookkeeping when every file it touches is one of these, or its subject says so.
BOOKKEEPING_FILES = re.compile(
    r"(^|/)(WORKLOG\.md|CHANGELOG\.md|REGISTRY\.md|[^/]*STATE[^/]*\.md|[^/]*\.local\.md|"
    r"docs/roadmap\.html|\.planning/ROADMAP\.md|\.planning/STATE\.md|registry/projects\.(json|yaml)|"
    r"registry/[^/]*board[^/]*\.json)$")
# Status boards and desks record where work stands; they are not the work.
BOOKKEEPING_SUBJECT = re.compile(r"^(merge |roadmap:|worklog|state card|save ?state|checkpoint|registry refresh|"
                                 r"(ceo |build )?(board|desk):|bump |typo|chore\b)", re.I)


def principles(root):
    """Return {number: title} from ## The durable principles, or {} without a vision."""
    path = root / VISION
    if not path.is_file():
        return {}
    found, inside = {}, False
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            inside = line[3:].strip().lower() == "the durable principles"
        elif inside:
            match = re.match(r"^###\s+(\d+)\.\s*(.+?)\s*$", line)
            if match:
                found[match[1]] = match[2]
    return found


def resolve_serves(value, known):
    value = value.strip()
    match = re.match(r"^(?:P|principle\s*)?(\d+)\b", value, re.I)
    if match and match[1] in known:
        return match[1]
    lowered = value.lower().rstrip(".")
    for number, title in known.items():
        if lowered and (lowered == title.lower() or lowered in title.lower()):
            return number
    return None


def item_warnings(items, root):
    known = principles(root)
    has_vision = (root / VISION).is_file()
    warnings = []
    for item in items:
        fields = item.fields
        tried = fields.get("Owner tried", "").strip()
        if tried and not TRIED.match(tried):
            warnings.append(("WARN", f'{item.nickname}: Owner tried is not "YYYY-MM-DD — love|ok|meh": {tried}'))
        # Matches the kit's page (kit v1.45, rule F3): untried only when the item says how to try it,
        # so a project's old done phases never turn untried. A malformed line counts as none.
        valid = bool(tried) and bool(TRIED.match(tried))
        if item.state == "done" and fields.get("Try", "").strip() and not valid:
            warnings.append(("WARN", f"{item.nickname}: shipped, untried"))
        serves = fields.get("Serves", "").strip()
        # With no vision document there is no principle to serve, so a roadmap-only project hears nothing.
        if item.state != "done" and not serves and has_vision:
            warnings.append(("WARN", f"{item.nickname}: serves no principle"))
        elif serves and has_vision:
            checked = CHECKED_SERVES.fullmatch(serves)
            if checked and checked[1] in known:
                number, title = checked.groups()
                if title != known[number]:
                    warnings.append(("WARN", f'{item.nickname}: Serves {number} says "{title}", '
                                             f'but principle {number} is now "{known[number]}"'))
            elif checked or not resolve_serves(serves, known):
                warnings.append(("WARN", f'{item.nickname}: Serves "{serves}" names no principle in {VISION}'))
    return warnings


# ---------------------------------------------------------------- commits

def github_repo(root):
    """Prefer origin when a checkout has more than one GitHub remote."""
    remotes = subprocess.run(["git", "-C", str(root), "remote", "-v"], capture_output=True, text=True)
    if remotes.returncode:
        raise ValueError(remotes.stderr.strip() or "could not list git remotes")
    for line in sorted(remotes.stdout.splitlines(), key=lambda s: not s.startswith("origin\t")):
        fields = line.split()
        if len(fields) == 3 and fields[2] == "(fetch)":
            match = re.fullmatch(r"(?:(?:https?|ssh|git)://)?(?:[^/@]+@)?github\.com[:/]"
                                 r"([\w.-]+/[\w.-]+?)(?:\.git)?/?", fields[1], re.I)
            if match:
                return match[1]


def merged_prs(repo, updated):
    """Return None when gh is unavailable, unauthenticated or unable to list PRs."""
    gh = os.environ.get("ROADMAP_DRIFT_GH", "gh")
    limit = 100
    while True:
        try:
            result = subprocess.run([gh, "pr", "list", "-R", repo, "--state", "merged",
                                     "--search", f"merged:>{updated}", "--json", "number,title,mergedAt",
                                     "--limit", str(limit)], capture_output=True, text=True, timeout=20)
            if result.returncode:
                return None
            rows = json.loads(result.stdout)
        except (OSError, ValueError, subprocess.TimeoutExpired):
            return None
        if not isinstance(rows, list) or not all(
            isinstance(row, dict) and isinstance(row.get("number"), int)
            and isinstance(row.get("title"), str) and isinstance(row.get("mergedAt"), str)
            for row in rows
        ):
            return None
        if len(rows) < limit:
            return rows
        limit *= 2


def commit_signal(root, items, updated):
    """Updated has day precision. Only later calendar days are unambiguously new."""
    if not (root / ".git").exists():
        return []
    repo = github_repo(root)
    prs = merged_prs(repo, updated) if repo else None
    if prs is None:
        start = updated + timedelta(days=1)
        count = sum(not is_bookkeeping(c) for c in commits_since(root, f"{start}T00:00:00"))
        if count:
            return [("NOTE", f"roadmap: {count} commit{'s' if count != 1 else ''} "
                             f"since the roadmap was updated on {updated}")]
        return []

    named = set()
    for item in items:
        for fact in item.done_when + item.started_when + item.moves_when:
            kind, _, value = fact.partition(":")
            match = re.fullmatch(r"([\w.-]+/[\w.-]+)#([0-9]+)", value.strip())
            if kind.strip().lower() == "pr" and match and match[1].lower() == repo.lower():
                named.add(int(match[2]))
    findings = []
    for row in prs:
        merged = (row["mergedAt"] or "")[:10]
        if merged > updated.isoformat() and row["number"] not in named:
            title = " ".join(row["title"].splitlines())
            findings.append(("WARN", f'roadmap: PR #{row["number"]} "{title}" merged {merged}, '
                                     f"after the roadmap's update on {updated}, and no item names it"))
    return findings


def commits_since(root, since):
    log = subprocess.run(["git", "-C", str(root), "log", "--no-merges", f"--since={since}",
                          "--format=%x1e%h%x1f%as%x1f%s", "--name-only"], capture_output=True, text=True)
    if log.returncode:
        head = subprocess.run(["git", "-C", str(root), "rev-parse", "--verify", "--quiet", "HEAD"],
                              capture_output=True)
        if head.returncode == 1:  # initial branch has no commits yet
            return []
        raise ValueError(log.stderr.strip() or "could not read git history")
    commits = []
    for block in log.stdout.split("\x1e"):
        if not block.strip():
            continue
        head, *files = block.strip().splitlines()
        sha, day, subject = head.split("\x1f", 2)
        commits.append({"sha": sha, "date": day, "subject": subject, "files": [f for f in files if f.strip()]})
    return commits


def is_bookkeeping(commit):
    if BOOKKEEPING_SUBJECT.match(commit["subject"]):
        return True
    return bool(commit["files"]) and all(BOOKKEEPING_FILES.search(f) for f in commit["files"])


PROMPT = """You map each git commit to the roadmap item it advances.

ROADMAP ITEMS:
{items}

COMMITS:
{commits}

For each commit, answer with the exact nickname of the one roadmap item it advances, or "none" when
it advances no item on the list. Judge by what the commit changes, not by shared words.
Answer with JSON only: {{"labels": [{{"sha": "<sha>", "item": "<nickname or none>"}}]}}"""


def ask_ollama(model, prompt):
    body = json.dumps({"model": model, "stream": False, "format": "json", "think": False,
                       "options": {"temperature": 0, "num_ctx": 16384},
                       "messages": [{"role": "user", "content": prompt}]}).encode()
    request = urllib.request.Request(OLLAMA, data=body, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=600) as response:
        return json.loads(json.loads(response.read())["message"]["content"])


def label_commits(commits, items, model):
    listing = "\n".join(f"- {i.nickname}: {i.fields.get('Benefit') or i.fields.get('Owner can try', '')}"
                        f" ({i.fields.get('Status', '')})" for i in items)
    names = {i.nickname for i in items}
    labels = {}
    for start in range(0, len(commits), BATCH):
        chunk = commits[start:start + BATCH]
        text = "\n".join(f"{c['sha']} | {c['subject']} | files: {', '.join(c['files'][:8])}" for c in chunk)
        for attempt in range(2):  # one retry: a model server that drops a connection usually recovers
            try:
                answer = ask_ollama(model, PROMPT.format(items=listing, commits=text))
                for row in answer.get("labels", []):
                    item = row.get("item", "none")
                    labels[row.get("sha")] = item if item in names else "none"
                break
            except Exception as exc:
                for c in chunk:
                    labels[c["sha"]] = f"unchecked: {str(exc)[:80]}"
    return {c["sha"]: labels.get(c["sha"], "unchecked: no label returned") for c in commits}


def commit_warnings(root, items, since, model, save=None, labels=None):
    commits = [c for c in commits_since(root, since) if not is_bookkeeping(c)]
    if not commits:
        return []
    if labels is None:
        labels = label_commits(commits, items, model)
    if save:
        Path(save).write_text(json.dumps({"model": model, "since": since, "commits": [
            dict(c, item=labels.get(c["sha"])) for c in commits]}, indent=1))
    off = [c for c in commits if labels.get(c["sha"]) == "none"]
    unchecked = [c for c in commits if str(labels.get(c["sha"], "")).startswith("unchecked")]
    found = []
    if off:
        share = round(100 * len(off) / len(commits))
        found.append(("WARN", f"{len(off)} of {len(commits)} non-bookkeeping commits since {since} "
                              f"({share}%) match no roadmap item (labeled by {model})"))
        found += [("WARN", f"off-roadmap: {c['sha']} {c['date']} {c['subject']}") for c in off[:5]]
    if unchecked:
        found.append(("UNCHECKED", f"{len(unchecked)} commits could not be labeled"))
    return found
