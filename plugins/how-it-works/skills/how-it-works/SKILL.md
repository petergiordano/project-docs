---
name: how-it-works
description: Run the shared check for “docs check” or “are the docs in step?” Use this skill when the user runs /how-it-works or asks to generate a HOW_IT_WORKS.md for a repository. Also triggers on "explain how this project works", "generate a how-it-works doc", "create a project explainer", "document how this repo works", or similar requests. Scans the repo and produces a standardized project explainer document with structural fingerprinting, annotation preservation, and agent-maintained registry sections.
---

Scan the repository, assemble the standard outline, generate accurate content at architecture altitude, embed a structural fingerprint, preserve any user annotations and agent-maintained sections, and write `HOW_IT_WORKS.md` at the project root.

## Docs check

For “docs check” or “are the docs in step?”, run
`python3 "<SKILL_DIR>/scripts/docs_check.py" --root <project>` with this skill's directory
in place of `<SKILL_DIR>`. Report the findings and summary, then stop without editing.
Exit 1 means findings and 2 means a check failed. Codex has no plugin hooks, so run this
at the start of a Codex session.

## Step 1 — Parse invocation flags

Check if the user passed `--force` flag. If yes, skip the confirmation flow in Step 8 and write the file directly. Default: no force.

## Step 2 — Check for existing HOW_IT_WORKS.md

Read `HOW_IT_WORKS.md` if it exists at the project root.

If it exists:
- Extract all `<!-- how-it-works-note: ... -->` annotations. For each annotation, record: the full annotation text, and the nearest preceding `##` heading (the section it belongs to). Store these as a list for re-insertion in Step 7.
- Extract the full `<!-- agent-maintained: start -->` ... `<!-- agent-maintained: end -->` block verbatim, if present. Store it for re-insertion in Step 7. This block is never regenerated — only preserved.
- Extract the existing `<!-- how-it-works-meta ... -->` fingerprint block if present. Store it to compare against the new fingerprint in Step 8.
- Note whether `hook_offer: skipped` appears anywhere in the fingerprint block.

If it does not exist: skip ahead. No annotations, agent-maintained block, or fingerprint to collect.

## Step 3 — Scan the repository

Read and list these sources to understand the project. Use the Read and Bash tools as needed.

**Directory structure:**
- List files and directories at project root (1 level deep). Exclude hidden dirs and `node_modules`.

**Config files at root — check for existence of:**
`package.json`, `pyproject.toml`, `Cargo.toml`, `go.mod`, `Makefile`, `Dockerfile`, `docker-compose.yml`, `vercel.json`, `.github/workflows/`, `tsconfig.json`, `next.config.js`, `next.config.ts`, `next.config.mjs`, `vite.config.js`, `vite.config.ts`, `webpack.config.js`, `.env.example`, `.env.local`

**Read these files if they exist:**
- `package.json` — extract: `name`, `description`, `scripts` (start, build, test, dev), `dependencies`, `devDependencies`, `main`
- `pyproject.toml` — extract: `[project] name`, `description`, `dependencies`, `[project.scripts]`
- `Cargo.toml` — extract: `[package] name`, `description`
- `go.mod` — extract: module name
- `CLAUDE.md` — extract: project purpose, role definitions, active skills, key constraints
- `README.md` — extract: project description, setup instructions, key commands
- `.planning/PROJECT.md` (if exists) — GSD project context
- `.planning/STATE.md` (if exists) — current phase, decisions

**Source structure:**
- List `src/` directory (1 level deep) if it exists
- List `app/` directory (1 level deep) if it exists
- List `lib/` directory (1 level deep) if it exists
- Check for: `prisma/schema.prisma`, `drizzle/`, `migrations/`, `schema/` — database indicators
- Check for: `api/`, `routes/`, `handlers/`, `controllers/` — API layer indicators
- Check for: `tests/`, `test/`, `__tests__/`, `spec/` — test directory indicators
- Check for: `.github/workflows/` — CI/CD indicators

**Registry detection — scan source files for runtime integrations:**

Search `src/`, `lib/`, `connectors/`, `app/`, and root `.py`/`.ts`/`.js` files for evidence of runtime dependencies. Build a list of detected components for the Registry in Step 6. Only include components with clear evidence of active use — not just an import that may be unused.

