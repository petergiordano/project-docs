---
name: vision-and-principles
description: Run the shared check for “docs check” or “are the docs in step?” Use this skill when the user runs /vision-and-principles or asks to create, update, or check a VISION_AND_PRINCIPLES.md for a repository. Also triggers on "write a vision and principles doc", "draft this project's principles", "set the north star for this repo", "harvest our ADRs into principles", "is our vision doc stale", "does this decision cross the vision", or similar requests. Harvests the repo's decision record into durable principles and refusals, interviews the user to confirm them, and writes VISION_AND_PRINCIPLES.md at the project root. Do not use for a read-only question about an existing principles doc (just read the file), for code-architecture principles such as SOLID, or for brand positioning or GTM messaging.
---

Read the repository's decision record, lift recurring decisions into durable principles, interview the user to confirm each one, and write `VISION_AND_PRINCIPLES.md` at the project root.

## Docs check

For “docs check” or “are the docs in step?”, run
`python3 "<SKILL_DIR>/scripts/docs_check.py" --root <project>` with this skill's directory
in place of `<SKILL_DIR>`. Report the findings and summary, then stop without editing.
Exit 1 means findings and 2 means a check failed. Codex has no plugin hooks, so run this
at the start of a Codex session.

## The one rule for this skill

**This skill writes exactly one file in the repository: `VISION_AND_PRINCIPLES.md` at the
project root** (moving a legacy file there with `git mv` is part of that one write). The only other write is Step 8's scratch draft outside the repository, which exists so the
gates and linter can read the text before approval and is deleted when the run ends.

It never writes an ADR, never edits `GLOSSARY.md` or `CONTEXT.md`, never edits `PROJECT.md`, never touches
`docs/adr/`, and never creates a decision record of any kind. When the repo lacks the
decisions this doc needs, the skill reports that and names the skills that write them. It
does not write them itself.

The document it produces answers WHY — what this project is, what it refuses to be, and
what breaks the tie on a hard call. It never answers WHAT (the plan) or HOW (the
architecture). Five gates in Step 8 enforce that boundary.

## Step 1 — Triage: does the document already exist?

Read `VISION_AND_PRINCIPLES.md` at the project root.

Also check these legacy paths, since the naming convention is recent:
`docs/product-strategy/*-design-principles.md`, `docs/product-strategy/*vision*.md`,
`docs/*-VISION-AND-STRATEGY.md`, and `VISION.md` at the root.

When more than one file matches, list every match and ask the user which one is the
document. Never revise one and leave a competing copy beside it.

| What you find | Go to |
|---|---|
| The file exists at the root | Step 2 (revise) |
| A legacy-path file exists | Step 2 (revise), and propose the move to root in Step 9 |
| No file anywhere | Step 3 (census) |

Do not ask the user which mode to run. The triage decides it.

