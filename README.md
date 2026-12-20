<p align="center">
  <img src="assets/hero.png" width="900" alt="project-docs: three plugins for Claude Code and Codex. Keep a repo's documents honest: why it exists, what ships next, and how it runs today.">
</p>

Three plugins for Claude Code and Codex. Each one owns one document in your repo, and checks
keep the three in step as the code moves. Install any one, two or all three; each works alone.

| Plugin | Writes | What you get |
|---|---|---|
| **vision-and-principles** | `VISION_AND_PRINCIPLES.md` | What matters: the principles your decisions keep proving, and the lines the project won't cross |
| **roadmap** | `.planning/ROADMAP.md` → `docs/roadmap.html` | What ships next, which principle each slice serves, and whether you've tried what shipped |
| **how-it-works** | `HOW_IT_WORKS.md` → `USER-MANUAL.html` | How the project runs today, in a manual a newcomer can read in five minutes |

## How the three fit

<p align="center">
  <img src="assets/fit.png" width="900" alt="Diagram: new decisions are checked against the vision; the vision feeds each roadmap slice's Serves line and points to how-it-works for today's facts; the roadmap hands the owner a Try step and records Owner tried; the repo is scanned into how-it-works.">
</p>

- **The vision says what matters.** New decisions are checked against it; one that crosses a
  refusal comes back to you as a single A/B/C question.
- **The roadmap shows what ships, and why.** Each slice names the principle it serves and a
  one-minute way to try it. A check holds every slice to evidence in the repo: a merged PR, a
  commit, a file.
- **How-it-works says how it runs today.** Who works the project, what it connects to, and how
  to run it, kept in step with the code. The vision points here for present-day facts, so it
  only changes when a belief changes.
- **You close the loop.** A slice isn't finished until you've tried it; your verdict goes on
  the roadmap in your own words.

## See it on a sample project

These come from running the three plugins on **Trailhead**, a made-up app for planning group
hikes. Every page and every line of check output below is real.

### vision-and-principles

<p align="center">
  <img src="assets/example-vision.png" width="900" alt="Trailhead's VISION_AND_PRINCIPLES.md: a North Star, one rule, three principles citing their ADRs, two refusals and one not-yet item. Beside it, the stale check reports 2 decisions behind, and the crossing check asks about ADR 0008, which crosses refusal R1.">
</p>

### roadmap

<p align="center">
  <img src="assets/example-roadmap.png" width="900" alt="Trailhead's rendered roadmap page: a paused queue item, two working phases (one tried, one shipped but untried), one in progress. Beside it, the drift check finds no drift and two warnings, and the source shows one slice with its Try, Serves and Done when lines.">
</p>

### how-it-works

<p align="center">
  <img src="assets/example-manual.png" width="900" alt="Trailhead's USER-MANUAL.html: the Today section, listing who works the project and what is in scope, beside the Registry of integrations, each with an active, pending or stub status.">
</p>

## Install

Add the repo once, then install the plugins you want.

**Claude Code**

```bash
claude plugin marketplace add petergiordano/project-docs
```

```bash
claude plugin install vision-and-principles@project-docs
claude plugin install roadmap@project-docs
claude plugin install how-it-works@project-docs
```

**Codex**

```bash
codex plugin marketplace add petergiordano/project-docs
```

```bash
codex plugin add vision-and-principles@project-docs
codex plugin add roadmap@project-docs
codex plugin add how-it-works@project-docs
```

Start a new session afterward. Inside Claude Code the same commands are
`/plugin marketplace add …` and `/plugin install …`.

## Use

Ask in plain words, in the repo you want documented:

- "Draft a VISION_AND_PRINCIPLES.md from our decisions" (or `/vision-and-principles`)
- "Build a roadmap page for this project" or "is the roadmap stale?" (or `/roadmap`)
- "Generate a HOW_IT_WORKS.md for this repo" (or `/how-it-works`)

Each skill shows you a draft and asks before it overwrites a document you already have. The
three know about each other's files but need none of each other's code: with a vision in the
repo, roadmap checks that each open slice names a principle; without one, it skips that check.

## Keep the three in step

Ask “docs check” or “are the docs in step?” in Claude Code or Codex. **Start each Codex
session with this check** (for example, `$roadmap docs check`). Codex has no plugin hooks.
From the directory containing a fresh clone, run the same check in a shell.

```bash
python3 project-docs/plugins/roadmap/skills/roadmap/scripts/docs_check.py --root <repo>
```

The check skips absent documents and names any document whose plugin is missing.
Set `PROJECT_DOCS_HOME` to the clone, the directory containing the three skills, or the
marketplace cache directory to choose another installation.

Write `**Serves**: 3 · Offline first` to catch a renamed principle. A bare `3` still works,
but it tells the check only which number to look for. The roadmap check also lists merged
PRs missing from the roadmap, or counts local commits when GitHub is unavailable.

## What you need

- **Python 3.9+** on your PATH as `python3`. The helper scripts use only the standard library.
  On Windows, where Python is often `python` or `py`, the Claude Code hooks will show an error
  at each session start until `python3` runs.
- **git**, for the roadmap and vision staleness checks. The **GitHub CLI** (`gh`) lets the
  roadmap check read PR state; without it, PR evidence is reported as unchecked.
- **Optional: [Ollama](https://ollama.com)** with a local model, for two bulk-labeling steps
  (roadmap `--commits`, the vision crossing check). The scripts default to
  `qwen3.8:27b-q8_0`, a download of about 30 GB; pass `--model <a model you have pulled>` to
  use another. Without Ollama, Claude or Codex does that labeling itself.

<details>
<summary><b>Hooks, the roadmap kit, and terms</b></summary>

### Hooks (Claude Code)

Each plugin registers only its own hooks, and each does nothing unless the file it serves
exists and the skill made it:

- **how-it-works:** at session start, flag changes to the repo's structure and refresh `USER-MANUAL.html` if a generated
  `HOW_IT_WORKS.md` is newer; after an edit to that file, re-render the manual.
- **roadmap:** at session start, summarize drift offline. After an edit to
  `.planning/ROADMAP.md`, re-render `docs/roadmap.html`, but only
  if the kit rendered that page; a hand-made page is never overwritten.
- **vision-and-principles:** at session start, print one line if `VISION_AND_PRINCIPLES.md` is
  behind the repo's decisions.

Codex has no plugin hooks, so there you ask the skill to re-render.

### The roadmap kit

The roadmap page's look comes from a small kit bundled in
`plugins/roadmap/skills/roadmap/kit/`: `tools/roadmap-page.py`, its HTML template, and
`templates/benefits-roadmap.md`, which documents the `.planning/ROADMAP.md` field format.
`KIT-VERSION` names the version, and `kit/README.md` says which parts of the kit's notes
apply here. A project that keeps its own copy of the kit under `method/` uses that copy
instead; set `ROADMAP_KIT` to a `roadmap-page.py` to use any other copy.

### Terms

- **ADR** is an architecture decision record: a short file saying what was decided, what was
  rejected, and why. `vision-and-principles` builds on them.
- **GSD** is [Get Shit Done](https://github.com/gsd-build/get-shit-done), a planning workflow
  that keeps `.planning/ROADMAP.md` and phase `*-SUMMARY.md` files. These skills work with it
  but do not need it.

</details>

## License

MIT. See `LICENSE`.
