## Step 9: Merge

### Account for what landed on the base — on a held run too

Several of these runs per repository is the normal mode of work, and the isolation between them is physical only: a worktree each, one branch each, and nothing that lets a run learn another exists. Each one cut from a freshly fetched default branch at Step 2 and has not looked since. So before anything lands or is handed over, ask what arrived underneath it.

Three commands, one per call, and they cost nothing on a repository with one run in flight:

```bash
git fetch "$DEFAULT_REMOTE" <DEFAULT_BRANCH> --quiet
```

```bash
git merge-base HEAD "$DEFAULT_REMOTE/<DEFAULT_BRANCH>"
```

```bash
git rev-list --count <merge base>..$DEFAULT_REMOTE/<DEFAULT_BRANCH>
```

**Zero means nothing landed since this branch was cut.** Tick `basecheck=skipped:<reason>` and go on. Where an earlier round already ticked it `done`, leave it `done`: zero then means nothing landed since that round.

**Read the merge base in its own call and write the SHA into the next command as a literal.** This step runs inside a worktree on every `--branch new` run, and the one-line form — `git rev-list --count $(git merge-base …)..` — is refused there: *names git in a form too complex to verify that it stays inside the worktree*. What is over the bar is the whole command's static complexity rather than any one shape: two plain `git` lines in a single call **run**, and so does a lone `DEFAULT_BRANCH=$(git …)` capture. So this is no reason to split every block that names `git`. Shell state does not survive between calls either — only the working directory does — so the SHA cannot be carried in a variable and has to be pasted in.

**Nothing derives this for you, and the reason is worth holding on to.** The count is observable, but what it *means* depends on when it was taken: a branch cut from a freshly fetched base reads zero at the start of every run, so a waiver recorded from an early reading is permanent — a skipped item is never revived — and false by the time the merge comes round. An unfetched ref reads zero whatever has landed, and merging the base in moves the merge-base and returns the count to zero with the work still owed. All of that was reproduced, which is why `basecheck` sits with `plan` and `review` among the items only the run can discharge.
<!-- profile-only: home -->

**On a merging run this read is the early one, not the deciding one.** It runs here so a `--merge false` hand-over has an answer, because such a run never reaches the merge queue. A run that is going to merge takes the claim first and reads again underneath it — *Serialize the merge* step 2 — because only then can nothing land while you look.
<!-- end profile-only -->

**Non-zero is the number of sibling commits to account for**, and the work is three things in order.

First the mechanical check, which touches no worktree and so runs from wherever the session stands:

```bash
git merge-tree --write-tree "$DEFAULT_REMOTE/<DEFAULT_BRANCH>" HEAD >/dev/null
```

Exit `1` is a textual conflict to resolve before going further. **Exit `0` is weaker than it looks, and this is the whole reason the step exists.** Measured on git 2.54.0, two branches off one base:

| Overlap between the two branches | exit | reported |
| -- | -- | -- |
| Same lines of the same file | 1 | yes |
| Adjacent lines | 1 | yes |
| Same file, 33 lines apart | **0** | **no** |
| Different files entirely | **0** | **no** |

The two rows git calls clean are the ones that ship broken code: two runs editing distant parts of one file, and two runs editing different files where one breaks the other's contract — a changed signature in one branch and a new caller in another. Both merge clean and both go green.

Second, scope the question to what actually landed. Two calls, both taking the merge base you read above as a literal — the same SHA, for the same reason:

```bash
git diff --name-only <merge base>..$DEFAULT_REMOTE/<DEFAULT_BRANCH>
```

```bash
git diff --name-only <merge base>..HEAD
```

A file in both lists is the same-file-distant-lines row. For the cross-file row, collect the symbols the sibling commits changed and grep this branch's touched files for references to them — that is the signal git has no way to produce. Add `--diff-filter=A` to the same two diffs to list what each side adds.

**The sibling side is only the commits the count reports.** Read the merge base fresh every round, and never paste one from an earlier round. After an earlier round's merge, the merge base is the base tip that round covered, so the count, both diffs and the question below cover only what landed since. A pasted earlier SHA recounts commits already covered and pays an agent for them again.