| What to look for | Type | Component name |
|---|---|---|
| Python HTTP client imports (requests, httpx, aiohttp) or JS equivalents (axios, node-fetch) in use | `HTTP API` | Extract base URL or domain from network call sites if readable |
| Python or JS database adapter imports (sqlite3, psycopg2, asyncpg, mongoose, prisma) | `database` | Extract DB name or connection string |
| SSH/SFTP library imports (paramiko, ftplib) | `SFTP` | Extract hostname if present |
| Python subprocess module or Node.js child_process module in active use | `CLI` | Extract command name from call arguments |
| Named service SDK imports: boto3, stripe, sendgrid, apify-client, twilio, or similar | `SDK→API` | Use SDK or service name |

## Step 4 — Compute the structural fingerprint

Build the fingerprint object from what you found in Step 3:

| Field | How to compute |
|-------|----------------|
| `top_level_dirs` | All non-hidden directories at root, excluding: `node_modules`, `.git`, `__pycache__`, `.next`, `dist`, `build`, `.vercel`. Skip `docs/` when it contains only `roadmap.html`. |
| `config_files` | Names of config files found at root from the check list in Step 3 |
| `entry_points` | From `package.json` `main` or `scripts.start`; `pyproject.toml` entry points; `src/index.*` / `src/main.*` / `app/page.*` / `main.go` / `src/lib.rs` if they exist |
| `tech_stack` | Major frameworks found in dependencies: `next`, `react`, `vue`, `angular`, `svelte`, `fastapi`, `flask`, `django`, `express`, `hono`, `prisma`, `drizzle`, `tailwind`, `shadcn`, `zod`, `trpc` — list only what is actually present |
| `test_command` | `package.json` `scripts.test`; or `Makefile` test target; or `pyproject.toml` test script; or `null` |
| `build_command` | `package.json` `scripts.build`; or `Makefile` build target; or `null` |
| `deploy_method` | `vercel-git` if `vercel.json` exists; `docker` if `Dockerfile` exists; `github-actions` if `.github/workflows/` has a deploy step; `manual` if none; `null` if no deployment artifacts |

## Step 5 — Determine applicable sections

**Skill-owned sections** — regenerated on every run. OMIT sections that do not apply; do NOT leave empty placeholders.

| Section | Include when | Omit when |
|---------|-------------|-----------|
| `## In Plain Terms` | Project has domain-specific concepts, industry terminology, financial/scientific/research context, or a purpose not self-evident to a non-technical reader | Pure dev tools (formatters, linters, test runners, CLI utilities) where the purpose is self-evident from the name |
| `## What This Project Does` | Always | Never |
| `## How It's Organized` | Always | Never |
| `## How It Runs` | Has an entry point, runtime, or start command | Pure library, static collection, or template repo |
| `## Today` | The repo is worked by named roles or seats (a roster file, a roles section in `CLAUDE.md` or `AGENTS.md`, session state files), names other repos in scope, or has a `VISION_AND_PRINCIPLES.md` | A single-person repo with no seats, no repos in scope and no vision document |
| `## The Core Flow` | Has a clear request flow, data pipeline, or primary execution path | Collections, bare scaffolds, toolkits with no primary flow |
| `## Key Concepts & Patterns` | Has architectural patterns, custom abstractions, or non-obvious design decisions | Trivial CRUD with no notable patterns |
| `## How to Work on It` | Always | Never |
| `## What to Know Before Changing Things` | Has non-obvious constraints, required env vars, or deployment coupling | Completely self-contained with no external surprises |

**Agent-maintained sections** — always included, every project, every run. On first run: initialize with templates from Step 6. On regeneration: restore verbatim from Step 2 extraction. The skill never overwrites these.

| Section | Purpose |
|---|---|
| `## Registry` | Runtime integrations: APIs, CLI tools, services, databases this system connects to. Auto-populated on first run from Step 3 detection; coding agent maintains thereafter. |
| `## Assumptions` | Things the system takes as given that would cause silent or wrong output if they changed. |
| `## Configurables` | Hardcoded thresholds, paths, and parameters — the knobs that exist but aren't in a config file yet. |
| `## Update Protocol` | Generic instructions for the coding agent after each phase. Operates against the Registry; never enumerates specific items. |

## Step 6 — Generate content

Write each applicable section following these rules. These are locked — honor all of them.

**Altitude rule:** Write at architecture level, not feature inventory. Ask: "If I add a new feature following existing patterns, would this section need updating?" If yes, you wrote too low. Rewrite higher.

**Concrete over generic:** Use actual file paths, command names, and config keys. Never "the config file" when you can write `.env`.

**Factual density:** Lists over paragraphs. Each bullet conveys one discrete fact.

**Length budget:** Target ~165 lines total. Hard ceiling: 215 lines. Skill-owned sections: 10–15 lines each. Agent-maintained sections: table rows only, no prose beyond the one-line header description. If content would push past the ceiling, cut to essentials — this document is an entry point, not comprehensive documentation. More detail belongs in a linked doc or diagram.

