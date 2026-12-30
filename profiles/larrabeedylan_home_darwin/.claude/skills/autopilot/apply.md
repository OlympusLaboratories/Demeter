## Step 8: Infrastructure Apply Gate

**Skip this entire step when `iac_bot` is empty.** Otherwise the branch may contain an infrastructure plan that has to be applied from the PR branch *before* the merge, because merging an unapplied plan ships code whose infrastructure was never created. **That premise is about a merge, so it falls away when there is none**: on `--merge false` nothing is applied here either, and the subsection below says why.

Detect it: fetch the PR's raw notes (not just discussion threads — the bot usually posts plain notes, which a thread-only fetch discards) and look for notes authored by `iac_bot`. None means this gate does not apply; go to Step 8b.

### A green plan is not a reviewed change

**The review has to have passed before the apply comment goes up.** A successful plan says the configuration is valid and shows what would change; it says nothing about whether that change should happen. The apply is the step that touches real infrastructure and the least reversible thing this run does — a destroyed resource, a recreated database or a rotated credential is not undone by closing the pull request afterwards. So the apply waits on the same review the merge waits on, and it waits on it **first**, not alongside it.

Posting the apply comment requires all of these. Check them in order, and check them again after any push, since a push re-triggers the review and may withdraw the approval (Step 6):

1. **Every review this run commissioned has reported.** The forge's reviewer has produced a verdict, and — where `--review` resolved to `true` — the Step 5b swarm has finished. Both where both are relevant. A swarm still in flight is a review that has not reported, however green the plan and the pipeline are. A review that failed or came back incomplete has not reported.
2. **The verdict is a pass**, not silence. An approval, or a review whose findings are all resolved. A verdict that cannot arrive is not a pass either: where Step 6 established that the configured reviewer is not installed in this repository, that review does not exist and condition 4 governs. Where the reviewer declined the change as too large to read, the swarm that replaced it is the review (Step 6), and its findings, all fixed or answered, are the pass.
3. **No open feedback is left on the change.** No unresolved reviewer threads, and every confirmed swarm finding either fixed or answered on its thread. An open finding is feedback that may change what the plan does, and applying first spends the review.
4. **Where no review of any kind was available, review it yourself before applying.** Both absent — no reviewer installed here and `--review false` — means nothing has read this change but the bot that planned it. Do the review yourself, as Step 6 already requires when the configured reviewer cannot run: read the plan output directory by directory, read the diff against what the plan says it will create, change and destroy, and record in the run notes that it was your own review and what you checked. Then apply. **Never apply on a green plan with no review of any kind behind it** — that is the case this gate exists for.
5. **No `Before merge` human step is open.** Read the tickets for it now, by **A step only the user can take holds the landing**, which also names the exceptions.

A plan that would **destroy or recreate** anything is a Step 11 escalation whatever the review said. Raise the question there rather than settling it inside your own review.

**`--merge false` switches this step off. Never post the apply comment on a held run.** An apply is not a step towards landing an infrastructure change — it *is* the landing, and the merge behind it is bookkeeping. For application code the merge is the irreversible step and the deploy follows it; here that order inverts, which is why this step already calls the apply the least reversible thing the run does. A flag whose whole purpose is *do not land this without me* cannot cover only the cheap half of landing it. The asymmetry settles the rest: holding the apply costs a change that is reviewed and ready with its plan unapplied, which the user discharges with one comment, while applying under `--merge false` costs infrastructure nobody agreed to and is not undone by closing the change request afterwards.

**The plan is not withheld, only the apply.** The bot posts the plan on the push and this step never suppresses it, so a held run hands over strictly more than a held code change does: a reviewed diff with the exact set of resources it would create, change and destroy, already rendered where whoever applies it will be looking.

**Expect the forge to call the change not mergeable, and say so rather than leaving it to be found.** Where the bot publishes an apply status and the repository requires it, the one unmet check on a held run is the one this step deliberately refused to satisfy. That is the intended outcome and not a failure to drive the pipeline green — but a run reporting *green, reviewed and ready* over a required check it is holding red has misreported the only thing the user needs to know. Step 9's hand-over line and Step 11's ping both name the unapplied plan for that reason.

On a held run go to **Step 8b** with the plan unapplied, and then to Step 9, which is where the run ends.

In a stack, each member clears its own gate. A predecessor's review says nothing about this change.
<!-- profile-only: home -->