**Ask every later question against the merged tree, and merge only once the count above is read.** The two diffs say what each side changed; whether they interact is a question about the tree they make together, and reading the merged file answers it where comparing two diffs guesses. So merge the base in here — **this is step 3's merge, placed, and never a second one** — and never ahead of the count, because merging moves the merge-base and returns that count to zero with the work still owed, which is the hazard named above. On a zero count there is no sibling commit to merge and nothing to ask.

**Then run the repository's own test command on the merged tree** — the one its CI runs, so every check CI runs is run here rather than left for an agent to remember. A red suite is a finding and takes the route below. **A suite that cannot run here is not green**, whatever stopped it: it earns no skip, and the agent spawns. This is the one credential failure that does not fire **The re-auth gate**, because the suite only earns a skip here and blocks nothing. Say in the report that it could not run, and why.

Third, decide whether the semantic question needs an agent. **Prose is an allowlist**: a path is prose when it is a `README*` or `CHANGELOG*` file, an `AGENTS.md` or a `CLAUDE.md`, or anything under `docs/`. **Every other path is code**, a `SKILL.md` and every other markdown file included, because a skill file is instructions a run executes. Scripts, tests, hooks and configuration are code too.

**Skip the agent only when all four hold:**

- every path in both lists is prose, or no path is in both;
- the symbol grep above found no reference;
- no side adds a test, checker or CI file while the other side's commits touch any path outside the prose allowlist;
- the suite is green on the merged tree.

**No shared path does not earn the skip on its own.** That is the different-files row of the table, the one a changed signature and a new caller produce, and the symbol grep is what answers it. **The green suite is what makes a shared `CLAUDE.md` safe to skip**: checkers pin that kind of prose, and the suite runs them. Drop that condition and a prose-only overlap is evidence of nothing. Read the base tip the round covered, in its own call:

```bash
git rev-parse "$DEFAULT_REMOTE/<DEFAULT_BRANCH>"
```

Then record the skip with that SHA as a literal:

```bash
~/.claude/scripts/run-checklist.py tick <items>.json \
  'basecheck=done:prose-only overlap, suite green, no agent; through <base tip sha>' --publish
```

Otherwise hand **one** agent both diffs and one question: *does either change invalidate an assumption the other relies on?* It answers with a `file:line` or says plainly that it found nothing. **One agent, not a panel** — Rule 18 governs this, and a swarm per merge is exactly the over-correction that rule exists to name. Record its answer the same way, as `basecheck=done:<verdict>; through <base tip sha>`.

**That agent writes nothing under the repository, and the read when it returns is what makes that true.** Put it in the prompt: it creates, edits and deletes nothing under the repository, it copies anything it needs into a `mktemp -d` of its own, and it removes that directory before it finishes. Then read the tree yourself the moment it answers:

```bash
git status --porcelain --untracked-files=all
```

**The prompt is the weaker half and the read is the stronger one, which is the opposite of how the two read on the page.** That clause was given to two agents at this very step — the second of them warned by name about the first's violation — and both wrote into the repository anyway. Both disclosed it, both cleaned up, and both reported a clean tree afterwards, so self-reporting is not the gap either: the writing had already happened and the verification was honest. A new path here is a finding to report rather than something to stage, and reporting it **here** is what makes it attributable, because the same file found three steps later belongs to nobody.

**The `file:line` it answers with has to name a line on this branch's side.** That is the line a reviewer would change, and it is the only line that can ever anchor. Measured in a planted repository: a line the base contributed appears **zero** times in the pull request's own diff both before the base merge and after it, because the merge moves the merge-base and leaves the sibling's lines standing on both sides of it, while this branch's own line appears in both. So an interaction locatable only in what the base contributed has no line to anchor to — that is a fact about the diff rather than about the push, and no ordering below repairs it.

