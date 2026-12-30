# autopilot: history and measurements

Moved verbatim out of the autopilot skill, `profiles/<profile>/.claude/skills/autopilot/`. Each section names the step whose rule it explains. Read the section before you change that rule. The steps are now in files beside `SKILL.md`, and a *full text* section holds what `SKILL.md` said before it was cut to the rules and the index.

## Why each step is in its own file

The whole skill was one file until 25 December 2026: 220,601 characters in the home copy. Claude Code keeps only the start of an invoked skill when it summarizes a session: the first 60,000 characters on the version of that day. Steps 1 to 11 came after that point, and the Important Rules were at the very end, so all of them were lost. So a run that reached the merge after a summary no longer had the merge step in front of it.

So `SKILL.md` holds what must survive: the rules, the table that names each step's file, the flags and the ways in. A step file is read when the run enters the step, so its text arrives fresh. The budget is 14,000 characters, which is under both limits in [What a summary keeps of a skill](#what-a-summary-keeps-of-a-skill).

`tests/check-skill-size.py` enforces the budget, and 30,000 characters for each file beside it. It also fails a step file that does not end with a `## Next` section, so a check that slices the last section of a file has a far end. Its `NO_FOOTER` set names the files that end without one.

## What a summary keeps of a skill

After a summary, Claude Code puts the invoked skills back into the session, and it cuts a long one. This was measured on 28 December 2026 from the session files on one Mac, dated 3 to 28 December 2026. Sizes are in characters.

| | 2.1.334 to 2.1.339 | 2.1.341 to 2.1.358 |
|---|---|---|
| Summaries that put a skill back | 43 | 126 |
| Size of each cut copy | 19,999 or 20,000 (133 copies) | 59,996 or 60,000 (93 copies) |
| Largest skill kept whole | 19,731 | 50,715 |
| All skills together | 99,023 was kept, and 102,560 was refused | 268,469 was kept, and nothing was left out for size |

**The Claude Code docs still state the older limit.** On 28 December 2026 they gave 5,000 tokens for each skill and 25,000 for all of them, filled from the most recent one. The older column fits those figures at 4 characters for each token. The changelog names no change, and it is not known whether the release or a server setting raised the limit.

**Count characters, not the model's tokens.** The 14,000-character budget came from a 12,500-character copy that measured 4,400 tokens on Claude Sonnet 5.6. That is about 2.8 characters for each token, so it put the limit too low.

**The rule for a budget:** a file that must survive whole stays at or under 20,000 characters, which holds under both limits. A longer skill stays under 60,000, and it can still be cut where the older limit applies.

**A cut skill is not always named.** Claude Code can add a notice that lists cut skills, so that Claude loads them again. On 2.1.341 and later, `autopilot` was cut in 45 summaries that had the notice, and the notice never named it.

**Not measured:** a context window of 200,000 tokens or less, Bedrock, Vertex, and the newer limit for all skills together. Every summary in the newer column started above 218,000 tokens.

To measure again, search the `.jsonl` files under `~/.claude/projects` for attachments of the type `invoked_skills`. Each one holds the text of every skill that was put back.

## Preamble: the name is the contract

The name is the contract, and it is worth taking literally. An autopilot holds a course somebody else set: it does not re-decide the destination, and it has no opinion about why the route was chosen. Everything from the branch to the description to whether a review swarm runs was settled before this skill was reached — it flies the plan it was handed, and the whole of its judgment goes into the part the fix skills leave undone.

## The main file: what the mode is (full text)

**This is a mode, not a task.** `fix-linear` and `fix-freeform` do the work; this skill adds the part they deliberately refuse to do — commit, push, open the merge request, work the review until it is clean, and merge it at the first moment that is actually safe — and changes nothing else about the run. The history behind its rules is in Demeter's `docs/rationale/autopilot.md`; read it before changing a rule here.

**It is usually on.** Where `fix_autopilot` resolves true, the ordinary way to reach this skill is not for a user to type it: a fix skill hands the run over once the implementation, the commit message and the description are done. Being typed is the exception, and there are two of those — a direct `/autopilot <ticket or statement>`, and an `/autopilot <flags>` arriving mid-run to amend what is already happening.

