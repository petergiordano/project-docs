#!/usr/bin/env python3
"""Check .planning/ROADMAP.md or render docs/roadmap.html from the project root."""

import argparse
import re
import sys
from collections import defaultdict
from datetime import date
from html import escape
from html.parser import HTMLParser
from pathlib import Path

ROADMAP = Path(".planning/ROADMAP.md")
TEMPLATE = Path("method/templates/benefits-roadmap.html")
PAGE = Path("docs/roadmap.html")

FIELD = re.compile(r"^[ \t]*\*\*([^*:\n]+)(?:\*\*:|:\*\*)[ \t]*(.*)$", re.M)
PHASE_ID = r"[0-9]+(?:\.[0-9]+)*"
HEADING = re.compile(rf"Phase ({PHASE_ID}):\s*.+")
CHECK = re.compile(rf"^- \[([ xX])\]\s+(?:\*\*)?Phase ({PHASE_ID})(?=:|\s|\*\*|$)")
ISO_DATE = r"[0-9]{4}-[0-9]{2}-[0-9]{2}"
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
SLUG = re.compile(r"[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}", re.I)
# Owner tried: a date, a dash, then the owner's rating.
TRIED = re.compile(r"^([0-9]{4}-[0-9]{2}-[0-9]{2})\s*(?:—|–|-{1,2})\s*(love|ok|meh)\s*$", re.I)


def warn(message):
    print(f"warning: {message}", file=sys.stderr)


class PageInfo(HTMLParser):
    """Read metadata and visible nicknames from a previous or new page."""

    def __init__(self, html):
        super().__init__()
        self.slugs = []
        self.search = []
        self.names = []
        self.nickname = None
        self.depth = 0
        self.feed(html)
        self.close()

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "meta" and attrs.get("name") == "roadmap-artifact":
            self.slugs.append(attrs.get("content") or "")
        if tag == "meta" and attrs.get("name") == "claude:search":
            self.search.append(attrs.get("content"))
        if "nick" in (attrs.get("class") or "").split():
            self.nickname = tag
            self.depth = 0
            self.names.append("")
        if tag == self.nickname:
            self.depth += 1

    def handle_data(self, data):
        if self.nickname:
            self.names[-1] += data

    def handle_endtag(self, tag):
        if tag == self.nickname:
            self.depth -= 1
            if not self.depth:
                self.nickname = None
                self.names[-1] = self.names[-1].strip()


def artifact(text):
    _, _, _, top = next(blocks(text))
    values = [v.strip() for k, v in FIELD.findall(top) if k == "Artifact"]
    if len(values) > 1 or (values and not SLUG.fullmatch(values[0])):
        raise ValueError("Artifact must appear once with a UUID or be omitted")
    return values[0] if values else None


def phase_key(number):
    # A dotted ID is a sequence of integers, never a decimal fraction.
    return tuple(int(part) for part in number.split("."))


def blocks(text):
    """Group lines under their Markdown headings. Track folded GSD history."""
    title, section, body = "", "", []
    depth = 0
    folded = False
    for line in text.splitlines():
        if line.startswith(("## ", "### ")):
            yield section, title, folded, "\n".join(body)
            body = []
            folded = depth > 0
            if line.startswith("## "):
                section, title = line[3:].strip(), ""
            else:
                title = line[4:].strip()
        else:
            body.append(line)
        for tag in re.finditer(r"<(/?)details\b[^>]*>", line, re.I):
            depth = max(0, depth + (-1 if tag[1] else 1))
    yield section, title, folded, "\n".join(body)


def display_date(value, stamp=False):
    try:
        day = date.fromisoformat(value) if re.fullmatch(ISO_DATE, value) else None
    except ValueError:
        day = None
    if day:
        short = f"{day.day} {MONTHS[day.month - 1]}"
        return f"{short} {day.year:04d}" if stamp else short
    if stamp:
        raise ValueError("Updated must be a date in YYYY-MM-DD form")
    return value