**Push that merge before routing the finding.** `fix-feedback` posts each one against the pull request's **pushed head** — its `create-diff-comment` sends that head's sha as the commit to anchor against, and the forge resolves the line inside that commit's diff — and that skill is forbidden from pushing by its own Rule 2, so the push is this step's or it is nobody's. Observed on OLY-307's run: the base merge sat local and unpushed when the finding was posted, the forge refused the line as unresolvable, and a finding whose whole subject was two edits meeting at one line degraded to a file-level note with the line it cited discarded. **No path gains a push by this**: only a non-zero count can produce a finding, step 3 pushes on that path anyway, and this is that same push taken before the routing instead of after it. A zero count produces no finding and still pushes nothing.

**A finding with no line on this branch's side is file-level by construction, so ask for that and say which it was.** `create-diff-comment` takes `-` in place of the line for exactly this, and letting the line be rejected instead arrives at the same comment through a refusal while reporting a line the reader cannot use. `fix-feedback` Step 8 already requires every unanchored note to be named with its reason, and the two reasons are not equal: *the finding's subject is a line the base contributed* is the honest one, and *the branch was not pushed* is the one this step exists to stop producing.

**Routing: a real finding is review feedback.** It goes to **Step 6 branch 1** through `fix-feedback`, never straight to a fix, because a change made here is a change nobody reviewed. Nothing found is one line in the report, `basecheck=done` with the base tip it covered, and the run proceeds.
<!-- profile-only: home -->

**Where this run holds the merge queue and no infrastructure apply has run, release it first** — a change request going back for a review round is not ready to merge, and holding its place would stop every ready one behind it. It re-joins at the back on the way through this step again. After an apply, keep it, by *Leaving the merge gate* in `merge-queue.md`.
<!-- end profile-only -->

**This is a checklist item rather than a paragraph, and `tick` enforces it.** The arming instruction appeared in this skill twice and a real run skipped it anyway; that is the whole reason the run checklist exists. So `run-checklist.py tick` refuses to put `apply`, `merge` or `ready` in flight or done while the paired `basecheck` is still pending, matched on the suffix so a stack's `merge@2` answers to `basecheck@2` and never to a sibling's. Both ways through fit in the same command as the tick they unblock. **`apply` is in that set because the apply is the landing** on an infrastructure change, at a step before the merge — a gate that caught only the merge would fire once the infrastructure had already moved. Step 8 sends the run to this section before the apply, and the run then goes back to `apply.md`.

**Check `--merge` before anything else below this point.** When it is `false`, this step is where the run ends: the pull request stays open and unarmed, and you go straight to Step 11 to report. Do not merge, do not enable auto-merge, and do not ask whether they have changed their mind — the flag was set before the run started precisely so that nobody has to be available now. Say in one line that the pull request is green, reviewed and ready, held unmerged per `--merge false`, and give the link. **The base check above still ran**, and its result belongs in that line: handing over a change request whose base moved underneath it, without saying so, hands over the defect along with it. **Name each open `Before start` or `Before merge` human step in that line too**, read from the tickets now, as the user's to do before they merge. Never call the change ready to merge while one is open.

**On an infrastructure change that line says the plan is unapplied**, because Step 8 held the apply along with the merge. Name applying as the user's action, and never call the change ready to merge: where the bot publishes a required apply status it is still red, deliberately, and that is the one fact the hand-over exists to carry.

Everything below applies only when `--merge` is `true`.

**Read the human steps now, and again in the last call before the one that merges.** While a `Before merge` box is open the change is not ready to merge: arm no auto-merge and do not merge, by **A step only the user can take holds the landing**.

### Re-read the verdict here, as late as possible

**The state Step 6 gathered is already stale.** A reviewer can report between your last read and the merge call, and that window is exactly as long as this step takes. Observed on this repo: the reviewer requested changes 77 seconds before the merge, after the last state read, and the merge went through anyway. Nothing in Step 6 could have caught that, because the event had not happened yet when Step 6 ran.

So read the review verdict and the open threads **again, in this step**, in the last call before the one that merges. Two fields, and conflating them is what went wrong:

- **A review job going green is not an approval.** `review_job` passing means the reviewer *ran*, or that it declined a change too large to read (Step 6). The verdict is a separate field — ask the helper's `help` for the one this forge uses — and a green check beside a rejecting verdict is the shape this failure takes. It looks like consent and is not.
- **Changes-requested blocks the merge outright**, however green the checks and however long the run has waited. An *empty* verdict is a different thing and is not blocking where the repository configures no approval rule (Step 6). Those two readings must never collapse into "no approval yet, carry on".
- **Neither field carries the commit its verdict was decided on, and the one that looks like it does is the trap.** The review listing prints a `commit_sha` per review, and it is not provenance: measured here, it named a commit created **1m33s, 5m04s and 8m32s after** the review was submitted, each time the merge commit a later push had produced. Nor is it reliably the head — on one of those same requests two earlier reviews still report a commit the head has long since moved past — so comparing it against `head_sha` settles nothing, the match holding for a verdict that moved exactly as readily as for one that did not. `review_decision` is decided for the change as a whole and carries no commit at all. The forge owns that field, so read it as the trap it is rather than substituting a value of this repo's own.

**What does answer *on which commit* is the review job's own conclusion on the current head.** The helper's check-listing subcommand resolves the head itself and lists the checks recorded against that commit, so `review_job` green there is per-commit evidence that the reviewer **ran** on the tree about to be merged. A size skip is the exception: the job can go green there and nobody reviewed that tree. The label that Step 6 names shows it. The fields that do *not* move are `review_id` and `submitted_at`, which is what makes them the discriminator: a review submitted after the head commit was created is a fresh verdict, and one submitted before it is being carried forward. Neither half is sufficient alone — the job says which commit, the verdict says what was decided. And where the default branch configures no stale-review rule (Step 6), nothing observable proves the reviewer *re-*approved; say so rather than reading a surviving approval as a fresh one.

A verdict that blocks **on a finding** sends you to **Step 6 branch 1** — it is review feedback and goes through `fix-feedback` — never to Step 11 and never to the merge. A verdict that blocks without having assessed the change is the third case in the section below, and `fix-feedback` has nothing to work with there. If the merge has already landed when you notice, say so plainly and do not revert it; the recovery is a follow-up change, per Step 4b.

**Read the verdict from the status call, not from the thread list.** A reviewer can submit a blocking review with an **empty body**, and `pr-reviews` drops empty-bodied reviews by design — so the thread list shows one ordinary inline comment, `mergeable_state` reads `clean`, and the only trace of the block is the `review_decision` field. Observed exactly that way on this repo. Ask the helper's `help` for its review-list subcommand when you need the reviews themselves with their ids and states — `pr-review-list` on one adapter, `mr-approvals` on the other — and use its thread listing only for threads.

### A blocking verdict is a problem to clear, not a reason to stop

**Handing the user a button to press is not an escalation — it is the run giving up one step from the end.**

So when a verdict blocks, decide first whether the review made a claim about the code at all, and then whether that **finding** is right. Those are the only two questions that matter:

- **The finding is right, or you cannot show it is wrong** → it is review feedback. Step 6 branch 1, through `fix-feedback`, and fix the code. A finding you merely dislike is a finding you fix.
- **The finding is wrong, and you can prove it** — the claim is contradicted by the repository, by the diff, or by this change's own CI — then the verdict is stale and clearing it is yours to do. Answer it on the thread first, with the evidence, so the reasoning is on the record where a human reads it. Then work down the ladder below and keep going until one rung works.
- **The review makes no claim about the code** — its own body says it did not assess the change: a skip, a budget abort, a crash, a reviewer reporting that it could not read the diff. There is nothing to fix and nothing to disprove, so neither branch above applies. Establish it from the review body and, where the reviewer names a remedy, from whether that remedy can actually run: work the ladder anyway, then say which rungs you tried and what each one answered. Then dismiss it, with a message naming that the review reports no finding. This is the one dismissal that needs no disproof, because there is no claim to disprove. **One cause skips rungs 1 to 3: a change too large for the reviewer to read.** Step 6's *A reviewer that could not see the change* governs it: go straight to rung 4, and only while its verdict still blocks.

Ask the helper's `help` for what this forge actually offers, and take the first rung it has:

1. **Re-run the review job** (`rerun-check`). Often answers `not rerequestable`, which is not the end of the ladder.
2. **Re-run the whole workflow run** (`rerun-workflow`). A check run and its workflow run are different objects, and the second is re-runnable when the first is not.
3. **Re-request the review** (`request-review`). This fires a reviewer whose workflow triggers on `review_requested` — check the repository's own trigger list rather than assuming it does not.
4. **Dismiss the stale review** (`dismiss-review`), with a message naming the evidence that disproves it — or, in the third case above, naming that the review reports no finding. The thread, your reply and the dismissal message all stay on the change request, so the judgment is auditable rather than hidden.

Three hard limits on that ladder:

- **Never dismiss a finding you have not disproved.** Dismissal is the assertion that the reviewer is factually wrong about this code, and making it because the verdict is inconvenient is the one abuse of this section that would be worse than stopping. If you cannot point at the repository, the diff or a CI log, you do not have the proof, and it is an escalation. The third case above is not an exception to this, because a review that never assessed the change carries no finding for the rule to bite on. What the rule forbids absolutely is reading a finding you dislike as a non-finding: a review that reports findings is never the third case, however weak they are.
- **Never push an empty or no-op commit to shake the verdict loose.** It pollutes the history of a change that did not need it, and rung 2 or 4 does the same job honestly.
- **Where the helper has no rung at all** — no re-run, no re-request, no dismissal — the capability is absent on this forge and *that* is the escalation. Say which subcommands you looked for, per the empty-value rule in Step 0.

Record the clearing in the decision ledger either way: which rung worked, and the evidence the finding was wrong.
<!-- profile-only: home -->

**On a merging run, open `~/.claude/skills/autopilot/merge-queue.md` now, before *Merge it*.** It holds *Serialize the merge*, and its sequence ends with the merge itself. After an apply, the run already holds the mutex, so continue at its step 4: the verdict read that counts is the last one before the merge.
<!-- end profile-only -->

### Merge it, once every gate is clear

Check `require_human_approval` first. When it is true, a review bot's approval **is not sufficient** — wait for at least one human approver. The user driving this run counts as a human; other bots do not. This is the one gate autonomy never waives, and it is the reason this skill is safe to leave running.

**When a covered ticket has a `## Human steps` section, ticked or not, never arm auto-merge**, whatever the list below says: merge directly, right after the last read of that section. Auto-merge fires later on the forge's own schedule, and a box can be added or opened in between.

**Name the commit in every merge call, an arming included.** The helper requires the full SHA, and the forge refuses the call when its head is another commit. Read the SHA in its own call, and paste it as a literal:

```bash
git rev-parse HEAD
```

That is the commit you pushed and watched. Never name a head because the forge reports it: nobody may have checked it.

**Another head goes back to Step 5**, whether the forge refused the call for it or the last status read already shows it. Never make a second call with the forge's SHA, and never fall back to the direct merge. Fetch the branch, rebase yours onto that head, and watch it like your own push. Two things are owed again before the merge:

- **Review every adopted commit yourself.** Somebody else wrote it, the one swarm ran before it, and a reviewer can decline a change for its size.
- **Apply again where an apply ran.** An apply noted before does not count for the new head. Take Step 8 again.


- **Infrastructure repos** (the Step 8 gate applied): merge **directly**. Never enable auto-merge here — auto-merge fires the instant the pipeline is green and can beat the apply, merging a plan that was never applied.
<!-- profile-only: home -->
- **Where the merge mutex was taken**: merge **directly** too, in step 5 of `merge-queue.md`. Auto-merge is wrong here for the same reason by a different route — it fires on the forge's own schedule, which cannot be sequenced from outside, so the mutex could be released while the merge had not happened yet.
<!-- end profile-only -->
- **Everywhere else**: enable auto-merge (squash). This is what "as soon as possible but only as soon as appropriate" means in practice — the forge merges the moment its own conditions are met, with no polling and no race. Note what it needs before relying on it: the helper's own usage text requires auto-merge enabled on the repository **and** at least one required check or review on the base branch, so where either is absent this is not a path and the direct merge is.