**The standing instruction, scoped precisely: trust your judgment for everything after the code is written, and pull the user in only if absolutely needed.** That scope is the whole of it. Autopilot automates the *tail*; it does not close the fix skill's own gates. A vague ticket still gets a question, an ambiguous requirement still gets `AskUserQuestion`, and a plan worth seeing still gets shown — those happen in the fix skill, before this one is reached, and being unattended later is not a reason to guess earlier. From the commit onwards the user is away from the terminal but **not out of reach** — Remote Control is armed when the session starts and Step 0d arms the notifications, so a question raised mid-run reaches their phone and can be answered from it. Asking is therefore a real option rather than a dead end, and in a few places it is the right one; see **Asking mid-run** below. It is still not the default, because a question stalls the run until somebody answers it, so every judgment call you do make alone gets written down, because the record is what replaces the conversation you would otherwise have had. **Where it gets written down is fixed and narrow** — see **The decision record** below. It is never a comment.

## The main file: the flags (full text)

**Parameter:** `$ARGUMENTS` — on a direct invocation, a Linear ticket identifier or a freeform problem statement, plus optional flags. On a mid-run amendment, flags only.

| Argument | Env key | Effect |
|---|---|---|
| A ticket id (`PLAT-123`) | — | Implement via `fix-linear`. |
| Anything else | — | Implement via `fix-freeform`. |
| `--merge [true\|false]` | `fix_merge` | `false` stops after the review is clean and the merge request is ready, without applying an infrastructure plan and without merging. |
| `--max-rounds N` | `fix_max_rounds` | Review rounds with the same reviewer before escalating. |
| `--autopilot [true\|false]` | `fix_autopilot` | `false` arriving here means the user has switched the tail off. See **Amending a run in flight**. |
| `--branch`, `--quick-description`, `--diagram`, `--review`, `--ping`, `--spec`, `--approve-plan` | `fix_*` | The fix skill's. Forward them; do not restate a default for them here. |

**No default is written in this file.** Step 0 reads every one of them out of `skill-env.sh`, and a flag in the invocation wins. A bare flag means `true` — `/autopilot --merge` is `--merge true`, which is exactly how a user releases a merge they had been holding. `--merge` and `--max-rounds` are the two flags this skill owns, and the test is that no fix skill has an opinion on either: they describe **how far the automation goes**, not what the change is.

## The main file: what the mode owns, and what it inherits (full text)

Autopilot never does the meat of the work. A fix skill does, and by the time either of them has parsed the invocation, every decision a parameter expresses has already been made there.

So **it owns the automation and inherits the change.** It carries no defaults of its own — they all live in `skill-env.sh` alongside the fix skills' — and it never re-decides a question the fix skill already answered. A default this skill restated would be a default it eventually contradicted, so it restates none.

**`--branch` is the fix skill's, and there are no exceptions, including the ones that look like safety.** It is tempting to force `new` on a freeform run so that a merge request exists to review — and it is wrong, because that judgment was already made, and made better, inside the fix skill: its escalation checks force a feature branch when the change touches Terraform, when the default branch is protected, or when the tree is dirty. If `default` survived those checks, it survived them on this repository's own terms, and this skill is not better placed to overrule it than the skill holding the checks. "I would have chosen differently" is never sufficient, and neither is "I would have felt safer". A `default` run is a short run: Step 4a pushes and ends.

## The main file: three ways in (full text)

1. **By hand-off — the normal one.** A fix skill finishes its implementation, its commit message and its description, and invokes this skill with the run's resolved flag values. The branch and the worktree exist, and the change is uncommitted. **Start at Step 2**, which commits it with the message the fix skill produced; do not invoke a fix skill, because the one that just handed over is where you came from.
2. **Directly** — `/autopilot <ticket or statement>`, with no fix skill run yet. A mode has nothing to qualify on its own, so **Step 1** picks `fix-linear` for a ticket id and `fix-freeform` for anything else, and that skill's flow then governs the run exactly as if the user had typed it themselves — including its interactive gates. It will hand back here at Step 2 by itself.
3. **As an amendment** — `/autopilot <flags>` while a fix run is already in flight. See the next section. This is the only route that changes a decision rather than acting on one.

