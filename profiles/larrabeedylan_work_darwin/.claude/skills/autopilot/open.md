## Step 3: Describe

**On a hand-off the description already exists** — the fix skill produced it before handing over. Use it as it stands; do not regenerate it, and do not run a second panel over the same diff. Regenerate only on an explicit `--quick-description false` amendment (see **Amending a run in flight**).

On a direct invocation the fix skill you called in Step 1 produced it, the same way. If for any reason there is no description in hand, invoke `changes-description` with the `Skill` tool, passing `--inline` when `--quick-description` is true — it then writes the description in that same turn, with no workflow, no run ID and no yielded turn — and no flag at all when it is false.

**The description must come from `changes-description`.** If you are composing prose for a description field yourself, you have skipped a required step — invoke it with `--inline` at the very least, which keeps your prose and adds back the two things a lone writer has evidence of getting wrong: the mechanical word budget, and the fact-check against the diff. That skill's own Rule 5 already forbids freehand, and a rule kept only inside the skill that gets skipped is invisible to the one reader who needs it.

**"In hand" means an artefact that skill produced** — identified by its workflow run id, or by the `--inline` fact-check it ran against this diff. Prose sitting in this context window is not a description in hand, however carefully it was written and however much of the diff went into it.

**On a `--branch default` run there is no description field to fill**, so the text is the change summary that goes into the Step 11 report and, where it is short enough to belong there, the commit body. Everything below still governs it: a summary nobody will read on a merge request is not licence to write it carelessly, because it is the only account of the change a reader will ever get.

**Nothing in the description says how it was produced.** No authorship line, no "written autonomously", no robot emoji, no note that a debate or a fact-check ran, and no count of rounds. A human opens a MR with finite attention, and every line that is not about the change competes with the lines that are. How the text was generated is a fact about the process, not about the change.

Announcing that an agent wrote it is worse than merely useless. It invites the reader to discount everything above it, and it reads as a disclaimer rather than as engineering. The work stands or falls on whether the description is accurate and the diff is right.

**The run's provenance goes to the user in your own reply instead** — rounds, unanimity, fact-check status, outstanding objections, anything you overrode. That is where it is actionable. If the fact-check did not complete, tell the **user**, clearly: it is a reason for them to read the description harder, not a caveat to print on the MR.

## Step 4: Push and Open the Merge Request

**This is the point where this skill supersedes `fix-linear`'s and `fix-freeform`'s Important Rule 1**, which forbids pushing and creating merge requests. That rule exists so an interactive session never surprises the user with external state. An autonomous run was explicitly asked for exactly this, so the prohibition is lifted **for the branch this run worked on and for nothing else**. You still never force-push, never touch another branch, never amend a commit that is already on the remote, and never act on a merge request this run did not open.

### The flag checkpoint — before the push, not after

Re-read the flags Step 0 resolved and assert, one at a time, that every flag which resolved **true** has produced the artefact it names. **Opening a merge request without the artefact each true flag names is a failed run, not an incomplete one.**

| Flag, resolved true | The artefact it names | Due by |
|---|---|---|
| `--quick-description true` | a description `changes-description` wrote under `--inline`, carrying its measured word count and its fact-check against the diff | Step 3 |
| `--quick-description false` | a description from a `changes-description` workflow, named by its `wf_…` run id | Step 3 |
| `--review true`, or a provider | a `review-code` run id for each provider, and its confirmed findings entering the Step 6 loop | Step 5b — or **already**, on `--branch default` |
| `--diagram true` | a published page url appended to this merge request's description | Step 8b — or **already**, on `--branch default` |
| `--spec true` | the collapsed `Requirements (N)` block of the approved plan, in the description | The fix skill's description step |
| `--approve-plan true` | the plan's published page, its url in `run.plan_page` | The planning step in the fix skill's `plan.md` |