Then keep watching until the state is actually `merged`. Auto-merge can be cancelled by a failing pipeline or a new push, so arming it is not the same as it having happened. A forge can also keep it armed after a push, because it compares the SHA only when you arm. **So when you arm it, arm the watch again with `STATUS` in the `Monitor` filter, or with no filter**: that line names the head, and the filter in the watcher's README drops it. When the head moves, cancel the auto-merge and go back to Step 5.

**A refused arming is not a refused merge**, and the two have different recoveries one call apart. Where the forge answers that auto-merge is not allowed on this repository, the third bullet is not a path here at all — and **the fallback is the direct merge, never a retry**, because the answer is a repository setting rather than a transient state, so the same call refuses identically every time however long you wait. Take the direct merge and say in one line that auto-merge was unavailable, rather than reporting a failure.

**Falling back to the direct merge does not relax any gate.** Auto-merge is partly safe because the forge re-checks its own conditions at the moment it fires; a direct merge has no such re-check, and the late verdict read in this step is what substitutes for it. So re-read the verdict and the open threads in the last call before merging directly, exactly as *Re-read the verdict here, as late as possible* requires, and `require_human_approval` outranks all of it unchanged. The third branch is another route to the same gate, never licence to merge eagerly.

If the merge is refused for another reason, report the exact blocker. Where the forge says the branch is behind, work *Account for what landed on the base* again. With no finding, merge the base, push, go to Step 5. Surface anything else.

### 9a. Delete the source branch

Once the state reads back as `merged`, delete the branch from the remote:

```bash
git push "$DEFAULT_REMOTE" --delete "$BRANCH_NAME"
```

**This is part of merging, not tidying up afterwards.** A merged branch left on the remote is not cosmetic. `wtclean` decides a worktree is finished by its branch's upstream being **gone**, and that is its only signal — so a surviving remote branch means the worktree, the local branch and the whole checkout sit there indefinitely, and the user ends up pruning by hand the thing the run was supposed to finish.

Five rules:

- **Only after the merged state has been read back.** Never alongside arming auto-merge, and never on a refused, cancelled or still-pending merge. Until the merge actually lands, that branch is the only copy of the work.
- **Already gone is the goal, not a failure.** The forge may have done it first — a change request here is opened with its remove-source-branch flag set where the forge has one, and a repository may carry its own delete-on-merge setting. `remote ref does not exist` means the job is done; report it that way rather than as an error.
- **Only this run's own branch.** Never the default branch, never a branch belonging to another change request, never a branch this run did not push. Rule 6's one-branch scope covers the delete exactly as it covers the push.
- **In a stack, one member's branch is the next member's base.** Delete it only once no open change request targets it. Where one still does, retarget that change request at the default branch first: some forges do that themselves when a base branch is deleted and some leave the dependent change request pointing at nothing, and *some* is not a thing to rely on. Step 10 merges in order, so in the normal case the successor has already merged or been retargeted by the time this runs.
- **The worktree you are standing in is not yours to remove here.** Deleting the remote branch is what lets `wtclean` see it; **Step 10d** then runs that cleanup from the main working tree, where the finished worktree is no longer the one under your feet. Never remove it from inside it.

**A human who merges mid-run leaves the same branch behind.** Where Step 4b finds the change request already merged by somebody else, delete the source branch the same way, under the same five rules.

**On `--merge false` nothing is deleted**, because nothing was merged. Say in the Step 11 report that the branch stays until whoever merges it deletes it — and where the forge has no per-change-request flag for this, name its repository-level delete-on-merge setting as the fix, so the user changes one setting once rather than deleting a branch per change request.

Then go to **Step 10b**. The merge is not the end of the run: the change has not reached anything yet, and the local checkout still holds the worktree and branch it was built on — Step 10d reclaims those once the deploy question is settled.

## Next

After the merge and Step 9a, open `~/.claude/skills/autopilot/deploy.md` for Step 10b. On `--merge false`, open `~/.claude/skills/autopilot/close.md` for Step 11.
