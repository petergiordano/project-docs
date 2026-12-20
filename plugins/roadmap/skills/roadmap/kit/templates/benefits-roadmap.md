# Benefits roadmap page

Edit `.planning/ROADMAP.md`. The script builds `docs/roadmap.html` from those
fields and the installed `method/templates/benefits-roadmap.html`. Never edit
the HTML by hand. Each render replaces the page, and kit updates replace the
template and the script.

The seat that keeps the project's documents current owns the page. If the
project has no such seat, the CPO or project lead owns it.

## Check and render

Run these commands from the project root with Python 3.9 or later.

```sh
python3 method/tools/roadmap-page.py --check
python3 method/tools/roadmap-page.py
```

Both commands run the same checks offline. The first writes nothing. The
second creates `docs/` if needed and writes the page. After a change, open
the page and follow **Publishing** below. The script never publishes.

## Fields in ROADMAP.md

Keep these fields when your planning tool creates a new milestone. Write
each label and its value on one line. Both `**Status**: Live` and
`**Status:** Live` work.

| Where | Field | What to write |
|---|---|---|
| First heading | `# Roadmap: <Project> — <milestone>` | The project name becomes the page title. The milestone suffix is optional. |
| Top | `**Updated**: YYYY-MM-DD` | The date of the edit. The script displays it as `4 Dec 2026`. |
| Top | `**Artifact**: <slug>` | Optional. Use the UUID of the published artifact. Leave the line out until you know it. |
| `## Where this ends up` | First paragraph | Say what the owner can do when every phase ships. |
| `## Queued by you` | `### <Nickname>` | Optional. One item per thing the owner asked for that runs outside the phases. Up to five words. The page shows these first, in document order, above the cards. |
| Under a queue item | `**Benefit**:`, `**Status**:`, `**State**:` | All required. **State** is `done`, `now`, `next` or `paused`, stated because queue items run in parallel. A paused item keeps its history; the page shows it with a dashed mark. |
| Same item | `**Tag**:`, `**Ships**:` | Optional. **Tag** follows the state word (Done, In progress, Coming) after a middle dot; **Ships** adds a date. |
| Any item or phase | `**Try**:` | Optional. One step the owner can take in a minute to see it work. The page shows `Try · <step>` under the benefit, in every state. |
| Any item or phase | `**Owner tried**: YYYY-MM-DD — love\|ok\|meh` | Optional. Write it only from the owner's own words, once they have tried it. On a done item the tag ends `· tried 19 Dec · love`. A done item with a **Try** step and no valid tried line ends `· shipped, untried` in amber; a done item with no **Try** step is unchanged. A malformed line warns, never fails, and counts as absent. |
| Any item or phase | `**Serves**:` | Optional. The vision principle the item serves, by number or title. Never drawn on the page; leave it for any separate check that verifies the roadmap against the project's principles. |
| Any item or phase | `**Done when**:`, `**Started when**:`, `**Moves when**:`, `**Checked**:` | Optional, ignored by the renderer. Leave them for any separate check that verifies the page: one checkable fact each (`pr:`, `commit:`, `file:`, `card:`), and the date it was last checked. |
| `## Always on` | `### <Card nickname>` and `**Benefit**:` | Give each standing job a card and describe what the owner gets. Omit this section if there are no cards. |
| Under a card | `**Job**: <name> · <status>` | Add one line per running job that feeds this card outside the phase list. The first spaced middle dot separates name from status. |
| Phase checklist | `- [ ] **Phase 01: <name>**` | Give each page phase one top-level line. Tick it on the shipping report. |
| `### Phase 01: <name>` | `**Nickname**:` | Add a nickname to put the phase on the page. Leave it out to keep history and backlog off the page. |
| Under a nicknamed phase | `**Owner can try**:` and `**Status**:` | Both are required. Give the benefit, then one line on where it stands. |
| Same phase | `**Ships**:` | Optional date or milestone. An ISO date appears as `4 Dec`. Other text appears as written. |
| Same phase | `**State**:` | Optional, on an unticked phase only: `now`, `next` or `paused`. If any unticked phase states `now`, every unticked phase without a State is `next`; otherwise the first unticked phase without a State is `now` and the rest are `next`. |
| Same phase | `**Feeds**: A, B` | Optional list of card nicknames in the order to show on the step. |
| Same phase | `**Plan**:` | Optional file path from the repo root, such as `.planning/phases/01/01-PLAN.md`. The page links to the plan. |
| Same phase | `**Renamed from**:` | If the nickname changes, give its former spelling. |