Routes 1 and 2 converge on identical behaviour from Step 2 onwards, and neither is the "real" one. A user who types `/fix-linear PLAT-123 /autopilot` has written a redundancy, not a mistake: autopilot was already on. Strip the token, apply any flags it carries, and say nothing further about it.

## The main file: `--merge false` is the flag to actually honour (full text)

`--merge` decides where the run stops, and it is the one flag whose `true` value does something irreversible. `true` means this run merges as soon as it is genuinely safe. `false` means the change wants a human's eyes before it lands: drive it to a green pipeline, a clean review and a ready change request, then **stop and hand them the link**. Do not arm auto-merge, do not merge because the review came back clean, and do not treat a quiet reviewer as consent. A run that merges under `--merge false` has done the one thing the user explicitly reached for a flag to prevent.

**On an infrastructure change the flag holds the apply too, which is Step 8 and is the easiest thing to miss from here.** An apply mutates real resources, so it is the landing rather than a step towards it: `--merge false` means neither the apply nor the merge happens, and the run hands over a reviewed change whose plan is still unapplied. Step 8 carries the argument and the consequences, including that a required apply check stays red on purpose.

Where `fix_merge` resolves `false`, the ordinary run *always* stops at a ready merge request, and `/autopilot --merge` is how the user releases it. Read the flag early and record it next to the run state, not just at parse time — the merge decision is made hours later, in Step 9, by which point it is easy to have forgotten.

## Asking mid-run: the incident behind the budget ban

Both happened on one run, together — it stopped at `weekly 85%` to ask whether to spend a review swarm, with an approved change request one step from the merge, while the user was in the middle of something else. The cost of asking is not the tokens; it is that the run stops being autopilot.

## The re-auth gate: why there is no Stop hook interlock

**There is no `Stop` hook interlock behind this, deliberately.** The plan gate and the checklist gate work because a script writes a marker a hook can read. Nothing reachable from a hook observes a semantic authentication failure, so a marker here would be invented rather than derived, and the false confidence that buys is exactly what *cannot observe is not success* exists to prevent. This is a rule the run keeps, and the ping plus the question are what make keeping it visible.

## The run checklist: why it exists

The arming instruction is in it twice — Step 0d and Important Rule 12 — and a real run skipped it anyway. A third sentence would not have helped; a thing the run reads and ticks does.

## The run checklist: the same-batch rule's incident

, and it is written against a measured failure: on the very run that built this feature the page was published at the commit and then left untouched through the push, the change request, a review verdict and a swarm launch — it still read `commit: in flight` while the review was running, and the user had to say so. Nothing was forgotten in principle; three steps were skipped in practice, which is why the update is now one step.

## The decision record: the comment it replaced

That record used to be posted as its own comment on the change request, written at the moment each decision was made, with no format and no budget. It was the right information in the wrong place in the wrong shape: a wall of unedited prose, the first thing a reviewer sees, ahead of the diff it is talking about.

## The decision record: why publication is not at Step 11.3

**This used to be a single write at Step 11.3, and there it could not do its job.** Step 9 merges, **Step 9a deletes the source branch** and the change request closes, so on `--merge true` the record landed on a closed request nobody opens — the whole of the reason it is written down, delivered to nobody. The reason the file gave was false in a way worth naming, because it is the mistake to avoid rather than a detail of the old behaviour: it said Step 11 was *the first point at which a description exists to append to*. It is not. `changes-description` runs at Step 3 and Step 4b opens the request with that description. What is true is that publishing at **capture time** has no description for a decision made before Step 3, which is what forced the original comment — and that justifies *not before Step 4b*, never *at the end*. Step 4b had already written the argument down for a different link: a link that appears once the run is over cannot be refreshed during the run, and a reviewer wants it **before** reading the diff.

## The decision record: why the merge tick is gated