def plan_link(path):
    """Link from docs/ to a repo-relative file, including paths with spaces."""
    if not path or path.startswith(("/", "~")) or re.search(r"[:\\\x00-\x1f]", path):
        return None
    try:
        relative = Path(path).resolve().relative_to(Path.cwd()).as_posix()
    except (ValueError, OSError, RuntimeError):
        return None
    safe = b"abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-._~/"
    return "../" + "".join(chr(c) if c in safe else f"%{c:02X}" for c in relative.encode())


def tried(name, fields, state):
    """Try and Owner tried on an item or phase: the tag's ending, the li's extra class and the Try row.

    Serves is never drawn. A malformed Owner tried warns and counts as no line; an empty one, or an
    empty Try, counts as absent. A done item with a Try step and no valid tried line is untried.
    """
    raw = fields.get("Owner tried", "").strip()
    valid = TRIED.match(raw) if raw else None
    if raw and not valid:
        warn(f'{name}: Owner tried is not "YYYY-MM-DD — love|ok|meh": {raw}')
    step_text = fields.get("Try", "").strip()
    ending, flag = "", ""
    if state == "done" and valid:
        ending = f" · tried {display_date(valid[1])} · {valid[2].lower()}"
    elif state == "done" and step_text:
        ending, flag = " · shipped, untried", " untried"
    return ending, flag, [{"step": step_text}] if step_text else []


def step(fields, state, checklist, feeds):
    tag = {"done": "Working", "now": "In progress", "next": "Coming", "paused": "Paused"}[state]
    ships = fields.get("Ships", "")
    if state == "done":
        completed = re.search(rf"\bcompleted\s+({ISO_DATE})\b", checklist)
        if completed:
            ships = completed[1]
    if ships:
        tag += " · " + display_date(ships)
    ending, flag, try_row = tried(fields["Nickname"], fields, state)

    plan = fields.get("Plan", "")
    href = plan_link(plan)
    if plan and not href:
        warn(f"{fields['Nickname']}: Plan is outside the repo or not a relative path: {plan}")
    return {
        "state": state, "flag": flag, "mark": "✓" if state == "done" else "",
        "nickname": fields["Nickname"], "benefit": fields["Owner can try"], "try": try_row,
        "status": fields["Status"], "tag": tag + ending,
        "feeds": [{"names": ", ".join(feeds)}] if feeds else [],
        "link": [{"path": plan, "href": href}] if href else [],
        "plain": [{"path": plan}] if plan and not href else [],
    }


def queued(name, fields):
    """One item the owner queued: its state is stated, not derived from a checklist."""
    state = fields.get("State", "").lower()
    if state not in ("done", "now", "next", "paused"):
        raise ValueError(f"{name}: State must be done, now, next or paused")
    for key in ("Benefit", "Status"):
        if not fields.get(key):
            raise ValueError(f"{name}: missing {key}")
    tag = {"done": "Done", "now": "In progress", "next": "Coming", "paused": "Paused"}[state]
    if fields.get("Tag"):
        tag += " · " + fields["Tag"]
    if fields.get("Ships"):
        tag += " · " + display_date(fields["Ships"])
    ending, flag, try_row = tried(name, fields, state)
    return {"state": state, "flag": flag, "mark": "✓" if state == "done" else "", "nickname": name,
            "benefit": fields["Benefit"], "try": try_row, "status": fields["Status"], "tag": tag + ending}


def card(name, fields, jobs, phases):
    feeders = list(phases)
    for job in jobs:
        label, _, status = job.partition(" · ")
        if not label.strip() or not status.strip():
            raise ValueError(f"{name}: expected Job in the form name · status")
        feeders.append({"name": label.strip(), "status": status.strip()})
    if not feeders:
        raise ValueError(f"{name}: card has no feeders")
    return {"nickname": name, "benefit": fields.get("Benefit", ""), "feeders": feeders}