## Content rules

1. **Human. Write the benefit in the owner's words.** “Find any message
   you've sent” tells the owner what they can do. Use that kind of wording
   for both steps and cards.
2. **Script-checked. Give each step one status line.** The step shows its
   phase's **Status**. **Human.** Say what works, what proved it or what
   still has to happen.
3. **Script-checked. Show shipped phases first.** The page groups steps
   as `done`, `now`, then `next`. Within each group it keeps the order of
   phase headings in the roadmap.
4. **Script-checked. Pick the current phase by heading order.** The first
   unchecked page phase is `now`. Later unchecked phases are `next`. When
   every page phase has shipped, the in-progress count is zero.
5. **Script-checked. Count the steps.** Working, in progress and coming
   count only `done`, `now` and `next` steps respectively. Cards and jobs
   stay out of the tally.
6. **Human. Done only on a shipping report.** Tick the phase only when the
   CPO or the person responsible for accepting work reports that it shipped.
   A finished build still awaits that report.
7. **Script-checked. One step per nicknamed phase.** The script matches the
   phase ID to exactly one top-level checklist line. `01` matches `1`,
   `02.1` differs from `2`, and plan lines such as `02-01` never count.
   A tick marks the step done. Its `completed YYYY-MM-DD` date takes
   precedence over **Ships**.
8. **Human. Update the stamp with every page change.** Set **Updated** when
   a benefit, status, job, phase, plan or payoff changes. **Script-checked.**
   The stamp comes from that date, never the day the script runs.
9. **Script-checked. Keep nicknames short and stable.** Use up to three
   words per card or phase. Each page phase needs a distinct nickname.
   **Human.** Aim for one or two words and keep the name familiar to the owner.
10. **Script-checked. Match each card to its feeders.** A card lists exactly
    the page phases whose **Feeds** names it, in page order. Each shows its
    exact nickname and **Status**. Then come that card's **Job** lines, in
    source order, each with its own name and status. Every card needs at
    least one feeder. **Human.** Confirm each listed job is running.
11. **Script-checked. Name every card a step feeds.** Each **Feeds** entry
    must match a card nickname exactly. The tag ends with one
    `· feeds A, B` span listing the names in **Feeds** order. Omitting
    **Feeds** removes the span. **Human.** Check that the list includes
    every card this phase supports.

## Reading the checks

**Exit 1.** Correct the named field, phase or card and run the check again.
The script checks **Artifact** first. An empty, malformed or repeated field
fails. If the current page carries a `roadmap-artifact` slug, a missing or
different field fails and leaves the page intact. Correct ROADMAP.md. To
change the slug on purpose, delete the generated page and render again.
Keep `docs/` and the output page free of symlinks. The script also rejects
a page with other hard links and a template that drops publishing metadata.

**Exit 0 with warnings.** The script lists unchecked phases under
`## Phase Details` that lack a nickname together, excluding folded
`<details>` and backlog entries. It also warns about a page with no phases,
a nickname that disappears without **Renamed from**, or a **Plan** outside
the repo or given as a URL. An unsafe plan appears as plain text.

**Human.** Check the project name, payoff and stamp. Read the page in light
and dark mode at phone width (375 px). Open each folded card and check that
the names and statuses fit without sideways scrolling.

## Publishing

**Who.** One seat publishes: the page's owner, named in this file. If the owner's engine cannot
publish, the owner hands the job to one seat that can. That seat is then the only publisher until
it clears the pending line.

**When.** After every render that changes the page, and whenever the state card holds a pending
line, even if the page has not changed.

**The pending line.** Before the first publishing step, save
`roadmap page: publish pending (<create or republish>, <seat>)` in the state card. Change it to
`create` just before a create. Clear it only after the service confirms the last write.