The gate exists because prose here would be the third sentence: this skill stated its arming instruction twice and a real run skipped it regardless.

## Step 1: the interactive gates

This is the part of the old behaviour that changed: autopilot no longer self-resolves the fix skill's questions.

## Step 3: the gap the in-hand rule closes

That undefined phrase was the whole of the gap: *"if for any reason there is no description in hand"* permitted reading the diff, writing a wall of text, and calling it in hand. Two descriptions were produced that way at about 1,100 words each, eleven sections and tables apiece, and the panel cut one of them to 284 words and found a rollout fact stated backwards.

## Step 4: the failure the flag checkpoint was written against

State it to yourself that way, because every softer framing — a reminder, a nice-to-have, something to catch up on later — is what the failure looked like from inside: the flags were announced correctly in the run's first message and then never consulted again, two descriptions were written by hand, `review-code` was never launched at all, and the user found out two merge requests in.

## Step 4: why owed artefacts are recorded, not asserted

A checkpoint demanding all four before the push would fail on every correct run, and a check everybody learns to read past is worse than no check.

## Step 4: what the Stop gate can and cannot see (full text)

An owed artefact must be an **open item on the run checklist**, which is what carries the promise past a compacted context window: the `Stop` gate holds the first turn end at which **nothing is in flight and items remain open**. Know that bound exactly rather than approximately, because it is narrower than it sounds: `standing()` reads an in-flight item as healthy whenever its `waiting_on` names nothing checkable, so a turn ending with the pipeline watcher armed and `review` never launched is **not** held, and the watcher's per-poll `reconcile` rewrites `stops` to `0`, so the three-stale-turn-ends path cannot accumulate behind it either. The one handle that *is* checkable is a workflow id: an item whose `waiting_on` reads `workflow <wf id>` and whose state file exists has lost its waker, so the `Stop` hook holds on it at every turn end — **even beside an item that is genuinely still in flight**, because the two answer different questions. A live sibling settles *will anything wake this run*; it says nothing about whether this obligation was dropped, and treating it as proof of health is how a dead swarm hid behind the pipeline item ticked next to it. The hold says nothing about an item waiting on a `Monitor`, which nothing can observe, nothing about prose that merely mentions a finished run, and nothing about an item that was never put in flight at all. What the gate does catch is the moment the obligation is genuinely abandoned — the watcher ticks its own items `done`, nothing is left in flight, and an owed artefact is still open. `review` is also one of the items `reconcile` deliberately leaves manual — there is no generic signal for *a swarm ran and its findings were worked* — so nothing is going to tick it on your behalf. A `skipped` tick against a flag the user set true is the defect this table exists to catch, and clearing it needs the user's word rather than yours; see Rule 7.

## Step 4b: why the link ping exists

Step 0d's ping goes out before Step 1, so before there is anything to link; Step 11's goes out after the merge. In between, the only thing that could carry the link was the automatic turn-end notification — and that appends it **only when the turn's summary happens to name a merge request**. The summary is written by a model from a turn whose headline was *arming a pipeline watcher*, so on a quiet run the user was first handed the link once the change had already merged, which is the one moment it is no longer worth opening.

## Step 4b: a human merge, observed

Observed exactly that way — a review round finished after the merge and pushed a fix onto a branch with no open merge request, where it would have sat unnoticed.

## Step 5: announcing instead of doing

Announcing is the specific failure: a run said *"remaining tonight: the C and D review swarms — starting the first now"* and then ended the turn without starting it, with both earlier panels already finished and nothing in flight. Had the user not replied, it would have idled until morning behind a transcript that read like work in progress.

## Step 5b: the ready-while-reviewing incident

That is not a hypothetical. A run reported a merge request as `MERGEABLE/CLEAN`, said the forge's reviewer could not run in that repository, and then yielded the turn with the substitute review still in flight. The user merged it, which was the correct reading of what they had been told, and the findings then needed a second change request. **The run caused that, not the user.**

## Step 6: why the watcher liveness check exists