def page_data(text, slug, current):
    heading = re.search(r"^# Roadmap:[ \t]*(.*)$", text, re.M)
    project = heading[1].partition(" — ")[0].strip() if heading else ""
    if not project:
        raise ValueError("expected # Roadmap: <Project>")

    checks = defaultdict(list)
    for line in text.splitlines():
        match = CHECK.match(line)
        if match:
            checks[phase_key(match[2])].append((match[1] != " ", line))

    updated, payoff = "", ""
    cards, phases, queue = [], [], []
    feeders = {}
    names, renamed = set(), set()
    omitted, undrawn = [], []
    for section, title, folded, body in blocks(text):
        pairs = [(key, value.strip()) for key, value in FIELD.findall(body)]
        fields = dict(pairs)
        if not section and not title:
            updated = display_date(fields.get("Updated", ""), stamp=True)
        elif section == "Where this ends up" and not title:
            payoff = re.split(r"\n\s*\n", body.strip(), maxsplit=1)[0]
        elif section == "Queued by you" and title:
            if len(title.split()) > 5:
                raise ValueError(f"{title}: queue nickname exceeds five words")
            if title in names:
                raise ValueError(f"duplicate nickname: {title}")
            names.add(title)
            queue.append(queued(title, fields))
            continue
        elif section == "Always on" and title:
            if len(title.split()) > 3:
                raise ValueError(f"{title}: card nickname exceeds three words")
            if title in feeders or title in names:
                raise ValueError(f"duplicate card nickname: {title}")
            feeders[title] = []
            names.add(title)
            cards.append((title, fields, [v for k, v in pairs if k == "Job"]))
        elif match := HEADING.fullmatch(title):
            number = match[1]
            lines = checks[phase_key(number)]
            nickname = fields.get("Nickname")
            if not nickname:
                if section == "Phase Details" and not folded and any(not done for done, _ in lines):
                    omitted.append(f"Phase {number}")
                continue
            if len(nickname.split()) > 3:
                raise ValueError(f"Phase {number}: nickname {nickname} exceeds three words")
            if nickname in names:
                raise ValueError(f"Phase {number}: duplicate nickname {nickname}")
            names.add(nickname)
            for key in ("Owner can try", "Status"):
                if not fields.get(key):
                    raise ValueError(f"Phase {number} ({nickname}): missing {key}")
            if len(lines) != 1:
                raise ValueError(f"Phase {number} ({nickname}): expected one checklist line, got {len(lines)}")
            stated = fields.get("State", "").lower()
            if stated and (stated not in ("now", "next", "paused") or lines[0][0]):
                raise ValueError(f"Phase {number} ({nickname}): State must be now, next or paused, "
                                 "on an unticked phase; tick the checklist line for done")
            phases.append((fields, *lines[0]))
        else:
            if title and ("Benefit" in fields or "State" in fields):
                undrawn.append(f"{section} / {title}")
            continue
        if fields.get("Renamed from"):
            renamed.add(fields["Renamed from"])

    if not payoff:
        raise ValueError("missing first paragraph under Where this ends up")
    if omitted:
        warn("not on the page (no Nickname): " + ", ".join(omitted))
    if undrawn:
        warn("not on the page (this template draws no such section): " + ", ".join(undrawn))
    if not phases:
        warn(f"{ROADMAP} has no phases on the page")
    for name in current.names:
        if name not in names and name not in feeders and name not in renamed:
            warn(f"{name} disappeared from the page without Renamed from")

    # Stable partition keeps document order within both groups, including feeders.
    # An unticked phase with a State line shows that state. Without one, the first such
    # phase is now and the rest are next, as before.
    # If any unticked phase states now, every unticked phase without a State is next.
    steps, counts = [], {"done": 0, "now": 0, "next": 0, "paused": 0}
    derived_now = any(not done and f.get("State", "").lower() == "now" for f, done, _ in phases)
    for fields, done, line in sorted(phases, key=lambda p: not p[1]):
        stated = fields.get("State", "").lower()
        if done:
            state = "done"
        elif stated:
            state = stated
        else:
            state = "next" if derived_now else "now"
            derived_now = True
        counts[state] += 1
        feeds = [s.strip() for s in fields["Feeds"].split(",")] if "Feeds" in fields else []
        for name in dict.fromkeys(feeds):
            if name not in feeders:
                raise ValueError(f"{fields['Nickname']}: Feeds names unknown card {name!r}")
            feeders[name].append({"name": fields["Nickname"], "status": fields["Status"]})
        steps.append(step(fields, state, line, feeds))
    band = [card(name, fields, jobs, feeders[name]) for name, fields, jobs in cards]
    return {
        "project": project, "updated": updated, "payoff": payoff,
        "artifact": [{"slug": slug}] if slug else [],
        "search": f"A one-page benefits roadmap for {project}: what works now, "
                  "what is in progress and what is coming.",
        "queue": [{"items": queue}] if queue else [],
        "with_cards": [{"cards": band}] if band else [],
        "without_cards": [] if band else [{}],
        "steps": steps, **counts,
        "paused_tally": [{"paused": counts["paused"]}] if counts["paused"] else [],
    }