**Two of those fall due after this step, and that is what the third column is for rather than a hole in it.** `review-code` runs at Step 5b because `fix-feedback` needs a merge request to anchor each finding to, and `changes-diagram` runs at Step 8b because the code has to have stopped moving first. So what is **asserted** here is every artefact already due — the description, on every run — and what is **recorded** here is every artefact still owed, against the step that owes it.

**On a `--branch default` run both of those are already due instead**, and that is the one path where this checkpoint does the most work. Steps 5b and 8b are skipped there — Step 1 says so — because there is never going to be a merge request, so the fix skill ran its own swarm and its own diagram before the hand-off. That path therefore has nothing to record as owed and everything to assert, which is the right way round: it is the only path with no review at all between this change and the branch every other checkout is cut from.

**The `--spec` row follows the approved plan, not the flag's value now.** A plan approved with `requirements` owes the block even after a late `--spec false`. A plan without them, a waived plan and a run with no plan owe nothing. When the description lacks a block it owes, put it straight after the description text, unchanged, from `~/.claude/pause-state/<repo>--<branch>.spec.md`, where each `/` in the branch is written as `-`.

**The `--approve-plan` row follows how the plan was approved, not the flag's value now.** The plan item's `note` in the items file records it: `approved in advance by --approve-plan` means that the flag approved this plan, and it owes its page even after a late `--approve-plan false`. A plan the user approved, a waived plan and a run with no plan owe nothing, even after a late `--approve-plan true`.

**When that note is there and `run.plan_page` is empty, publish the plan now.** Nobody was asked to approve it, so nobody has missed the page. Render its saved JSON with `render-plan.py`, publish that with `publish-artifact.sh --purpose plan`, or with the **Artifact** tool on exit `3`, and send `Plan: <url>` on its own line. Then run:

```bash
~/.claude/hooks/notify.py --gate-clear \
  && ~/.claude/scripts/run-checklist.py tick <items>.json \
    plan=done --run plan_page=<the published plan url> --publish
```

The plain `plan=done` keeps the note as it is, so this step never writes an approval of its own. A second failure is one line to the user and never holds the push.

An owed artefact must be an **open item on the run checklist**, which is what carries the promise past a compacted context window. The `Stop` gate holds a turn end only when **nothing is in flight and items remain open**, or when an item waits on `workflow <wf id>` whose run has ended — even beside a sibling item that is genuinely still in flight. It cannot see a `Monitor` wait, prose that mentions a finished run, or an item never put in flight, and `reconcile` never ticks `review`, so nothing will tick it on your behalf. A `skipped` tick against a flag the user set true is the defect this table exists to catch, and clearing it needs the user's word rather than yours; see Rule 7.

Say the result in one line before pushing — *"description: inline, self fact-checked · review: owed at 5b · diagram: off"*. **`self fact-checked`, never `fact-checked`**, on the `--inline` path: `changes-description` draws that distinction deliberately, and a checkpoint whose whole purpose is stopping a flag's promise from being faked is the last place to write the stronger word. A due artefact that does not exist is not a thing to note and continue past. Go and produce it, then come back here.

**The tree is part of this checkpoint, because Step 3 can write a description after the Step 2 commit.** A fact-check finding fixed in a file there is in no commit at all. Read the tree against every path this branch commits:

```bash
git status --porcelain --untracked-files=all
```

```bash
git diff --name-only "$DEFAULT_REMOTE/<DEFAULT_BRANCH>"...HEAD
```

A path in both lists, with any status but `??`, goes back to Step 2 and its stop before anything is pushed. The three-dot form diffs from the merge base, so it names every path the branch commits. On a branch with no pushed commits of its own, those are exactly the paths the unpushed commits touch. A feature branch that is already pushed also lists the paths of its pushed commits, and Step 2's stop makes a follow-up commit there instead of an amend.

### 4a. `--branch default` — push, then verify, then the run is over

