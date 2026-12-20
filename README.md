# project-docs

Three plugins that keep a repo's documents honest, for Claude Code and Codex. Install any
one, two or all three; each works alone.

- **how-it-works** writes `HOW_IT_WORKS.md`, a short architecture explainer, and renders it
  as an HTML manual (`USER-MANUAL.html`).
- **roadmap** builds `docs/roadmap.html` from `.planning/ROADMAP.md`, then checks that every
  item's status matches the evidence (a merged PR, a commit, a file).
- **vision-and-principles** harvests a repo's decision records into
  `VISION_AND_PRINCIPLES.md`, interviews you to confirm them, and flags when new decisions
  have left it behind.

Each skill shows you a draft and asks before it overwrites a document you already have.

## Install

Add the repo once, then install the plugins you want.

**Claude Code**

```bash
claude plugin marketplace add petergiordano/project-docs
```

```bash
claude plugin install how-it-works@project-docs
```

```bash
claude plugin install roadmap@project-docs
```

```bash
claude plugin install vision-and-principles@project-docs
```

Inside a session the same thing is `/plugin marketplace add petergiordano/project-docs`, then
`/plugin install <name>@project-docs`. Start a new session afterward.

**Codex**

```bash
codex plugin marketplace add petergiordano/project-docs
```

```bash
codex plugin add how-it-works@project-docs
```

```bash
codex plugin add roadmap@project-docs
```

```bash
codex plugin add vision-and-principles@project-docs
```

Start a new Codex session afterward.

**Together.** The three know about each other's files but need none of each other's code.
With vision-and-principles' document in a repo, roadmap checks that each open item names the
principle it serves; without one, roadmap skips that check.

## Use

Ask in plain words, in the repo you want documented:

- "Generate a HOW_IT_WORKS.md for this repo" (or `/how-it-works`)
- "Build a roadmap page for this project" or "is the roadmap stale?" (or `/roadmap`)
- "Draft a VISION_AND_PRINCIPLES.md from our decisions" (or `/vision-and-principles`)

## What you need

- **Python 3.9+** on your PATH as `python3`. The helper scripts use only the standard library.
  On Windows, where Python is often `python` or `py`, the Claude Code hooks below will show
  an error at each session start until `python3` runs.
- **git**, for the roadmap and vision staleness checks. The **GitHub CLI** (`gh`) lets the
  roadmap check read PR state; without it, PR evidence is reported as unchecked.
- **Optional: [Ollama](https://ollama.com)** with a local model, for two bulk-labeling steps
  (roadmap `--commits`, the vision crossing check). The scripts default to
  `qwen3.8:27b-q8_0`, a download of about 30 GB; pass `--model <a model you have pulled>` to
  use another. Without Ollama, Claude or Codex does that labeling itself.

## Hooks (Claude Code)

Each plugin registers only its own hooks, and each does nothing unless the file it serves
exists and the skill made it:

- **how-it-works:** at session start, refresh `USER-MANUAL.html` if a generated
  `HOW_IT_WORKS.md` is newer; after an edit to that file, re-render the manual.
- **roadmap:** after an edit to `.planning/ROADMAP.md`, re-render `docs/roadmap.html`, but only
  if the kit rendered that page; a hand-made page is never overwritten.
- **vision-and-principles:** at session start, print one line if `VISION_AND_PRINCIPLES.md` is
  behind the repo's decisions.

Codex has no plugin hooks, so there you ask the skill to re-render.

## The roadmap kit

The roadmap page's look comes from a small kit bundled in
`plugins/roadmap/skills/roadmap/kit/`: `tools/roadmap-page.py`, its HTML template, and
`templates/benefits-roadmap.md`, which documents the `.planning/ROADMAP.md` field format.
`KIT-VERSION` names the version, and `kit/README.md` says which parts of the kit's notes
apply here. A project that keeps its own copy of the kit under `method/` uses that copy
instead; set `ROADMAP_KIT` to a `roadmap-page.py` to use any other copy.

## Terms

- **GSD** is [Get Shit Done](https://github.com/gsd-build/get-shit-done), a planning workflow
  that keeps `.planning/ROADMAP.md` and phase `*-SUMMARY.md` files. These skills work with it
  but do not need it.
- **ADR** is an architecture decision record: a short file saying what was decided, what was
  rejected, and why. `vision-and-principles` builds on them.

## License

MIT. See `LICENSE`.
