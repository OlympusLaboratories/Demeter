## Step 6: The Review Loop

Each time the watcher wakes you, gather the current state — MR state, labels, pipeline status, approvals, unresolved threads — and then branch **in this priority order**. The ordering is not arbitrary and is the most commonly botched part of this flow:

> **Review comments outrank CI, always.** Addressing comments means pushing, and every push starts a new pipeline. Waiting for a red or running pipeline before handling open threads throws away a complete CI run, every time.

1. **Unresolved threads exist, or a swarm this run launched has reported confirmed findings** (whatever the pipeline is doing) → invoke `fix-feedback --autonomous` with the `Skill` tool, **passing that argument string and nothing else — no merge request URL**. It takes both sources as one queue: it reads the swarm's findings out of the conversation, and its Step 3b posts every finding the merge request does not already carry as an anchored comment *before* fixing any of them — so a swarm finding becomes a thread on the merge request like any other, and survives this run. If the pipeline has also failed, diagnose it in the same pass and fold the fix into the **same push** — never push twice. Then return to the watcher.

   **The invocation form is stated rather than left to inference, and that is the fix for a real failure.** This branch used to describe the gathering behaviour it wanted — the mode that takes its findings from the conversation — without ever saying to omit the argument. A run here is holding the merge request URL and has been using it for everything else, so passing it is the natural move, and it was the wrong one: the URL selected that skill's Mode A, whose queue was built from the fetched threads alone, and the swarm's findings were discarded. It happened twice, on runs holding 4 and 18 confirmed findings, and both survived only because the run re-read the mode table and assembled the queue by hand. The URL also buys nothing — Step 3b.1 resolves the merge request from the branch itself, so the skill posts to the right place without being told where it is. Both of its modes now build one queue from every source, so passing the URL is no longer destructive; name the form anyway, because a step that leaves it to inference is how that happened.

   **Re-tick `review` as you start working the findings, naming the work rather than the workflow.** `review=in-flight:working N confirmed findings` — because the swarm's handle is now a workflow the `Stop` hook can see has finished, and an item still advertising it reads as an obligation whose waker is gone. That is exactly what the hook is built to hold on, so leaving the handle there earns a hold on a run that is doing the right thing. The handle was the truth while the swarm ran and stops being the truth the moment it reports; one tick in the same batch as the `fix-feedback` invocation keeps the page honest and the gate quiet.
2. **Pipeline failed, no open threads** → Step 7.
3. **Approved and green, with every review this run commissioned already reported in full** → Step 8. Approved and green while the Step 5b swarm is still in flight is **not** this branch — that is branch 5, keep waiting. On a repository with no infrastructure plan this distinction costs one wait; on one with a plan, Step 8's gate depends on it. After a size skip (below) no approval is coming: every confirmed finding of the swarm that replaced the reviewer fixed or answered, and every other check green, is this branch.
4. **Approved, pipeline still running** → keep waiting.
5. **No verdict yet** → keep waiting. Do not babysit jobs unrelated to the review.

**A `MERGE conflicting` line outranks every waiting branch, because nothing is coming.** Branches 2, 4 and 5 all assume something is on its way, and a conflicted request has nothing on its way: where the pipeline runs against a merge commit there are no checks to finish, and where the reviewer runs as a CI job there is no verdict that can ever arrive. So branch 5 waits out the whole window on a permanent condition — which is the defect this line was added for, observed twice. Resolve it instead: merge the base in, or rebase, and push. **If threads are open too, fold both into the same push**, exactly as branch 1 requires and for the same reason — a conflict resolution is a push like any other, and two pushes throw away a CI run. A `MERGE behind` line is the same shape with a smaller cause, the forge wanting an up-to-date branch, and the same answer: merge the base in and push. Neither line ends the watch, so there is nothing to re-arm — it survives both and reports the checks that follow the push.

**Before waiting on a verdict, confirm the reviewer can actually run in *this* repository.** Step 0's values are set per machine, or at most per remote host, so `review_bots` and `review_job` are whatever the user's main repo uses and say nothing about the repo this run is in. Check that the job exists here — look for `review_job` by name in the repository's own CI configuration, and confirm the pipeline running on this MR lists it among its jobs — before branch 5 can ever be correct. A configured reviewer with no such job in the repository produces a verdict that *cannot arrive*, and branch 5 then waits forever on it. The same goes for the forge's own approval verdict: where the repository has no approval rule configured it stays permanently empty, so an empty verdict is not evidence that review is outstanding. When the reviewer cannot run here, say so once and substitute a review you perform yourself, sized to what the change actually contains — then merge on green CI plus that review. Never report a reviewer as silent when it was never installed.

**A reviewer that could not see the change is replaced, never re-run.** This is Step 9's third case with one cause: the change was too large for the reviewer to read. Recognise it from the review body, never from one exact sentence, because the reviewer writes that body fresh each time. The body says it did not assess the change. It cites a diff budget, a diff size or a change too large to review, and it can name the files it did not see. Its review job fails or passes on that head, and a pass there is not a review. Hephaestus also sets the `ai-review: needs-other-review` label, and on GitHub `pr-status` prints it in `labels`. **Read that label on every gather, after the review job finishes on the current head.** Before that, it can belong to the previous head. When it is there, this is the case even with no new review body: a later push that is still too large gets the label again and no second note. When it is not there, the body decides. A review that also raises findings is still feedback, and its threads go through branch 1. Then, once per change request:

- **Trigger that reviewer no more.** Never run `rerun-check`, `rerun-workflow` or `request-review` for it, never re-run `review_job`, and never remove the reviewer's own labels. Each of these buys the same skip again. A push still starts the job where the repository runs it on every push; read the skip it reports as this same case.
- **Replace it with one `review-code` swarm at `--scale 2`**, plus `--provider <list>` when `--review` named one. `workflow.js` raises that to 3 when the size of the change calls for it. This is the user's standing instruction for this case, and it buys one swarm per change request. Launch it with the `Skill` tool in this turn, without offering it. Launch nothing when Step 5b already launched a swarm on this run, because that swarm is the replacement. Launch nothing when `--review false` came from the invocation or an amendment; review the change yourself, as the paragraph above requires. Rule 18 still queues it behind any swarm in flight. Where the checklist has no `review` item, add one, then tick it `in-flight` with the swarm's handle, as Step 5 does.
- **Work its confirmed findings through branch 1**, exactly as for a Step 5b swarm.
- **Its verdict stops gating the merge.** The pass is every confirmed finding fixed or answered on its thread, with every other check green. Branch 3, Step 8 and Step 9 read it that way. Its failed review job is not a CI failure (Step 7). Step 9 dismisses any blocking verdict it leaves, with no rung of the ladder. `require_human_approval` is unchanged (Rule 3). Where the forge itself requires the review job and refuses the merge, escalate per Step 11.

```bash
~/.claude/scripts/run-checklist.py add <items>.json review 'Review the diff with the swarm' --skill review-code --publish
```

Record the skip, the swarm that replaced it and the waived verdict as one decision-ledger line.

**Confirm the watcher is still alive before yielding on any of branches 1, 2, 4 or 5 — and re-arm it if it is not.** The watcher ends only on the merge, a close, its poll budget, three failed polls or the 30-minute expiry that Step 5 re-arms, so after a push it is normally still running and there is nothing to do; this is a backstop rather than the mechanism, and it costs one glance at the monitor. If the monitor has stopped, arm a fresh one exactly as Step 5 says, `--checklist` included.

Two facts that look like failures and are not:
- **A push re-triggers the review.** That is the loop working. **Whether it also revokes the approval is the repository's own setting and never a given** — where the default branch carries no stale-review rule the approval is never withdrawn, so it survives the push and sits there reading as consent for a tree no reviewer has seen. Measured on this repo: the default branch is unprotected, so there is no dismissal rule to be switched on, and that is the ordinary state of a personal repository rather than a misconfiguration to correct. So a surviving approval is not evidence of a fresh one. What the push does produce is a new run of the review job, and that is the thing to read — Step 9's *Re-read the verdict here, as late as possible*, in `~/.claude/skills/autopilot/merge.md`, has the fields and which of them answers which question.
- **Replies alone do not trigger a fresh review.** If a round produced only replies and no commits, there is nothing to push and therefore no new pipeline. Re-run the `review_job` to request a new verdict, except after a size skip, where it buys the same skip again. Assigning the bot as a reviewer in the forge UI does nothing when the review runs as a CI job. If `review_job` is empty, say so and wait for a human instead.

**Cap the loop at `--max-rounds` rounds with the same thread** — the value Step 0 resolved, which an amendment may have moved since. Ping-ponging with a bot past that point is a sign the disagreement is real; escalate per Step 11 rather than continuing.

## Step 7: CI Failures

Read the actual log before classifying. Do not blind-retry — this is where autonomous runs do the most damage, by retrying a real failure until it looks flaky.

| Class | Evidence | Action |
|---|---|---|
| **Real failure** | The error traces to code this branch changed; reproducible locally | Have the implementer fix the cause, fold into the next push |
| **Infrastructure flake** | Runner system failure, network or DNS error, image pull failure, 5xx from a dependency, timeout in a step unrelated to the change | Retry the job, keep watching |
| **Flaky by design** | Fails intermittently regardless of this change; same job red on recent default-branch pipelines; passed on retry with no code change | Retry to unblock, record it for the user in the final report, and carry on |

Check whether the same job is failing on recent **default-branch** pipelines before calling anything flaky — scoping that query to this branch biases every answer toward "flaky".

**A job that fails the same way twice is not a flake.** Reclassify it as a real failure and fix it.

**A review job that failed on a size skip is not in this table.** Step 6 owns it: never retry it, never try to fix it, and leave it out of what green means for this change request.

Job ids are per-pipeline: after any push, re-resolve the pipeline and its jobs before retrying or fetching a log.

### Code fixes go to the implementer

This session runs on Sonnet, so it writes no code itself. Every code fix goes to the fix skill's implementer agent with `SendMessage`, loaded with `ToolSearch` (`select:SendMessage`), at the agent ID in `run.implementer` of the items file, never to a name: Step 7's real failures, a conflict that needs a code decision, and the fixes `fix-feedback` makes in Step 6. Only when there is no ID, or a send to it returns `"success":false`, spawn a fresh one and record its ID as `fix-feedback` Step 7 describes, with the plan page URL, the diff and the message that you could not send. Read `git diff` when it returns. The commit, the push, every forge call and the re-auth gate stay here. When this skill already runs inside a subagent, or the `Agent` tool is unavailable, make the fix inline and say so in one line.

## Next

Branches 1 and 2 go back to the watcher, Step 5 in `~/.claude/skills/autopilot/watch.md`. Branch 3 opens `~/.claude/skills/autopilot/apply.md` for Step 8. Branches 4 and 5 keep waiting.