---

**Skill-owned section guidance:**

`## In Plain Terms`
- 4–8 short sentences. No sentence over 20 words.
- Define each domain term inline the first time it appears. Example: "Kalshi is a regulated prediction market where users trade yes/no contracts on future events."
- Explain the outcome in human terms — what does someone get from this project running successfully?
- Prose, not bullets. Plain English reads better as sentences for a non-technical reader.
- Banned words (without a plain-language definition first): API, pipeline, schema, binary, candlestick, RSA, endpoint, payload, webhook, cron, daemon, ORM.

`## What This Project Does`
- Core purpose in 2-3 sentences. Who or what uses it. What problem it solves.
- Do NOT list features or describe the UI.

`## How It's Organized`
- One line per top-level directory with its purpose. Monorepo: call out package/app structure. File naming conventions if they exist.

`## How It Runs`
- Entry point(s) and what starts them. Runtime with version if known. Key dependencies and their role (major frameworks only). Required env vars with notes on which have defaults.

`## Today`
- The one home for present-tense facts about how the project runs: who works it, what it touches,
  with which tools. A `VISION_AND_PRINCIPLES.md` points here and holds none of these facts itself.
- Open with `As of YYYY-MM-DD:` (the run date). Then three bullets, at most 12 lines in all:
  - **Seats:** each person or agent role (a seat) by name and its job in a few words, from a team roster file, the team
    or roles section of `CLAUDE.md` or `AGENTS.md`, or the owners of session state files.
  - **Repos in scope:** each other repo this one directs, deploys to or reads from, with its path,
    from `CLAUDE.md`, a project registry (`registry/projects.yaml`) or the decision records.
  - **Tools:** one line pointing to `## Registry`, which lists them. Never repeat the Registry here.
