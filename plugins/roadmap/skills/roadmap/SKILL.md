---
name: roadmap
description: "Run the shared check for “docs check” or “are the docs in step?” Build, check and refresh a project's benefits roadmap page (docs/roadmap.html), generated from .planning/ROADMAP.md and never hand-edited. Check names every item whose page, status or evidence has drifted. Use for /roadmap, \"build a roadmap page\", \"roadmap check\", \"is the roadmap stale\", \"refresh the roadmap\", and at resume in any project that has docs/roadmap.html."
---

# roadmap

The project's owner reads where it stands from its roadmap page. A page goes stale when
nothing updates it as the work moves. This skill keeps one source per project, renders the
page from it, and checks both against reality.

- **Source of truth:** `.planning/ROADMAP.md`, in the roadmap kit's field format (the field
  table in the kit's `templates/benefits-roadmap.md`). Every fact on the page comes from it.
- **The page:** `docs/roadmap.html`, rendered by the roadmap kit. Never edit it by hand. The
  look lives only in the kit's template.
- **The kit** is two files, `tools/roadmap-page.py` and `templates/benefits-roadmap.html`,
  plus the field reference `templates/benefits-roadmap.md`. A copy may ship beside this skill
  in `kit/`; read its field reference before you write a source.
- **Scripts** (in this skill's `scripts/`; run them with `python3`, from anywhere):
  - `roadmap_render.py --root <project> [--check]` renders the page. It finds the kit in the
    project's own `method/`, else at `$ROADMAP_KIT`, else in this skill's `kit/`. The kit must be v1.44 or later (the
    "Queued by you" band). A project's own `method/` copy can be older: if it is, pass
    `--kit <a newer roadmap-page.py>`, such as the one in this skill's `kit/tools/`. Exit 3
    means the page rendered but the kit could not draw some items, named on stderr: do not
    publish it.
  - `roadmap_drift.py --root <project>` prints one line per finding and exits 1 when any:
    `PAGE` (the page disagrees with a fresh render: item missing, extra, other state, other
    order, a hand edit, or an item the kit's template cannot draw), `DRIFT` (an item's status
    disagrees with its evidence), `WARN` (an alignment field below is missing or wrong;
    never fails the run),
    `UNVERIFIED` (not done, no evidence, last checked 7 or more days ago). `UNCHECKED` lines
    name evidence it could not read; they do not fail the run.

For “docs check”, follow the section below. For roadmap requests without a source, run **adopt**. Asked whether
the page is current, run **check**. Otherwise, and at every resume, run **refresh**.

## Docs check

For “docs check” or “are the docs in step?”, run
`python3 "<SKILL_DIR>/scripts/docs_check.py" --root <project>` with this skill's directory
in place of `<SKILL_DIR>`. Report the findings and summary, then stop without editing.
Exit 1 means findings and 2 means a check failed. Codex has no plugin hooks, so run this
at the start of a Codex session.

## States

A queue item states its `**State**:` as `done`, `now`, `next` or `paused`. A phase is done
when its checklist line is ticked. An unticked phase may state `**State**: now`, `next` or
`paused`; without one, the kit shows the first unticked phase as now and the rest as next.
That default is often false, so the drift check holds it to the evidence: a phase or item
shown as now whose start is not true is DRIFT, and should state `next`. A paused item keeps
its true Started evidence. The kit draws `paused` and a phase State line from v1.45;
on an older kit, the check names them as items the template cannot draw.

## Evidence fields

Each queue item or nicknamed phase may carry these lines. The renderer ignores them; the drift
check reads them. Each holds one fact a script can check:
`pr: owner/repo#N`, `commit: <repo path>@<ref>`, `file: <path>`, `card: <path> :: <text>`.

- `**Done when**:` all true means the item is done (a PR merged, a commit on the default branch).
- `**Started when**:` any true means the item has started.
- `**Moves when**:` true means the Status line is out of date, whatever the state (the build
  landed, the owner parked it). Write one whenever the Status line names a next step.
- `**Checked**: YYYY-MM-DD` the day someone last confirmed this item by hand.

Give every item that is not done at least one fact. Prefer a fact that lives in a repo (a
commit, a PR, a decision file) over a line in a state card, because cards get rewritten.

## Alignment fields

Three more optional lines keep the roadmap near the vision and every slice in front of its owner:

- `**Serves**: 3 · Offline first` names a principle from `VISION_AND_PRINCIPLES.md`. Copy
  its number and exact title so the check catches a rename. A bare `3` checks only that
  principle 3 exists. Older references by title still work.
- `**Try**: <one-minute step>` says what the owner does to see the item work.
- `**Owner tried**: YYYY-MM-DD — love|ok|meh` records the owner trying it. Write it only from the
  owner's own words; never infer it from a test run.

The check prints `WARN` lines for these and never fails on them: a done item with a `Try`
line and no valid `Owner tried` line is "shipped, untried" (a done item with no `Try` line never is,
so old phases are not backfilled; the kit's page from v1.45 marks the same items); an open item with no `Serves` line serves no
principle; a `Serves` that names no principle in the vision; a malformed `Owner tried`.
The check also flags a changed principle title. When the project has a GitHub remote and
`gh` is available, it lists PRs merged after `Updated` that no item's `pr:` evidence names.
Otherwise a `NOTE` counts local commits after that date, excluding bookkeeping.

`roadmap_drift.py --commits` adds the share of non-bookkeeping commits since the
roadmap's `Updated` date that match no roadmap item, labeled by a local model through
[Ollama](https://ollama.com) (`--model`, default `qwen3.8:27b-q8_0`). It needs Ollama
running; without it, skip `--commits`. Save the labels with `--commit-labels <file>` and
check a sample of at least 20 by hand before you report the share; report the agreement rate
beside it. A commit the model could not label is `UNCHECKED`, never on-roadmap.

At refresh, put each "shipped, untried" item's **Try** step to the owner as a question rather
than filling the field yourself.

## adopt — give a project its source and page

1. **Find the facts, wherever the project keeps them.** Look for its plan before you write one:
   `.planning/ROADMAP.md` and `.planning/STATE.md`; a ROADMAP, PLAN or STATE file in a subfolder
   (`find . -maxdepth 3 -iname '*roadmap*' -o -iname '*state*.md' -o -iname '*plan*.md'`, skipping
   `node_modules` and `.git`); decision records (`decisions/`, `docs/adr/`, `DECISIONS.md`); any
   session state file the project keeps (newest checkpoint only); `WORKLOG.md`; and an
   existing `docs/roadmap.html`. A hand-built page is a source too: carry over its nicknames,
   benefits, status lines, cards and queue items word for word, so the first render matches
   what the owner already reads.
2. **Write `.planning/ROADMAP.md`** in the field format: the `# Roadmap: <Project>` heading,
   `**Updated**:` today, `**Artifact**:` the page's published slug if one exists, the payoff
   under `## Where this ends up`, cards under `## Always on`, items the owner queued outside
   the phases under `## Queued by you` (each with `**State**:` done, now or next), and one
   nicknamed phase per step on the trail. Keep the project's existing phase text; add fields,
   do not rewrite its plan. In a GSD repo, add the fields to GSD's own ROADMAP.md.
3. **Add evidence** to every open item. If the project has a vision, give each open item
   a checked `Serves` line with the principle's number and title. Delegate the hunt for
   facts to a helper when it spans several repos; check each fact it returns by running the
   drift check, not by reading its report.
4. **Render and check:** `roadmap_render.py --root .`, then `roadmap_drift.py --root .`. Fix
   the source until the check prints only findings the owner should see.
5. **Offer the edit hook once** on Claude Code (project `.claude/settings.json`; it re-renders
   the page each time `.planning/ROADMAP.md` is written and reminds the session to republish),
   with `<SKILL_DIR>` replaced by the absolute path of this skill's directory:
   `{"matcher": "Write|Edit|MultiEdit", "hooks": [{"type": "command", "command": "python3 \"<SKILL_DIR>/hooks/roadmap_rerender.py\""}]}`
   under `hooks.PostToolUse`. Install it only on the owner's yes. Skip the offer when a plugin
   already runs it: a `hooks/hooks.json` two folders above this skill's directory names
   `roadmap_rerender.py`. Other engines have no such hook; re-render after each edit instead.
6. **Publish** as in refresh step 4, and add one line to the project's CLAUDE.md: "Edit
   `.planning/ROADMAP.md`, never `docs/roadmap.html`; the `roadmap` skill renders and checks it."

## check — is the page current?

Run `roadmap_drift.py --root .` and report in plain words: one line per finding, the item's
nickname first, then what changed and the evidence. Say how many items have no evidence. Do
not edit anything in check mode.

## refresh — bring the page up to date

1. Run the drift check.
2. For each `DRIFT` or `UNVERIFIED` item, read its evidence and update the source: its
   `**State**:` (or its checklist tick, for a phase), its Status line in plain words, and its
   evidence lines, so the next check passes for a true reason. Write a new `**Moves when**:`
   for the step that is next. An item with no evidence you can find gets `**Checked**:` today
   only after you confirmed it from the repo or the person who owns it; otherwise leave it
   flagged and say so. Where a vision exists, verify which principle each open item serves
   and write its number and title as `**Serves**: 3 · Offline first`. Resolve any mismatch
   with the owner before replacing an old title. Set `**Updated**:` to today.
3. Render, then run the check again. It must print no `PAGE`, `DRIFT` or `UNVERIFIED` line. A
   line you cannot clear goes to the owner as one sentence, not into the page.
4. **Publish.** The project's commit rule wins over the kit's "commit the field before you
   publish" (`benefits-roadmap.md`, Publishing p2 and p6). Where this session may commit,
   follow the kit. Where commits need the owner's word, publish the rendered page uncommitted,
   say so in the report, and leave the `**Artifact**:` field for the next commit the owner
   allows. If the project keeps a session state file, put the kit's pending line there;
   otherwise skip it and say so.
   - **With an artifact-publishing tool** (Claude's artifact tools, such as `publish_files`):
     find the page's artifact by the `**Artifact**:` slug, else among your own artifacts by
     the page `<title>`, and republish `docs/roadmap.html` to it, keeping its sharing mode.
     Create a new artifact only when none exists, then write its slug into `**Artifact**:` and
     render again. Show it in a side pane when the host offers one.
   - **Without one:** the page is the file. Tell the owner its path, `docs/roadmap.html`, to
     open in a browser, and leave `**Artifact**:` empty.
5. Commit `.planning/ROADMAP.md` and `docs/roadmap.html` together only when the project's own
   rules let this session commit; otherwise leave them for the owner and say so.

## When to run

- **At session start:** the Claude Code plugin runs `roadmap_drift.py --hook` offline.
  It prints one line when the page or items need attention. Run “docs check” for details
  and PR checks.
- **At resume and before a save:** refresh, in any project with `docs/roadmap.html`.
- **When an item finishes, is added or is reprioritized:** edit `.planning/ROADMAP.md`; the
  edit hook re-renders, and you republish.
- **Never** by editing `docs/roadmap.html`, and never from a git hook: only a session can
  publish the page.