The reason it is written down is that it was once load-bearing and silently unsatisfiable: the watcher used to treat every check going green as a terminal state, so on an open merge request it exited the moment CI passed. A review round is *expected* to push again, which means `green → push → green` is the designed happy path and the watch was guaranteed to be gone before the second push — while branch 1 above ended "then return to the watcher" and nothing anywhere re-armed one. A run spent an hour that way: approved, conflicted, and watched by nothing.

## Step 6: the oversize skip

The forge's reviewer reads a change under a diff budget. When a change passes it, the reviewer skips files or cuts them short, says it cannot assess the change, and reports no finding. Moving a large file or refactoring the prose of a skill across three profiles does this every time.

**What the skill did with it.** Step 9's third case told the run to work the ladder anyway: re-run the check, re-run the workflow, re-request the review, then dismiss. Every rung bought the same skip again. Across ten pull requests on this repository there were 28 skip reviews: 10 first runs, 9 after a push, and 9 repeats on a commit the reviewer had already skipped. The ladder caused those 9 repeats. Pull requests 143, 145, 146 and 151 each collected four or five.

**What the reviewer did, read from its own source at the time.** It set the `ai-review: skipped` label and failed the `ai-review` check (FAILURE on every head of pull requests 146 and 151). It also posted a blocking review and then dismissed that review itself. The note may only blame a cause the driver reports, so all 28 skip reviews name the files it could not see, and all 28 cite a budget, a size or a change too large. The marker key it writes differs on almost every skip, which is why detection reads the body and never one string.

**What Hephaestus does now.** It reads a large diff in up to six loads of 150,000 characters, so most of the changes above get a real review. Past six loads, or when the forge sends no diff for a changed source file, it never calls the model. It withdraws its own earlier approval, posts one review that says it did not assess the change, sets the `ai-review: needs-other-review` label and passes the check. A later push that is still too large gets the label again and no second note. So a green review job is not proof that anybody read the change. The skill names both results, because a skip the model declares itself still fails the job.

**Why the run reads the label and not only the note.** The reviewer posts its note only when the label was absent at the start of its run. Pull request 215 was too large on three runs, got the label three times and got one note. On the last two runs no review described the result, and the label was the only sign of the skip. `pr-status` printed no labels then, so the run could not see it. `merge-status`, the GitLab status call, got the field later, in OLY-723. The label can also be out of date: it stays from the previous head until the reviewer starts inside the review job, and the job sets it again only when the diff is still too large. So it counts only after the review job finishes on the current head, and not when that job failed before the reviewer ran. Where the label is absent the body still decides, because another reviewer or a skip the model declares itself does not set it.

**Why the push runs are not suppressed here.** The reviewer offers no opt-out:

- Its trigger table reviews a non-draft change request labelled `skipped` on every event. One labelled `needs-other-review` is measured again on every event, and a diff still over the limit costs no model call.
- An `in-progress` label is a lock that the next run takes over.
- Removing a status label forces a review.

Converting to draft does stop the job. The workflow's `if:` and the driver both skip a draft. But a draft cannot merge, and marking it ready fires `ready_for_review`, so the reviewer runs again before every merge. On the measured history that adds 10 runs to save 9. A label gate in the workflow's `if:` would work, but only in a repository that carries it, and the label would be one more per-repository value. The skill therefore stops every re-trigger it owns, and the fix for push runs belongs in the reviewer.

**Why the replacement is one swarm and not two.** The user asked for a medium review swarm in place of the skipped review. A run whose Step 5b swarm already read the diff has that review, so it launches nothing. `--scale 2` is the medium row of `review-code`'s table. In `workflow.js` it runs the same six lenses and three votes as scale 1. It used to hold an oversize diff below scale 3. `workflow.js` now works the scale out from the change and a passed scale only raises it, so a change over 1000 lines or 40 files runs at 3 here too (see [A review is whole, or it does not count](swarm-skills.md#a-review-is-whole-or-it-does-not-count)). An explicit `--review false` still declines the swarm, per Rule 7.

**What stays.** `require_human_approval` is not waived (Rule 3). The run checklist still counts a failed review job, so `pipeline` reads one failed check until the merge settles it. When the job passes on a size skip, the checklist waits on a review verdict that never comes, and the merge settles that too.