- A fact the scan cannot regenerate (for example, one moved here from a vision's "The first
  instance") goes in as a `<!-- how-it-works-note: ... -->` annotation under this heading, which
  Step 7 carries across regenerations.

`## The Core Flow`
- What happens when the primary operation executes. Numbered steps or arrow-chain. Happy path only — edge cases go in "What to Know Before Changing Things".

`## Key Concepts & Patterns`
- Each pattern that shapes how new code must be written. One bullet per concept. Include why it exists, not just what it is.

`## How to Work on It`
- Install, run, test, build commands — exact and copy-pasteable. Non-obvious prerequisites.

`## What to Know Before Changing Things`
- Non-obvious constraints. Required env vars with no defaults. Deployment coupling. Historical gotchas.

---

**Agent-maintained section templates (first run only):**

On regeneration, restore the preserved block from Step 2 verbatim instead of using these templates.

`## Registry`

```
> _Runtime integrations — APIs, CLI tools, services, and data sources this system calls or connects to. One row per component. Coding agent maintains this; skill never overwrites it._

| Component | Type | Status | What it provides |
|---|---|---|---|
[insert detected rows from Step 3 registry scan, one per line]
```

If no components were detected: use a single placeholder row: `| — | — | — | _No integrations detected. Add rows as components are built._ |`

Type values: `HTTP API`, `SDK→API`, `SFTP`, `CLI`, `database`, `file`, `service`
Status values: `active`, `stub`, `pending`, `deprecated`

`## Assumptions`

```
> _Things this system takes as given. Silent failure or wrong output if any assumption breaks. Coding agent maintains this; skill never overwrites it._

| Assumption | Where it matters | Risk if wrong |
|---|---|---|
| — | — | _Add rows as assumptions are identified._ |
```

`## Configurables`

```
> _Hardcoded thresholds, paths, and parameters — the operational knobs. Coding agent maintains this; skill never overwrites it._

| Parameter | Value | Location |
|---|---|---|
| — | — | _Add rows as hardcoded values are introduced._ |
```

`## Update Protocol`

```
> _Run after each phase completes (triggered by SUMMARY.md hook). Update only the agent-maintained sections above — skill-owned sections are regenerated by `/how-it-works`._

- **Registry** — add a row for any new integration introduced this phase; update Status for completed or deprecated items
- **Assumptions** — add a row if this phase introduced a new inference, heuristic, or external dependency
- **Configurables** — add a row for any new threshold, hardcoded value, or path
- **What to Know Before Changing Things** — flag any new gotcha uncovered during implementation
```

---

**Full document format:**

```
# How It Works: [Project Name]

> [One-paragraph plain-English summary. 2-4 sentences. Stable for months — if it changes, the project's mission changed.]

## In Plain Terms
[plain-language explanation — prose, 4–8 sentences, domain terms defined inline]

[remaining skill-owned sections in order]

<!-- agent-maintained: start -->
## Registry
[table]

## Assumptions
[table]

## Configurables
[table]

## Update Protocol
[generic bullets]
<!-- agent-maintained: end -->

<!-- how-it-works-meta
generated: [ISO 8601 timestamp]
fingerprint:
  top_level_dirs: [list]
  config_files: [list]
  entry_points: [list or null]
  tech_stack: [list]
  test_command: [string or null]
  build_command: [string or null]
  deploy_method: [string or null]
-->
```

## Step 7 — Re-insert preserved content

**Annotations:** For each annotation from Step 2, find the matching `##` heading in the new document and re-insert the `<!-- how-it-works-note: ... -->` comment immediately after the heading line. Orphaned annotations (section removed) go after the fingerprint block.

**Agent-maintained block:** If a `<!-- agent-maintained: start -->` ... `<!-- agent-maintained: end -->` block was extracted in Step 2, replace the freshly initialized templates (from Step 6) with the preserved block verbatim. The coding agent's work is never lost.

If no agent-maintained block was extracted (first run), use the initialized templates from Step 6.

## Step 8 — Confirmation flow (if existing file and no --force)

**If HOW_IT_WORKS.md does not exist or --force was passed:** Skip to Step 9. Write directly.

**If HOW_IT_WORKS.md exists and --force was not passed:**

Compare old and new fingerprints. Show:

```
HOW_IT_WORKS.md already exists. Structural changes detected:
- New directories: [list or "none"]
- Removed directories: [list or "none"]
- Tech stack changes: [list or "none"]
- Command changes: [list or "none"]
Agent-maintained sections (Registry, Assumptions, Configurables, Update Protocol): preserved unchanged.
```

Ask: "Regenerate skill-owned sections with updated content? (yes/no)"

- **no** → stop. Print "No changes made."
- **yes** → write: skill-owned sections regenerated, agent-maintained block restored verbatim from Step 7.

If no fingerprint exists (manual file): "HOW_IT_WORKS.md exists but has no fingerprint. Regenerate skill-owned sections? Agent-maintained sections will be preserved if markers are present. (yes/no)"

## Step 9 — Hook installation offer

**Engine gate — check this first.** The hooks below are a Claude Code mechanism
(`settings.json` with `SessionStart`/`PostToolUse` entries that read their input as JSON on stdin). If you
are not running Claude Code, **skip this entire step and say so in one line** — e.g. "Hook
install skipped: no settings.json hook mechanism on this engine; re-render manually with
Step 10's command when HOW_IT_WORKS.md changes." Do not half-apply it, and do not write a
`settings.json` an engine will never read. A silently skipped step reads as a broken one.

On Claude Code, continue. After writing HOW_IT_WORKS.md, determine whether to offer hook
installation.

**A plugin may already run them.** When this skill came in a plugin that registers these hooks
itself, a `hooks/hooks.json` two folders above this skill's directory names `hiw_hook.py`.
If it does, skip the offer and say in one line that the plugin runs the hooks.

**Check for existing hooks:**
- Read `.claude/settings.json` (project-level) if it exists. Look for `HOW_IT_WORKS` or `how-it-works` in any command string.
- Read `~/.claude/settings.json` (global) if it exists. Same check.

**Offer if AND ONLY IF:** No hook found in either file AND `hook_offer: skipped` is NOT in the fingerprint block.

**Offer prompt:**

```
Would you like to install the HOW_IT_WORKS hooks?

1. Session-start hook — detects structural drift and prompts to regenerate skill-owned
   sections; also refreshes USER-MANUAL.html if it is missing or older than HOW_IT_WORKS.md.
2. HOW_IT_WORKS re-render hook — fires when HOW_IT_WORKS.md is written and regenerates
   USER-MANUAL.html from the bundled template.
3. Phase-completion hook — fires when any *-SUMMARY.md is written (GSD phase complete)
   and reminds the coding agent to update Registry, Assumptions, and Configurables.

Install options:
1. Install for this project (.claude/settings.json)
2. Install globally (~/.claude/settings.json)
3. Skip
```

**If Skip:** Add `hook_offer: skipped` to the fingerprint meta block to suppress future offers.

**If Install (1 or 2):** Write the following JSON to the chosen settings file, merging with any existing hook configuration — do not overwrite other hooks. Replace `<SKILL_DIR>` with the absolute path of this skill's directory, the folder holding this `SKILL.md`.

Both hooks run one bundled script, `assets/hooks/hiw_hook.py`. Claude Code hands a hook its
input as JSON on stdin (`tool_input.file_path` for Write and Edit); no environment variable
carries it. A live probe confirmed this on 2026-12-19 (Claude Code 2.1.353). Never write a hook
that reads `CLAUDE_TOOL_INPUT`: that variable does not exist, so such a hook never fires.

```json
{
  "hooks": {
    "SessionStart": [{"hooks": [{"type": "command",
      "command": "python3 \"<SKILL_DIR>/assets/hooks/hiw_hook.py\" session-start"}]}],
    "PostToolUse": [{"matcher": "Write|Edit", "hooks": [{"type": "command",
      "command": "python3 \"<SKILL_DIR>/assets/hooks/hiw_hook.py\" post-write"}]}]
  }
}
```

What each mode does, all non-blocking (exit 0 always). Both act only on a `HOW_IT_WORKS.md`
this skill wrote, one that carries the `how-it-works-meta` block, so a hand-written file
of the same name is left alone:

- `session-start`: re-renders `USER-MANUAL.html` when it is missing or older than
  `HOW_IT_WORKS.md`, and prints one line, which Claude Code adds to the session's context.
- `post-write`: when the written or edited file is exactly `HOW_IT_WORKS.md`, re-renders
  `USER-MANUAL.html`. When it ends in `-SUMMARY.md` (a GSD phase completed) in a project that has a
  `HOW_IT_WORKS.md`, it tells the model to
  update Registry, Assumptions and Configurables. Both notes go out as
  `hookSpecificOutput.additionalContext` JSON, the form Claude Code passes to the model.

Merge these entries into the chosen settings file; never overwrite other hooks. An existing
install whose command reads `CLAUDE_TOOL_INPUT` is broken: replace that command with the
`post-write` line above and say so in the report.

Confirm: "Hooks installed. USER-MANUAL.html refreshes when HOW_IT_WORKS.md changes, and
the phase-completion hook fires whenever a GSD plan completes."

## Step 10 — Render HTML manual if template asset exists

If the bundled manual template helper exists, render the HTML view from the current
`HOW_IT_WORKS.md`. This is additive: markdown remains the source of truth, and a missing
template/helper never blocks the markdown workflow.

Run, with `<SKILL_DIR>` replaced by the absolute path of this skill's directory:

```bash
HELPER="<SKILL_DIR>/assets/manual-template/render.py"
if [ -f "$HELPER" ]; then
  python3 "$HELPER" HOW_IT_WORKS.md
fi
```

This writes `USER-MANUAL.html` at the project root. Do NOT auto-commit or auto-stage it.
Do NOT add it to `.gitignore`; leave commit choice to the user.

## Step 11 — Final output

```
Generated HOW_IT_WORKS.md ([N] sections, [M] registry rows detected, fingerprint embedded)
Agent-maintained sections: initialized / preserved (pick one)
```

If the HTML helper ran, also report:

```
Generated USER-MANUAL.html from HOW_IT_WORKS.md
```

Do NOT auto-commit or auto-stage `HOW_IT_WORKS.md` or `USER-MANUAL.html`. Leave them
unstaged for the user to review and commit.

---

## Edge cases

**Empty or near-empty repo:** Generate a minimal document with agent-maintained section block initialized with empty tables.

**No package.json or pyproject.toml:** Infer from directory structure, CLAUDE.md, README.md. "How It Runs" and "The Core Flow" may be omitted.

**Monorepo:** Describe the package/app structure in "How It's Organized". Do not document every sub-package.

**No detectable tech stack:** `tech_stack` fingerprint is `[]`. Skip tech stack content in "How It Runs".

**GSD project (has .planning/):** Read `PROJECT.md` and `STATE.md` to supplement "What This Project Does". GSD metadata belongs in "How to Work on It" as a workflow note, not the main description.

**Agent-maintained markers malformed (start without end, or vice versa):** Treat block as missing. Initialize fresh templates. Warn: "Agent-maintained block markers are malformed — re-initialized with empty templates. Previous content may be in git history."

---

## For any repository

This skill is globally available. It works in any repository — web app, CLI, monorepo, data pipeline, library, or bare scaffold. Skill-owned sections adapt to whatever project structure is found. Agent-maintained sections (Registry, Assumptions, Configurables, Update Protocol) are universal — every project has runtime integrations, things it assumes, and hardcoded values. These sections are initialized on first run and maintained by the coding agent thereafter; the skill never overwrites them.