# Each section repeats a piece of the installed layout. Substitute values only
# once, so a field containing markup or another template token stays plain text.
TOKEN = re.compile(r"<!-- #(\w+) -->(.*?)<!-- /\1 -->|{{(\w+)}}", re.S)


def render(template, data):
    def fill(match):
        section, body, key = match.groups()
        if section:
            return "".join(render(body, row) for row in data[section])
        return escape(str(data[key]), quote=False).replace('"', "&quot;")

    return TOKEN.sub(fill, template)


def build_page():
    text = ROADMAP.read_text(encoding="utf-8")
    # Ignore examples in fenced code and HTML comments, including the starter slug.
    text = re.sub(r"(?ms)^ {0,3}(`{3,}|~{3,})[^\n]*\n.*?^ {0,3}\1[ \t]*$", "", text)
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    slug = artifact(text)

    if PAGE.parent.is_symlink() or PAGE.is_symlink():
        raise ValueError(f"refusing to follow a symlink to {PAGE}")
    if PAGE.exists() and (not PAGE.is_file() or PAGE.stat().st_nlink > 1):
        raise ValueError(f"{PAGE} must be a regular file without other links")
    current = PageInfo(PAGE.read_text(encoding="utf-8") if PAGE.exists() else "")
    for old in current.slugs:
        if old != slug:
            raise ValueError(f"Artifact mismatch: {PAGE} has {old}, {ROADMAP} has "
                             f"{slug or '(absent)'}. Correct {ROADMAP}. To change the "
                             f"slug on purpose, delete {PAGE} and render again.")

    data = page_data(text, slug, current)
    template = TEMPLATE.read_text(encoding="utf-8")
    # A template from an older kit may not draw every section the source fills.
    for key in ("queue", "paused_tally"):
        if data[key] and f"<!-- #{key} -->" not in template:
            warn(f"{TEMPLATE} cannot draw the {key.replace('_', ' ')} section; refresh the template")
    html = render(template, data)
    # An older, hand-filled template cannot carry the publishing metadata.
    result = PageInfo(html)
    if result.search != [data["search"]] or result.slugs != ([slug] if slug else []):
        raise ValueError(f"check the metadata in {TEMPLATE} or refresh the template")
    return html


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="validate without writing the page")
    args = parser.parse_args()
    try:
        html = build_page()
        if not args.check:
            PAGE.parent.mkdir(exist_ok=True)
            PAGE.write_text(html, encoding="utf-8")
    except (OSError, ValueError, KeyError) as exc:
        print(f"roadmap-page: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