Step 2 committed onto the default branch and no merge request is coming. Push that branch, **verify the deploy per Step 10b**, report per Step 11, and stop. The deploy matters more here than anywhere else in this skill: nobody reviewed this change and it is already on the branch every other checkout is cut from, so whether it actually came up is the only safety net left. Steps 5 through 10 are about driving a merge request to merge; with none in existence there is nothing for them to watch, review, approve or merge, and inventing a branch at this point to give them something to do would be making the user's decision over again at the last possible moment.

**Read the human steps before the push.** An open `Before merge` box holds it, by **A step only the user can take holds the landing**. While it holds, **move the commits off the local default branch** to a branch of their own, by the recipe in Step 2e of `~/.claude/skills/fix-freeform/branch.md` (**Escalating after work has already started**), and say so. Once the box is ticked, fast-forward the default branch to that branch and push.

**Fast-forward only, and never force.** Someone else may have pushed since the fix skill cut its base. `git pull --ff-only` and push again; if that fails the history has diverged and this run no longer knows what it would be writing on top of — stop and report it per Step 11's stop conditions. Do not merge, do not rebase, do not force.

**Say plainly in the report that the change is on the default branch and was not reviewed by anybody.** That is the trade `--branch default` makes, and it is the user's to make, but it is the one fact they need back from a run they were not watching. If `--review` was on and `fix-freeform`'s Step 5e produced findings, those findings now describe code that is already live — lead with them.

### 4b. Everything else — open the merge request

Push the branch, then open the MR with the helper's create command. Description from Step 3. Where there is one ticket the title is `TICKET_ID: <commit subject>`; where the change closes several it carries each of their identifiers, per `multi-ticket.md`; with no ticket it is the commit subject alone.

**The identifier in the title is what links the merge request to the ticket.** The forge integration matches it literally — in the merge request title and in the branch name — and on a match it attaches the merge request to the ticket and moves the ticket's state as the merge request opens, enters review and merges. `BRANCH_NAME` already carries the identifier, so the branch alone is usually enough; putting it in the title too costs nothing and stops the link depending on which of the two matchers fires. A paraphrase or an abbreviation matches neither, and it fails in the direction that matters: the merge request looks entirely normal, and the ticket sits in its pre-review state with the work already merged.

**When this change closes or contributes to more than one ticket, read `multi-ticket.md` beside this file before writing the title** (`~/.claude/skills/autopilot/multi-ticket.md`). It holds the measured title and description forms, and the items-file record Step 11 reads back.

**The user may land the change themselves while the run is still working.** It is not a conflict and not a race to recover from — a human merging is strictly stronger than the gate this skill was going to apply. Most often the run invited it — see Step 5b on never reporting a change request as ready while a review is still running. What it breaks is the assumption that the branch is still the place to put work: a squash merge rewrites the commit, so a later push onto that branch no longer shares history with the default branch, and the forge may have deleted the branch under you so the push silently recreates it.

So before pushing anything at Step 6 or later, **re-read the merge request's state**. Found merged: do not push to the old branch, do not reopen anything. Cut a fresh branch from the updated default branch, cherry-pick only the commits that did not land, and open a second merge request for them. Say in the report who merged the first one and which commits the follow-up carries, because the user's mental model is that everything went in together.

**If a merge request for this branch is already open, this step is already done.** A previous run of this skill can be killed between Step 4b and Step 9 — a rate limit, a dropped session — leaving a pushed branch, an open MR, a written description and a green pipeline, none of which this run produced and all of which it owns. Resume from state rather than re-running the flow: read the MR's diff, description and checks, treat whatever they already contain as complete, and re-enter at Step 6. Do not open a second MR, do not regenerate a description that is already on the MR, and do not re-commit a change the diff already carries. Steps 1 through 4 are skipped in that case, and Rule 6's "this run owns exactly one branch" extends to the branch and MR the interrupted run left behind.

Open it as a normal merge request, not a draft — the review bot runs as a CI job regardless, and a draft cannot be merged or queued, so opening as a draft buys nothing and blocks Step 9.