**Check for a freeze now, before any work.** If the found document carries a freeze marker
written by someone other than this skill (`Do NOT auto-generate`, a `no-generator` tag
without this skill's ownership comment) or a manifest such as `DOCS-MANIFEST.md` lists it as
protected, name the marker and ask the human owner whether to proceed. Without their yes,
stop here. This skill's own ownership comment is not a freeze: it already permits the
owner's approved edits.

**At every resume, run the stale check.** `scripts/vision_stale.py --root .` prints
`vision N decisions behind (...)` or `vision current`. A project can run it automatically with a
SessionStart hook (offer once, install on the owner's yes, in `.claude/settings.json`, with
`<SKILL_DIR>` replaced by the absolute path of this skill's directory):
`{"hooks": [{"type": "command", "command": "python3 \"<SKILL_DIR>/scripts/vision_stale.py\" --hook"}]}`
under `hooks.SessionStart`. Skip the offer when a plugin already runs it: a `hooks/hooks.json`
two folders above this skill's directory names `vision_stale.py`. The hook prints only when the vision is behind, and Claude Code adds
that line to the session's context. Report the line; a behind count is a reason to offer a
revise, never to start one unasked.

**A drift question gets a report first.** When the user asked only whether the document is
stale, report Step 2's drift result and stop. Include any failed conformance item or due
migration in that report. Propose edits only when they ask for them.

## Step 2 — Revise: diff the decision record against `last_updated`

Read the existing document's YAML frontmatter and extract `last_updated`. If the file has
no frontmatter, use the date of its last commit (`git log -1 --format=%as -- <path>`). An
untracked file has no commit date; ask the user for one.

Collect every decision dated after that date from **every source in Step 3's table** — the
same list, not a subset. A repo whose decisions live in `.planning/intel/`, a ledger, or a
working-session log and not in `docs/adr/` must not read as "no drift."

ADR files carry no date of their own, so date each source file by the commit that **added**
it (`git log --diff-filter=A --follow --format=%as -- <file> | tail -1`), never its last
change — a status edit or a rename sweep does not make an old decision new. An uncommitted
file counts as new. Prose sources such as ledgers and logs carry dated entries; use the
entry's date, and list an undated entry for the user rather than skipping it. Count a
decision dated **on or after** `last_updated` and let the user drop any that the document
already covers.

**If nothing is newer:** report "no drift — N decisions checked, none dated after
`<last_updated>`" and stop, unless the conformance check below fails or a line-level
migration below is due, or Step 1 found the document at a legacy path. Then report which,
and continue to it. A quiet drift result
is normal and frequent for a document meant to change quarterly. Do not manufacture an edit.

**If something is newer:** for each new decision, name which existing principle it
supports, contradicts, or falls outside. Present the three lists to the user. A decision
that falls outside every existing principle is a candidate principle, so run Step 5's
clustering over that list before proposing anything. Run Step 5's extraction of refusals,
assumptions, and terms over every new decision, whichever list it landed in, so a new
"not yet" that supports an existing principle still reaches Q4. A contradiction between a new decision
and an existing principle is a finding to surface, never something to smooth over.

### The crossing check — run it on every new or changed decision

A decision that crosses a vision line is the drift that matters most, because the vision keeps
saying one thing while the record does another. Run this check on every revise over the new
decisions, and on its own whenever the user asks whether a decision crosses the vision or a new
or changed ADR lands.

1. **List the lines.** `scripts/vision_lines.py --root . --json` gives every refusal (R), not-yet
   item (N), investment gate (G), open hypothesis (H), assumption (A) and present-tense fact (F)
   a stable id, and lists the decisions added since `last_updated` (or pass `--decision <path>`).
2. **Label each decision.** A decision crosses a line when it builds what a refusal refuses,
   starts a not-yet item before its unlock, adds surface that fails a gate, settles or contradicts
   a hypothesis, trips an assumption's canary, or makes a present-tense fact false. Agreeing with
   a line is not crossing it. For more than a handful of decisions, label with a local model when
   [Ollama](https://ollama.com) is running (`scripts/vision_cross.py label --root . --model <model>
   > labels.json`; the default, `qwen3.8:27b-q8_0`, took about 15 seconds a decision on a
   desktop Mac), then check it by hand: read a sample of at least 20
   decision-line pairs yourself, including every decision the owner or a brief named. When the
   local model misses a named decision or agrees with you on fewer than 9 pairs in 10, label the
   rest yourself and say so. Never report a labeling you did not check. Without Ollama, label every decision yourself.
3. **Ask the owner, one decision at a time.** `scripts/vision_cross.py ask --labels labels.json
   --root .` prints, for each crossing decision, at most five plain lines:

   ```
   ADR 0021 crosses vision line F3, H1: "One reviewer. The lead here owns both ..."
   Why: <one sentence>
   A  Revise the vision line
   B  Reshape the decision
   C  Record an exception in the decision, citing the vision line
   ```

   **A** goes into this revise's draft like any other edit. **B** and **C** change the decision,
   which this skill never writes: report the owner's choice as an instruction for whoever owns
   the decision record. A **C** exception is a line in the decision that names the vision line
   it departs from and why.

A crossing is a finding to surface, never something to smooth over, and the ask never
recommends an answer the owner did not request.

### The conformance check — run it on every revise

A document written before this outline existed carries none of it, and a revise that only
diffs decisions ships that shape forever. Check the existing file for all three:

- YAML frontmatter carrying all five fields from Step 7.
- The ownership comment under the H1.
- Every required section from Step 7's table, under its current heading and in order.

**The premise migration.** A document whose opening section is `## The premise` (or carries
the same content under another heading such as `## The problem` or `## Why`) fails the check
on that section even when nothing else is missing, so a drift-free document still gets this
fix. Rename it `## Why this exists` in the draft, move it to the first section after the
North Star, carry its text forward word for word, and ask Step 6 Q1 only for what it lacks —
who has the problem and what changes if the project works. When the document already has
both `## The premise` and `## Why this exists`, show both to the owner and merge them into one
section they approve. This migration is the one exception to keeping the existing order and
headings below.

**Two line-level migrations ride the diff.** Neither one counts as a missing item, so neither
sends a revise through Step 6. Each is due even when nothing else changed, so a drift-free
document still gets it. Show each one in the Step 9 diff.

- **The North Star.** When the blockquote reads the older fixed text — "This document wins
  over any plan, roadmap, brief, or state card until a human updates it." — replace it with
  Step 7's current text, the owner's name filled from `strategy_owner`. When it holds any
  other wording, the owner may have written it on purpose: show it to them and ask whether
  to keep it or take the current text. Never replace it unasked.
- **The first-instance migration.** When `## The first instance` holds more than one line,
  replace its body with the single line `What runs today: \`HOW_IT_WORKS.md\` § Today.` The
  vision keeps no present-tense facts. Before you show the diff, list every fact you removed
  and tell the owner to carry each into `HOW_IT_WORKS.md` § Today with the `how-it-works`
  skill (as a preserved note when its scan cannot regenerate it). This skill does not edit
  `HOW_IT_WORKS.md`. A fact that no longer holds is dropped and named as dropped. When the
  repo has no `HOW_IT_WORKS.md`, the line points to whatever file Gate 2 names, or the section
  keeps Step 7's one-line empty statement.
- **The planning pointer.** When `## The first instance` ends with a pointer to a planning
  artifact, run Gate 5's existence check on that target. A pointer whose target is missing,
  or no longer holds that content, gets replaced with the artifact the check confirms, or
  removed when nothing passes.

| What the check finds | Go to |
|---|---|
| All three present | Propose the decision edits and any due migration as a diff against the current text. Ask Step 6 only what the new material needs: confirmation and Q3 for each new principle from Step 5's clustering, and Q4 for each new sequenced refusal. Skip Q1 and Q2, which the existing text already answers. Build the diff after that. Set `last_updated` to today in the proposed text, run Step 8's gates on it, and write after the user approves. |
| Any field, comment, or section missing, or the premise migration due | Name what is missing, then run Step 6 and Step 7 in full. The North Star rule above still applies: an existing blockquote that is not the older fixed text goes to the owner, and when they keep it, Step 7 carries their wording forward instead of the fixed text. Step 6 supplies why the project exists (beyond any carried premise text) and the sequenced unlocks the old document never recorded. Step 8 gates the assembled text. Set `last_updated` to today. |

Carry every confirmed principle, refusal, assumption, and term from the existing text
forward. When the existing document holds content the outline has no section for, name that
content and ask the user where it goes. Never drop it silently.

**Carry the words, not only the content.** A reading-level target governs prose you are
writing. It is never licence to swap a term the document already uses, because a domain word
carries a distinction the plainer word drops. "Everything is a hypothesis, not a diagnosis"
says what the product refuses to produce. "Everything is a question, not a finding" says
something different and false, since findings already exist in the data and the product
stores them. When a carried sentence reads above the register dial, keep the term and
simplify the sentence around it.

**Keep the existing order and the existing headings** — except the premise migration above.
A confirmed principle keeps its heading text and its order relative to the other confirmed
principles. A new principle from Step 5's clustering gets its place only from the owner:
Step 6 Q3 asks where each one falls among the principles already in the document, and the draft writes
only the order they approve. Never write a separate section of unranked principles, and
never write a proposed ordering into the document. A revise that reorders an approved list
on its own has settled by formatting what belongs to a person.

Inserting an approved principle changes the numbers of those below it. When numbers change,
search the repo for citations by number ("principle 3", "P3") and list each hit for the
owner in Step 9, beside the diff. Do not edit those files.

## Step 3 — Census: count the argued history

A principle is what several decisions turn out to have in common, so the document needs
decisions before it can have principles. Count the ones that qualify.

**A qualifying decision closed off a named alternative for a stated reason.** This is the
bar a careful architecture decision record (ADR) applies —
hard to reverse, surprising without context, and the result of a real trade-off. A decision
that fails any of the three generalizes to nothing and does not count.

Read and count from each source. Every source below counts equally — a repo can hold a
dense decision record with an empty `docs/adr/` and dozens of dated files in `.planning/`,
so never treat a missing or empty ADR directory as a thin result.

Report the census as a table.

| Source | What counts |
|---|---|
| `docs/adr/` (+ per-context `src/*/docs/adr/` when `GLOSSARY-MAP.md` or the older `CONTEXT-MAP.md` exists) | Each ADR. Skip ones recording a library or version pick with no alternative named. |
| `.planning/PROJECT.md` → `### Out of Scope` | Each entry that states its reason. Skip bare exclusions. |
| `decisions/` or `.planning/decisions/` | Each decision file. |
| `git log -i --grep="revert\|reverse\|rewrite\|undo" --oneline` (add `--since=<last_updated>` in Step 2) | Each revert of a design choice. Skip reverts of broken builds. |
| `.planning/intel/decisions.md`, `.planning/research/*`, ledgers, grill transcripts, working-session logs | Each settled decision with a stated reason. |

Print the count by source and the total.

| Qualifying decisions | Branch |
|---|---|
| 0–4 | Thin — go to Step 4 |
| 5–8 | Borderline — print the census, say clustering may produce two or three principles rather than a full set, and ask the user whether to proceed or grill first |
| 9 or more | Go to Step 5 |

The 5-and-9 boundaries are provisional. They are tuned from what real repos produce, not
derived. Record any case where the count and the clustering result disagree.

## Step 4 — Thin: report the census and name the handoff

Print the census from Step 3. Then tell the user, in this order:

1. What the repo has: the count by source.
2. Why it is not enough: a principle generalizes across decisions, and N decisions cluster into nothing durable. A document written from this material states platitudes — simplicity, quality, user focus — and a platitude breaks no tie.
3. The three steps that produce the missing material, all run by the user:
   - Settle the open decisions in a design discussion: one question at a time, each closing off a named alternative. (Matt Pocock's `grilling` skill does this, if you have it.)
   - Record each settled decision that clears the three-condition bar as a numbered ADR in `docs/adr/`, and resolved terms in a glossary (`GLOSSARY.md`). (His `domain-modeling` skill does this, if you have it.)
   - Re-run this skill.

**Stop here.** Do not run those steps yourself. Do not write ADRs. Do not offer to draft the
document anyway from what little exists.

## Step 5 — Cluster: lift decisions into candidate principles

This is the step that changes altitude. Everything upstream produced decisions; this
produces constraints.

For each qualifying decision, extract its **reason**, not its outcome. "We chose Postgres"
is an outcome; "we refuse a datastore we cannot inspect without a vendor console" is the
reason and the candidate principle.

Group reasons that share a mechanism. A group of three or more reasons is a candidate
principle. A group of two is a candidate to hold and watch. A lone reason stays a decision
and is not promoted.

For each candidate principle, record:

- A one-line statement in the imperative or declarative present.
- The decisions it generalizes, by ADR number or file path.
- Whether any decision in the group contradicts another. A contradiction is a finding to surface, never something to smooth over.

Also extract, from the same material:

- **Refusals** — every decision whose reason was "we will not do X." Sort each into permanent or sequenced. A sequenced refusal must name what unlocks it; if the record does not say, ask in Step 6.
- **Assumptions** — every decision that rests on something unproven. These become the canary table.
- **Terms** — every word the decisions use in a reserved sense. Cross-check against `GLOSSARY.md` (or the older `CONTEXT.md`) if it exists; the frontmatter `terms:` field lists these.

## Step 6 — Interview: confirm each candidate

Present the candidates and ask the user to confirm, cut, or reword. Ask about one group at
a time, in this order: why this exists, the one rule, then principles, then refusals, then
assumptions.

**Before Q1, name the owner when the record does not.** In create mode, or on a revise of a
file with no `strategy_owner`, ask who owns this document. Their name fills `strategy_owner`,
the ownership comment, and the North Star. Never infer it from the git author or the session.
When the document already names a `strategy_owner`, ask the person answering whether they
are that owner before Q1, or before Q3 on the diff path. When the named owner is not the
person answering, Step 9's rule applies now: the rest of the
interview needs the owner themselves, so stop and report until they take it up.

Questions the record cannot answer, which must come from the user (Q3 on a revise only):

1. **Why this exists.** Why does this project exist, who has the problem it answers, and what changes for them if it works? Include the structural problem it sits inside — the condition that will still be true in two years. Distinct from what the project does. Write who has the problem as a durable condition ("anyone running agents across more than one engine"), not a count of today's users, and what changes as an outcome for them, not a deliverable or phase — Gates 1 and 2 cut inventories and plans.
2. **The one rule.** What single sentence, if a proposed feature cannot be traced back to it, means the feature does not belong? Offer the strongest candidate from the clustering and let the user replace it.
3. **Where each new principle ranks** (revise only). For each principle from Step 5's
   clustering that the owner confirmed, ask where it falls among the principles already in
   the document, and among the other new ones when there are several. Principles already in
   the document keep their order relative to each other unless the owner moves them.
   Write only the order the owner approves. A principle the owner will not place is not yet
   confirmed: drop it, or, with their approval, move it to `## Open hypotheses`. Never place
   it yourself.
4. **Each sequenced refusal's unlock.** What evidence moves this from "not yet" to "yes"?

Do not proceed to Step 7 with an unconfirmed principle. A principle the user did not
confirm is the platitude failure in a different costume.

## Step 7 — Assemble the document

Write to the required outline. Omit no required section; a section with nothing to say gets
a one-line statement that it is empty and why.

**Frontmatter (required):**

```yaml
---
type: methodology
terms: <comma-separated reserved terms, from Step 5 — capped by type>
status: <working principles | locked>
strategy_owner: <strategy_owner>
last_updated: <YYYY-MM-DD>
---
```

**Ownership comment**, immediately under the H1:

```
<!-- <strategy_owner> owns this strategy. No generator writes this file. Agents may propose edits; <strategy_owner> approves every material change before it lands. -->
```

Both halves are required, and the first half is not optional.
A documentation sweep that meets an intent doc tags it `human-authored / flag-drift-only / no-generator` and **stops**. Keep
that protection. When the existing document already carries a freeze comment, carry its
classification line forward verbatim rather than replacing it.

**This skill is not a generator, and the distinction is the whole permission.** A generator
writes on a schedule or a sweep with nobody reading the result. This skill interviews the
owner in Step 6 and writes only what they approved in Step 9. Strip the no-generator tag and
you have removed a protection you had no authority to remove, and the next actual sweep has
nothing telling it to stop.

Never write a comment that forbids the owner's own approved edit. A document frozen against
its owner goes stale and nobody notices.

**Required sections, in order:**

| Section | What it holds | Source |
|---|---|---|
| `> **North Star.**` blockquote | The fixed text below, with the owner's name in place of `<strategy_owner>` | Fixed text; the name from the frontmatter |
| `## Why this exists` | Why the project exists, who has the problem, what changes if it works, and the structural problem it sits inside | Step 6 Q1 |
| `## The one rule` | One bolded sentence, then the trace-back test | Step 6 Q2 |
| `## Where the edge comes from` (`## Where the leverage comes from` when the project has no customer) | Table: source, role, durability | Step 5 clustering |
| `## The durable principles` | Numbered `###` headings. Each states the constraint, then names the decisions it generalizes | Step 5 + Step 6 |
| `## The first instance` | One line pointing at the file that holds present-tense facts: `What runs today: \`HOW_IT_WORKS.md\` § Today.` No facts of its own. Step 8's Gate 5 may add one more line pointing at the planning artifact | Gate 2 + Gate 5 |
| `## What we refuse to build` | Permanent refusals. Each is a tie-breaker | Step 5 refusals |
| `## What we are not building yet` | Sequenced refusals. Each names its unlock | Step 5 + Step 6 Q4 |
| `## Investment gates` | Numbered conditions that unlock more scope, spend, or capital | Step 5 + interview |
| `## Load-bearing assumptions` | Table: assumption, canary, response when it trips | Step 5 assumptions |
| `## Guiding questions` | Numbered questions to run before building anything | Derived from the principles |
| `## Open hypotheses` | What stays provisional until real behavior settles it | Step 5 + interview |

**The North Star, exactly.** Write this line as shown, with the owner's name in place of
`<strategy_owner>` and no quotation marks or backticks around it:

```
> **North Star.** This document wins over any plan, brief, or state card in this repo until its owner, <strategy_owner>, updates it.
```

When a register linter named `check-doc-standards` is on the PATH (some setups have one;
it is not part of this skill), it reads two frontmatter fields. A wrong value does not fail the run —
the linter prints a note and still exits 0 — so read its output for both notes rather than
trusting the exit code:

- **`type:`** is `methodology` for a principles document. Any other string prints "names no
  row in Table 2. Scored as Standard prose." Treat that note as a finding to fix.
- **`terms:`** is capped by that type: `methodology` allows 6. The linter exempts these
  single words (four syllables or more) from its advisory long-word check only; they still
  count toward the four-syllable rate, and a two-word term matches nothing. List the
  reserved single words from Step 5, cut to 6. The linter prints `declared terms (N of 6
  allowed)` on every run; N over 6 is the finding to fix.

Number and caption every table: `**Table N — <name>**` on the line above it.

## Step 8 — Run the five gates

Run all five against the assembled text before writing. Print a table of what each gate
moved or cut. A gate that moves nothing prints "clean."

**The draft lives outside the repo until Step 9.** Create a fresh scratch directory for
this run (`DRAFT_DIR=$(mktemp -d "${TMPDIR:-/tmp}/vision-and-principles.XXXXXX")`), write the assembled text to
`$DRAFT_DIR/VISION_AND_PRINCIPLES.md`, and run every gate and the linter against that file.
It is a working copy, not a second deliverable: nothing in the target repository changes
before the user approves. In revise mode the draft is the proposed full text — with
`last_updated` and any lineage line already set — never the file currently in the repo.

**Gate 1 — Cadence.** For each sentence: would shipping a planned phase require editing
this sentence? If yes, it is state, and it belongs in `.planning/PROJECT.md`. Cut it and
say where it goes. This document changes on a reframe, measured in quarters.

**Gate 2 — Authority.** For each sentence: does it state a fact about what currently
exists? Those live in `HOW_IT_WORKS.md` § Today (seats, repos in scope, tools) or the rest of
`HOW_IT_WORKS.md` (code-derived, regenerated), or in `GLOSSARY.md` (the glossary; `CONTEXT.md`
in older repos). No section of this document describes the present: `## The first instance`
is only the pointer to that file. Cut each present-tense sentence and say where it goes.

**Gate 3 — Provenance.** For each numbered principle: does it name the decisions it
generalizes? A principle with no origin is a platitude. Cut it, or move it to
`## Open hypotheses` where its unproven status is honest.

**Gate 4 — Refusal split.** Every refusal appears in exactly one of the two lists. Every
entry under `## What we are not building yet` states its unlock condition. A refusal in
both lists, or a sequenced refusal with no unlock, fails the gate.

**Gate 5 — Deference.** Any list of fields, phases, schema keys, or roadmap items that
already exists in a machine-readable artifact gets replaced by its path. Write
"`schema/case-file.schema.json` holds the authoritative field list," never a copy of the
list. This gate is why `## The first instance` ends with a pointer to the repo's real
planning artifact instead of a phase-mapping table — that table is the section that rots.
The pointer names whatever the check below opened and confirmed: `.planning/ROADMAP.md`, a
backlog file, a tracker export. Never assume `ROADMAP.md` exists. When no artifact passes
the check, because none exists or the one that exists does not hold that content, this gate
writes no pointer line and the section ends with its last sentence.

**Prove the target exists before you point at it.** Open the artifact and confirm it holds
the same content in the same vocabulary. Run a positive control on any search that comes
back empty, and report the count you actually read. A roadmap on a different phase
numbering, or a backlog that never adopted the identifiers the table uses, is not the same
list.

| What the check finds | What the gate does |
|---|---|
| The artifact holds the list, same vocabulary | Replace the list with its path; the section's other text stays |
| The artifact exists but uses a different vocabulary, or holds none of it | The gate does not fire. Report the counts and go to the branch below. |

**When there is nothing to point at, the gate cannot fire and the section is the user's
call.** Say which citations in the section are already broken and how many, then offer two
moves: delete the list (for a required section, keep the heading and Step 7's one-line
statement of why it is empty), or build the artifact first and point at it afterward. Building
it is outside this skill, which writes one file. Never invent a pointer to a file that does
not carry the content, and never keep a rotted table because the gate found no replacement.

Then, if `check-doc-standards` is on the PATH, run it and report exactly what it printed:

```
check-doc-standards "$DRAFT_DIR/VISION_AND_PRINCIPLES.md"
```

Report the linter's output verbatim. Never state a grade, sentence average, or syllable
rate you computed yourself. If the linter is not installed or did not run, say so in one line
and go on.

## Step 9 — Confirm and write

**Every write needs the human owner, in every mode.** The skill's exemption from
no-generator rests on the owner reading and approving the words. The interview answers and
the approval below must come from the `strategy_owner` themselves, not from a coordinating
agent, another session, or a message relayed into this one. When this run was dispatched by
another agent, say so, show the text, and ask the owner to type a confirmation naming the
file and themselves as owner. Without it, stop and report; leave the draft for them.

Show the user:

1. The gate table from Step 8 — what moved and where it went.
2. The linter output.
3. **The full text that will be written** — the whole draft in harvest mode; in revise mode a
   unified diff of the draft against the existing file (`diff -u <existing> <draft>`). Never
   a summary or an outline in place of the text: approval covers only the words the user
   saw.

Record the draft's hash when you show it (`shasum -a 256`). Write `VISION_AND_PRINCIPLES.md`
at the project root only after the owner approves, by copying that draft unchanged, and only
if its hash still matches. A missing draft or a changed hash means re-run Step 8 and show the
text again — never rebuild it from memory. If they ask for a change, edit the draft, re-run
Step 8, and show the new diff. Delete `$DRAFT_DIR` when the run ends, whether it wrote, was
declined, or stopped.

If Step 1 found a legacy-path file, propose moving it: `git mv <old-path>
VISION_AND_PRINCIPLES.md`, then apply the edits. Preserve the old file's lineage — carry
any HTML lineage comment forward and append the move with today's date. Never delete a
prior version's history.

A legacy-path file usually predates this outline, so the conformance check in Step 2 has
already sent it through Step 7. One that already conforms comes here through the diff path
instead; it moves with that diff applied. The move and the assembled text are one write: the file that lands
at the root carries the frontmatter, the ownership comment, and every required section.
Moving a file into the convention while leaving its old shape costs a second pass later.

Before showing the text for approval, search the repo for the old path and its basename
(`git grep -n -e "<old-path>" -e "<basename>"`) and list every inbound reference, including
any manifest entry that protects the old path. Do not edit them — they live in other files —
and tell the owner they will break before they approve.

If `.planning/PROJECT.md` exists, tell the user to set its Business Context
`**Strategy notes**` field to `VISION_AND_PRINCIPLES.md`. That field exists in GSD's
template for exactly this link, and its guideline says to link out rather than duplicate.
**Report this as an instruction; do not edit `PROJECT.md`.**

## What this skill never does

- Writes an ADR, a decision record, a glossary entry, or any file in the repository other than `VISION_AND_PRINCIPLES.md`.
- Writes before the owner has seen the full text or diff, or on any approval relayed by another agent.
- Runs the design discussion or writes the ADRs itself. It names those steps; the user runs them.
- Edits `PROJECT.md`, `ROADMAP.md`, `STATE.md`, `GLOSSARY.md`, `CONTEXT.md`, `HOW_IT_WORKS.md`, or `README.md`.
- Writes a crossing's B or C answer into a decision. It reports the owner's choice to whoever owns the record.
- Drafts the document from thin material because the user asked twice. The census result is the answer.
- Restates a phase list, a schema, or a requirements list that lives in another file.