**Whose page is it.** A live page is this project's roadmap when both hold: it is a roadmap page
(its `claude:search` line or its description calls it a benefits roadmap, or its title says
"roadmap"), and the project name on it equals the name in ROADMAP.md's current first heading. A
roadmap page that carries only an earlier name of this project, or that carries this project's name
but is not a roadmap, is unclear until the owner confirms it. A roadmap page for a name this repo
has never used is another project's, and it is not a candidate. A slug in the field does not settle
any of this.

**What decides.** The owner's live artifact list decides what exists. The git history and any saved
list of slugs are hints about where to look. A hinted slug the service reports as not found is not a
match; name it in the report.

**The search.** Collect the hints: the field in ROADMAP.md's git history on every branch, and the
meta in the page's. Then read the owner's whole artifact list, to its last page. Open every hinted
page, every page whose title or description says "roadmap", and every page that names the project,
now or earlier. Sort each opened page as this project's roadmap, unclear, or another project's.

**Order.** Take the rows from the top, and use the first that fits.
p5's outcomes are checked in the order listed. If any other text disagrees with this table, the
table wins.

| # | State | Required | Forbidden |
|---|---|---|---|
| p1 | Render or `--check` exits non-zero | Stop and report. | Publishing anything. |
| p2 | Field present in the working copy but not committed | Commit it, render, then start again from the top. | Publishing before the field is committed and the page rendered. |
| p3 | Field present and committed | Do the search. If it finds a page that is unclear, or a second page that is this project's roadmap, stop and report them. Read the field's live page, its version and its sharing. If it is this project's roadmap, republish to that slug on that version and keep the sharing. On a version conflict, read the page again, confirm it again, and retry once; then stop and report. If the page is another project's, or unclear, stop and report. | Writing before the live page is read and confirmed; creating an artifact; changing who can see it; overwriting without reading. |
| p4 | Field present, artifact missing or refused | Stop and report the slug. | Creating a replacement without the owner's yes. |
| p5 | Field absent | Do the search. Then the first outcome that fits: **(a)** a lookup failed or was refused, or a page is unclear, or several pages are this project's roadmap: stop and report the candidates. **(b)** Exactly one page is this project's roadmap: write its slug into the field, then p2. **(c)** Nothing found, and the state card holds a pending create, or the card cannot be read: stop, and ask the owner to check the artifact list. **(d)** Nothing found, and no create is pending: p6. | Ruling a page out by its title alone; guessing; deleting any page; creating anywhere but p6. |
| p6 | p5 (d) | Set the pending line to `create`. Create the page private. At once write the field, then p2, which commits, renders and republishes through p3. p3's search then shows any second page. | Any other work between the create and writing the field; creating again without the owner's yes. |

## Claude artifact mechanics

As of 2026-12-17

Verified by: The A3 probes of 2026-12-15 covered `get_artifact` and `list_artifacts`. The A8 live checks at the seal verify `read_artifact`, `publish_version` and the create path.

Use Claude's artifact tools with the owner's account. The page's
`claude:search` meta describes the roadmap. The optional `roadmap-artifact`
meta copies the UUID in ROADMAP.md. Use the live list and open the pages
to establish ownership before a write.

| Row | Claude tools and steps |
|---|---|
| p1 | Stop before calling an artifact tool. Report the failed check. |
| p2 | Commit the field and render locally. Restart at p1 before calling an artifact tool. |
| p3 | Page through `list_artifacts`. Use `get_artifact` and `read_artifact` to check candidates, content, version and sharing. After confirmation, call `publish_version` with the saved slug, the rendered HTML and the current version as `base_version`. Keep sharing unchanged. For a shared page, set `shared_live` to the page's current `read` value or the server rejects the republish. On conflict, read and confirm again before the single retry. |
| p4 | Report the slug and the missing or refused result from `get_artifact` or `read_artifact`. Stop. |
| p5 | Read every page of `list_artifacts`. Use `get_artifact` and `read_artifact` for all hints and candidates, then apply outcomes (a) through (d) in order. |
| p6 | Set the pending line to `create`. Use `publish_version` without a slug or `publish_files` to create a private artifact from `docs/roadmap.html`. Immediately save the returned slug in ROADMAP.md and follow p2. |