**Put the plan page's link and the run checklist's link in the description now, not at Step 11.** A link that appears only once the run is over cannot be refreshed during the run, which is the whole point of publishing the checklist in the first place; and the plan is what a reviewer wants *before* reading the diff, not after the merge. Both go in as the change request is opened — two labelled lines near the top, and the label is the whole of each:

```markdown
**Plan:** <url>
**Run checklist:** <url>
```

The label earns its place, because a reader of the merge request who is not the user cannot tell what the link is without opening it. Nothing after the label earns anything: see Rule 17.

**Both URLs come out of the items file, never out of this context.** `plan_page` is the plan's, recorded by the fix skill in the same command that published the plan, and `change_request`/`url` hold the rest. Read both straight out of that file's `run` object — `run.plan_page` and `run.url` — which is JSON and needs no helper. **Never `run-checklist.py items` for this**: that subcommand takes a *rendered page* or a published url, and handed an items file it exits non-zero saying the file `carries no checklist block`, which reads like a malformed items file rather than the wrong argument. That is the whole reason they live there: the items file survives the hand-off and a pause, and a plan published before a compaction is otherwise a URL nothing can recover. **An empty `plan_page` writes no line and earns no remark** — the run reached this step without a published plan (the publish failed, or no store was reachable), which is an ordinary outcome the gate is already written to tolerate.

**Send the user the link, in this same batch.** The merge request is the one thing this run produces that the user might want to look at *before* it lands, and until this step existed nothing guaranteed they were ever told it was there.

So invoke the `ping` skill with the `Skill` tool, level `progress` — the work continues. The body carries the URL, what the run does next, and **where it stops**, because under `--merge true` that is the user being told how long they have to look:

> `demeter opened a merge request` → *Opened the merge request for the notification fix; CI is running and it merges itself when green. Nothing needed.* plus the URL.

**It is owed even when Step 0d was skipped.** An `armed_at` that was already present means the user walked away earlier, not that anything has told them about this merge request.

**At `warn` this ping is not sent, and that is the threshold working.** `notify.py` prints `not sent: progress is below this session's warn threshold` and exits 0. The user asked for questions, permission prompts, failures and the closing ping only. The run checklist links the merge request, and its URL went out on the run's first ping.

**Under `--ping off` it is not sent either.** Tick `link=skipped:pings are off`, or `link@N` in a stack.

**It is not owed when Step 0d's ping already carried the URL.** On a resumed or amended run the merge request can already be open before the opening ping goes out — Step 0d covers that case and its ping is then the delivery. Two notifications minutes apart carrying the same link is the noise this step is trying not to become.

Then tick both items and record the change request on the page, in this same batch:

```bash
~/.claude/scripts/run-checklist.py tick <items>.json open=done link=done \
  'pipeline=in-flight:the pipeline on the change request' \
  --run change_request=<url> --publish
```

`link=done` records the send, not the intention. If the ping failed or was not sent, correct it to `skipped` with what it printed, exactly as Step 0d does for the arming item.

**If the decision ledger already has entries, its fold goes in now too, in this same edit.** Step 1's own judgment calls are the usual reason it is not empty by the time the request opens, and this is the one point where publishing the record costs no extra round trip at all. An empty ledger writes nothing and earns no remark. **The decision record** owns the rule; what this step owes is noticing that the cheapest moment to discharge it has arrived. Where the fold goes in here, the item is discharged — `reconcile` sees it in the body on the watcher's next poll, so there is nothing extra to tick.

Later edits append to this same description — the diagram link at Step 8b, and the decision-record fold whenever the ledger grows — and all of them must leave these two lines and a `Requirements (N)` block where they are, with **the fold last of all**. **On a `--branch default` run there is no description**, so both links go into the Step 11 report and the ticket comment instead, exactly as the decision ledger already degrades there.

## Next

After Step 4b, open `~/.claude/skills/autopilot/watch.md` for Step 5 in the same turn. After Step 4a, open `~/.claude/skills/autopilot/deploy.md` for Step 10b, then `~/.claude/skills/autopilot/close.md` for Step 11.