**Where `merge_claim_label` is set, on a merging run, join the merge queue and take the mutex before the apply rather than before the merge.** The apply is the landing of an infrastructure change, so a second run applying between this apply and this merge is the defect Step 9's mutex exists against, one layer down. Step 9's *Serialize the merge* subsection owns the sequence and the release. **Open `~/.claude/skills/autopilot/merge-queue.md` now and work steps 1 to 4 of its sequence, then come back here to post the apply.** Its step 2 is the base check that the next section asks for, so take that check once, under the mutex. After the apply, Step 9 takes its step 4 again and then its step 5, the merge. **Where a run comes back here after an apply, *Leaving the merge gate* in that file replaces step 1.**
<!-- end profile-only -->

### Running the apply

**Only on `--merge true`.** A held run never reaches this sub-step — it has already gone to Step 8b.

**Clear the base check before you post the apply.** Open `~/.claude/skills/autopilot/merge.md` now and work *Account for what landed on the base*. Post only when `basecheck` is `done` or `skipped`: `tick` refuses `apply` while it is `pending`, but nothing refuses the comment itself. A finding from that check sends the run back to Step 6. After any push it made, check the conditions above again before you post.

**An apply note from before the last push does not count.** `iac_apply_marker` names no commit, and any push makes the apply owed again, a rebase or a base merge included. Read the time of the last push, each command in its own call:

```bash
git fetch "$DEFAULT_REMOTE" "+refs/heads/${BRANCH_NAME}:refs/remotes/$DEFAULT_REMOTE/$BRANCH_NAME" --quiet
```

```bash
TZ=UTC git log -g -1 --date=iso-strict-local --format=%gd "$DEFAULT_REMOTE/$BRANCH_NAME"
```

That is when this clone's ref moved, so for somebody else's push it is the time of the fetch. Compare it with `created_at` in the raw notes, never with a commit's date, which can be much older than its push. **A failed fetch or no output means that no note counts**: post nothing and escalate.

Collect every directory the bot reported a plan for, from every `iac_plan_marker` note, older ones included.

**Never post the apply comment while an earlier one still waits for its result on a directory planned before it.** That apply can report after the new comment and pass for it. Wait for those results first, and escalate when the watch expires a second time without them. An apply that reported an error has its result.
<!-- profile-only: home -->

**Where `merge_claim_label` is set, read `merge-claim.sh queue` again immediately before you post any apply, the first one and each later one.** Post only where this change request is the marked holder, as step 1 of `~/.claude/skills/autopilot/merge-queue.md` defines it. Otherwise post nothing, and stop and report what holds the mutex. The base check, the wait for CI and the wait for an earlier apply can each outlast the queue entry, and a prune then lets another run take the mutex.
<!-- end profile-only -->

Run the apply by posting the comment the bot expects, once after the last push. When one newer than that push is already there, do not post another. Use the forge helper's `create-comment`. It reads the body from stdin, and its `help` row gives the arguments:

```bash
$(~/.claude/scripts/skill-env.sh get api_script) create-comment <arguments> << 'ENDOFBODY'
<the comment the bot expects>
ENDOFBODY
```

If the worktree isolation guard refuses the heredoc, write the comment to a file and end the command with `< <scratchpad>/apply-comment.md` instead.

Then wait — via the watcher, not a sleep loop — until **every** one of those directories has an `iac_apply_marker` note newer than that comment. An apply that was still running at the push reports after it, so newer than the push is not enough.

- Every one of them has such a note → tick `apply=done` and go to Step 8b.
- An apply reported an error → **stop, do not merge, and escalate.** A failed infrastructure apply can leave partial state, and that needs a person. Re-tick the item with the failure as its blocker rather than leaving it claiming to be in flight behind a wait that has ended.
- A directory has no such note yet → keep waiting. When the watch expires a second time after that comment with one still missing, escalate instead of re-arming it. The first expiry can come a minute after the comment, so it proves nothing. A later push can also have removed that directory from the change, and then no result comes.

**The `apply` item is ticked in the same batch as the comment that posts the apply**, `in-flight` with the planned directories as what it waits on, because it is the one item on the page whose step mutates real resources and the only evidence a reader has that it happened:

```bash
~/.claude/scripts/run-checklist.py tick <items>.json \
  'apply=in-flight:the bot applying <the planned directories>' --publish
```

This item exists only on a run whose checklist was seeded with `--iac`, which both fix skills resolve at their Step 2b, and only alongside `--merge` — so a held run reaches Step 8b with no `apply` item and owes nothing here. **A seeded item nothing ticks is the same defect as a flag nothing passes**, one step further on: the page would hold every later turn end on an obligation that had in fact been discharged.

The gate also sits after the forge's own approval requirements for a practical reason on top of the review one: the bot will usually refuse to apply before the PR meets them.

## Next

Open `~/.claude/skills/autopilot/diagram.md` for Step 8b, with or without an apply. Stop instead when the apply failed.