## Step 8: the reversal on --merge false

**This reverses what this step used to say**, so the old reasoning is recorded rather than deleted: the gate was held to be the review rather than the merge, so the apply went ahead once the review passed and only the merge waited for a human. That was right about ordering and was answering a question nobody asked. The flag is not a claim about where the apply sits in the sequence — it is the user withholding consent to land the change at all, and on an infrastructure change the apply is where landing happens.

## Step 8b: why the attach moved from Step 11

**This attach used to live at Step 11, after the merge, and there it could not work.** The reasoning for drawing late was sound; its consequence was not. By Step 11, Step 9 has merged, **Step 9a has deleted the source branch** and **Step 10d has removed the worktree**. `changes-diagram` derives its base as `merge-base(<default-branch>, HEAD)` and diffs base → **working tree**, so once the merge has landed the working tree *is* the default branch, the diff is empty, and that skill's own instruction is to stop and say there is nothing to draw — it names an already-merged branch as the likely cause. So a `--diagram true --merge true` run reached its diagram step and correctly declined to draw one, and because a failed diagram never fails the run it said so in one line and carried on. The flag the user paid for produced an apology. The one earlier run that has a diagram has it only because the base was passed by hand.

## Step 9: the button-press incident

This went wrong exactly once and must not again: a run drove a change to three green checks, got a single review finding that was *provably false*, rejected it with the evidence, then stopped and asked the user to dismiss the review by hand. Everything hard was already done. The user was away from the terminal, which is the entire premise of this skill, and the thing they came back to do took one click.

## Step 9a: branches left on the remote

Observed exactly that way: three merged change requests, three branches still on the remote, and `wtc -y` reporting nothing to remove.

## Step 10: where the stack order used to live

Before that flag existed the order lived only in `stack.json`, which nothing published and nobody read, so the page described one member and said nothing about the rest.

## Step 10c: asking by ping

This used to say to ask by pinging, which was incoherent — a notification cannot carry a yes, so the run either stalled on an answer that had nowhere to arrive or pushed on having merely announced itself.

## Step 10d: the sweep used to be gated on the pull

— it used to be a link in the same `&&` chain, and a dirty main checkout therefore skipped it entirely

## Step 10d: the two failure modes (full text)

**Two failure modes can still need something from you, so reach for these before reporting a failure.** `freshen` is `pull --rebase`, then a gated `--ff-only` catch-up, then `wtclean`, and each part fails independently — the alias no longer lets one take the others down with it, which is what leaves these two as the whole remainder. The step has since gained a third, the skip of a worktree that a running process works in: read [A worktree that a running process works in](agents-shell.md#a-worktree-that-a-running-process-works-in).

- **The pull half still refuses when the *main* checkout has any unstaged change, and that is now noise rather than work** — `cannot pull with rebase: You have unstaged changes`, two error lines printed *above* a sweep that ran anyway and above a `Fast-forward` from the catch-up behind them. On a repo whose `vscode/settings.json` is symlinked into it that dirty file is the *normal* state, because the editor writes UI changes back as a tracked diff, so this fires on an ordinary run and it is never the run's change. Do not commit it, do not stash it: it is the user's. **Read the sweep's own summary line and the catch-up's, rather than `freshen`'s exit status**, because the worktree, the branch and the default branch are what this step is for — `1 worktree(s) removed` beside a `Fast-forward` is a complete success however loud the two lines above them are. **The branch count on that line is worth reading now and was not before**: the worktree pass deleted the branch and incremented nothing, so the number was `0` on every run of this step until that was fixed. `1 worktree(s) removed, 1 branch(es) deleted` is the shape to expect here, because Step 9a deleted the branch on the remote and the sweep reads that as gone. A `0` beside a removed worktree now means the branch was **kept** rather than that the count is broken — the sweep saw it as neither gone from the remote nor contained in the default branch, which on this path is worth one line in the summary rather than a retry. **Nothing is left to run by hand on this path.** The instruction here used to be one `git merge --ff-only origin/<default>`, and the alias now performs exactly that, gated on HEAD being the default branch so that running it from a worktree stays quiet. The catch-up does still refuse in two cases and neither is yours to resolve: a local default branch carrying commits of its own, and an incoming commit that would overwrite the dirty file. Name which one it was and leave it. **Never reach for the old three-part fallback**, which also ran `git fetch origin --prune` and `wtclean --no-fetch -y` by hand: `freshen` does both of those itself now. `update`'s fetch is the first thing in the chain and completes before the pull refuses, so the remote-tracking refs are already current when the sweep reads them — which is why the sweep is correct rather than merely reached. A hand-run sweep that drops that prune is the trap: `_wt_upstream_state` reports `gone` only when the remote ref is absent, so stale refs make it report *not gone* and the sweep says `0 worktree(s) removed` while the finished worktree and its branch both stay.

## Important Rules: Rule 2 (full text)

2. **Never yield with nothing armed.** The inverse of Rule 1, and strictly worse because it is silent: a turn that ends with nothing running looks identical to a turn that ends having handed work off. Before ending a turn, confirm something will cause the next one — a running workflow, a `Monitor`, a scheduled wakeup. The run checklist's *waiting on* column is the query, and the page states "nothing armed" outright when no item is in flight. With an empty queue and budget intact, do the next item in this turn rather than announcing it. When the queue is empty because everything left is blocked, say which items are blocked and on what, then pause — silence must never be ambiguous between working and stopped.

## Important Rules: Rule 7 (full text)

7. **Never override the fix skill's flags — but always honour an amendment.** `--merge` and `--max-rounds` are this skill's; every other flag was decided before this skill was reached, `--branch` included, and automation is what this skill adds rather than a second opinion on what the change should be. The one thing that does change a flag mid-run is the user saying so with `/autopilot <flags>`, and that is not an override, it is an instruction. When one arrives, change only what they named and leave the rest at its current run value. **Budget pressure is not grounds to downgrade a flag either**, and it needs saying separately because it is the override that feels like prudence rather than disobedience: everything above reads as a warning against forming a second opinion on the change, and the run that broke this had no opinion about the change at all — it was trying to be careful with the window. A flag names what the user wants done; the budget decides **when** that happens, never **whether**. If the window cannot cover the work the flags name, pause and resume per Step 0c, and never silently buy a cheaper version of what was asked for. One run spent `--one-shot` where `--quick-description false` named the full panel, then killed two review swarms citing a quota it had misread; both reached the user as work they had asked for and not received.

## Important Rules: Rule 8 (full text)

8. **Capture every decision you made alone at the time you made it, and publish it while the change request is still open.** The capture is a line in the local ledger; the publication is a collapsed fold in the description, written as soon as the request and the first entry both exist and rewritten whenever the ledger grows. A record that lands after the merge has been delivered to nobody, which is why `tick` refuses `merge` with the `ledger` item still pending. Never a comment, on the change request or on a thread. The record is what replaces the conversation, so it carries the reasoning and nothing about the process that produced it — see **The decision record** for what earns an entry and the budget it has to fit in.

## Important Rules: Rule 11 (full text)

11. **The merge is not the finish line, and "merged" is not "deployed".** Step 0b works out how the change reaches production and Step 10b confirms it got there, tied to the commit that landed rather than to a job going green. Unverified is a reportable outcome — **never** upgrade cannot-observe or timed-out into success.

## Important Rules: Rule 12 (full text)

12. **Nothing reaches the first unattended step with the phone unarmed.** A ping is the only thing that writes `armed_at`, and an unarmed session is silent through every permission prompt, question and failure in the run. On a hand-off a fix skill has already sent it at its own Step 0; on a direct invocation and on a mid-run amendment, Step 0d sends it. Exactly one of them does, and a run where neither did is a run nobody can reach. Pinging only at the end arms the session at the exact moment it stops mattering.

## Important Rules: Rule 14 (full text)

14. **Never hand the user a command you can run yourself.** If Step 0b found the deploy and this session can reach the target, Step 10c runs it. A run that finishes with a block of commands for the user to paste has failed at the one thing it was for, and it fails in the worst way — looking finished. The same goes for anything else in reach: pulling a repo, restarting a service, installing a file on a box you already have access to, and reclaiming the worktree and branch the merge just finished with (**Step 10d**).

## Important Rules: Rule 15 (full text)

15. **A broken deploy is warned about, never fixed.** No rollback, no revert, no re-run of a deploy job, no touching the runtime. Gather the evidence, ping immediately, and stop. An unattended agent reverting production at 2am is worse than a bad deploy somebody has been told about.

## Important Rules: Rule 16 (full text)

16. **Push the merge request's link the moment it exists.** Step 4b pings with the URL in the same batch that opens it, and Step 0d carries it instead on a run where it was already open. Never leave it to a turn-end notification: the hook appends a link only to a body that already **named** a merge request, and that body is a model's summary of a turn whose headline was something else, so an unmentioned merge request is simply never delivered. Pinging only at the merge hands over the link at the one moment it is no longer worth opening.

## Important Rules: Rule 17 (full text)

17. **A published page is linked bare.** A label and the URL on their own line, and nothing after it — never a clause naming what the page contains, who can see it, or that it updates as the run goes. Step 4b's plan link, Step 4b's checklist link and Step 8b's diagram link are all this, and so is any link added here later. Whoever reads a trailing clause is either the user, who wrote the run that produced the page, or a reviewer, who opens the link rather than reading about it. Two of them were wrong as well as redundant: the checklist clause restated the page's own heading, and the diagram's "private" note is false on a store that publishes public. **The fix skills' plan gate is the same rule in the chat** — the message before the approval question carries the URL and nothing else — and it is theirs to keep, not this skill's.

## Important Rules: Rule 18 (full text)

18. **One swarm at a time.** Run every swarm the flags name — Rule 7 and **Step 4**'s flag checkpoint both require it, and this rule is not permission to skip one — but run them **one after another**, with each swarm's completion notification as the trigger for the next. **Two providers in one `review-code` call count as one swarm**: the flag asked for the pair, and each half spends its own provider's quota. Several correctly-sized swarms running together are not correctly sized: `review-code` and `changes-description` each size a fleet against the diff in front of them and neither can see the other, and Step 0c's quota reading happens at a step boundary, where it cannot see spend already committed to agents in flight — so the window is gone before the next boundary arrives to notice. **In a stack (Step 10) the limit is one swarm across the whole stack**, not one per merge request, and that is where it broke: a run launched the review and the full description panel for two merge requests at once, roughly 72 agents, and spent about a quarter of a session window in five minutes. It did that immediately after being caught skipping swarms altogether, which is the thing to watch for in yourself here — the over-correction was a second defect, not the fix for the first. **A directory-scoped variant is not a swarm the flags named.** Where the harness lists scoped copies of `review-code` or `changes-description` — this repo ships one per profile, and a worktree puts its own path in front of them — and tells the run to invoke each variant whose directory the changes touch, that is one swarm multiplied by the variant count rather than several the flags asked for. Decline the variants and run the unscoped skill once. This rule's first clause does not reach that case and must not be read as reaching it: skipping a scoped copy is not skipping a swarm. The user-level `CLAUDE.md` carries the mechanism.

## Important Rules: Rule 19 (full text)

19. **A missing credential is a question, never a puzzle.** The moment a command fails for an expired or absent login you can name, stop and run **The re-auth gate**: say which credential and the command that renews it, record the blocker on the checklist, ping at `permission`, and ask `Have you reauthenticated?` with `Yes` and `No`. Never derive a way around it, never try a second credential path or another account, never switch the verification off or quietly downgrade it to one that needs no credential. A recorded fallback — the borrowed dependency tree, the provider-free harness — is allowed *after* the gate has fired and has its ceiling reported; an invented one never is. The cost asymmetry is the whole argument: telling the user at the first failure costs one notification they can act on, and discovering it forty minutes later costs everything in between plus a worse answer than the one they would have given.
