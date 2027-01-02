---
name: pause
description: Suspend a complex run — swarms, watchers, subagents and all — so it can be brought back later by /unpause without losing work or repeating it. Use when the user says pause, pause here, I'm running out of tokens, I'm nearly out of quota, stop for now and pick it up later, suspend this, park this, wrap up gracefully, or invokes /pause. Also used by autopilot when it judges its own quota window is nearly gone.
---

# Pause — Suspend a Run So It Can Come Back

Park a complex run at a safe point and write down enough that a **different session, hours later, with no transcript**, can pick it up. The companion skill is `/unpause`.

The history behind its rules is in Demeter's `docs/rationale/other-skills.md`; read it before changing a rule here.

**The state file has to stand alone.** That is the whole design constraint. By the time anyone resumes, the context may have been compacted or the session closed, so anything that exists only in the conversation is lost. If a fact matters to finishing the work, it goes in the file as text — not as a path to somewhere else, and not as a hint to be reconstructed.

**Pause must be affordable at the moment it is needed.** The usual reason to pause is a nearly-empty quota window, so a pause that composes twelve sections of fresh prose will not finish, and a truncated state file is worse than no pause at all — it reads as resumable and is not. The run therefore **maintains its state continuously** (see *Keeping the journal*), and this skill's job is mostly to flush, stop things cleanly, and write one file.

## Step 1: Is This a Safe Point?

Pause is a **step-boundary** operation. Check where the run is before writing anything.

### Park freely

- After a commit, after a push.
- While parked on a watcher with nothing running.
- Between review rounds.
- Before a swarm launches.

A run parked on a watcher is consuming nothing. **It does not need to pause at all** — pausing is about active work, not wall-clock. Say so and stop rather than performing a pause that buys nothing.

### Never park — finish or unwind first

| State | Why |
|---|---|
| **Mid-file-edit, mid-multi-file refactor** | A half-applied refactor does not survive a handoff. Finish the edit or revert it. |
| **Mid-merge or mid-rebase with conflicts** | The index is in a state only this session understands. |
| **Auto-merge armed, merge not landed** | It fires on green while you are paused. The run would merge unattended with nobody verifying the deploy. **Disarm it**, then pause. |
| **An unanswered `AskUserQuestion` is dangling** | The question lives only in the transcript. A paused session swallows the answer the user is about to give — and `autopilot` now asks mid-run on purpose, answerable from the user's phone, so the answer may already be on its way. Get the answer first. |
| **Merged, deploy not yet verified** | Do not park here. Finish the verification, or take its "merged, unverified" terminal state: say what landed, that nobody confirmed it came up, and name the check a human should run. Parking silently after a merge is the failure where a ping saying "paused" reads as "nothing is wrong" while production may be broken. |
| **Mid-`fix-feedback` posting** | Its posting step comments every finding *before* fixing any of them. Pausing between leaves threads you authored and never addressed. Let the posting finish. |

### Park, but flag the hazard

Two infrastructure states cannot be pushed through or unwound, and a long apply can outlast a whole quota window on its own. Pausing is allowed; **recording the hazard is not optional.**

- **An apply is running, or a plan is posted and the run still intends to apply it.** Record every planned directory and which ones have reported their apply marker. `/unpause` must re-read those markers per directory *before* it considers re-posting the apply comment — the apply comment is posted once after the last push, and a resumed run that re-posts it has triggered a second apply. **A plan left unapplied because `--merge false` held it is not this hazard** — it is the run working as asked, so record it as the state it is rather than letting it bury a real one.
- **The apply succeeded but the merge has not happened.** Infrastructure now exists that no merged code uses. Say that in the state file and in the ping; it is the state most worth shortening.

### Pausing during implementation is different

If the run is still implementing — interrogating the request, planning, or mid-edit — the plan and the gate answers live in the transcript and this file cannot reconstruct them. **Do not park-and-auto-resume there. Stop and ping instead**, so the user comes back to a live session that still has its context. Say plainly that the work is unfinished and not auto-resumable.

## Step 2: Stop Things, In This Order

Order matters: stop what spends tokens before writing the file, because writing it costs tokens too.

1. **Stop every armed watcher.** Recording them is not enough — an armed `Monitor` will wake the paused session at its next event or its expiry, spend the window you are protecting, and hand control to a step that starts work. Use `TaskStop` on each, and record **what to re-arm and why**, not merely that one existed. **Record one re-arm line per watcher, and make it the whole command**: the forge `owner/name` and number, `--stage <id>`, `--repo <path>` and `--checklist <abs path>`. In a sequence spanning several repositories each member's watcher reads a different repository, so a line that leaves any of these out re-arms a watcher on the wrong one.
2. **Stop in-flight Workflow swarms.** Every agent that already finished is in the run's journal on disk and replays for free later. Only the handful actually in flight is lost. Record, for each logical swarm, in this shape:
   - the **ordered list** of every `wf_` run id it has accumulated, oldest first. A resumed run writes only its *live* agents to its own journal, so resuming off the newest id alone throws away the first generation. The chain is what `/unpause` merges.
   - the base and head SHA the swarm was launched against, and the owning skill's script hash. A swarm's cache is keyed on each agent's whole prompt, and the diff is embedded in that prompt — so if the branch moved, the cache is void and `/unpause` needs to know that without discovering it by spending a fleet.
   - **A Codex review is recorded by its run id alone.** `TaskStop` it like the others. It keeps one id, `wf_codex-…`, however often it is continued, so there is no chain. Its run directory, `~/.claude/review-runs/<run id>`, already holds its arguments and every reviewer that finished.
   - **Do not record `cleanPrefix`.** It stops at the first gap in launch order, so a 26-agent run missing agent 3 reports `2` while 23 results sit cached. `/unpause` recomputes it.
3. **Stop free-standing subagents** and record their exact prompts, because a prompt is the only way back to an agent that can no longer be reached. **Record the implementer's agent ID too**, from `run.implementer` in the items file: a message to that ID can bring it back with its context, and the published page leaves the ID blank. **Workflow agents are excluded from this**: their prompts are reproduced from the script plus the journal, and writing 26 of them means writing the diff 26 times at the moment you have least budget.
4. **Flush the decision ledger into the state file as text.** The ledger lives in the session scratchpad, which is session-scoped and reaped by the OS — a path to it is worthless after a reboot or from a fresh session. Inline the content. **A resumed run with an empty ledger and a published fold is the case this prevents**: a refresh replaces the fold rather than appending beside it, so the text being lost here is the difference between a record a reviewer can read and one the resume would have had to leave alone.
5. **Flush the run checklist the same way**, and for the same reason: its items file is in the scratchpad too. Inline the items, and record the page's **url and its update hash** beside them. The hash is what lets the resumed run write to the page the user is already holding; without it there is no way back to that link, and the resume publishes a second one. Mark the item the pause interrupted `in-flight`, with the pause itself as what it is waiting on, and write the page one last time before the final state write — a checklist left reading as mid-flight is how a paused run looks like a hung one.
<!-- profile-only: home -->


**Release the merge queue before the state write, if this run is in it and no infrastructure apply has run.** A run with no repository is in no queue, so skip this. It belongs between stopping the watchers and writing the file, for the same reason the order above gives: it spends tokens and the file must record what it did. A paused run is not about to merge, and its queue entry would hold up every change request behind it — the change request stays **open**, which is the one holder state no prune can clear on a signal rather than a guess, so nothing else would free it until the three-hour TTL expired. `merge-claim.sh release` drops the mutex if this run holds it and drops this run's entry, and releasing twice is safe, so before an apply call it whether or not you are sure that this run is queued. Then write the queue page once with `~/.claude/tools/merge-queue/queue.py publish <owner/repo>`: nothing else will, and at a depth of one the page would show this run queued for as long as the pause lasted. Record in the state file that the run **was** in the queue, because `/unpause` has to re-join rather than assume it still holds a place. **A sequence spanning several repositories has a queue per repository**: release each member that is queued, running `merge-claim.sh` from that stage's `path` against that repository's remote, and record which members were queued. **Where `merge_claim_label` is empty there is nothing to release** — that forge serializes merges itself.

**After an apply, keep the mutex and the queue entry**, by *Leaving the merge gate* in `~/.claude/skills/autopilot/merge-queue.md`. An apply that is still running counts, and so does a failed one. In a sequence, judge each member by its own apply. **Read `merge-claim.sh queue` first**, and record what it shows:

- **The marked holder is this run's entry**, with the `epoch` in the `claim` note: record in the state file that the run **kept** the mutex, and that `epoch`. Say in the ping that the run holds it, because every other merge in this repository waits behind it.
- **`claim` is not `done`, and no row of this change request is `holding`**: the run never took the mutex. Release its place and record that, as before an apply.
- **Anything else**: record that the run **lost** the mutex after an apply, and say so in the ping. `/unpause` then stops and reports. Release nothing: an entry with another `epoch` belongs to another session.
<!-- end profile-only -->

## Step 3: Write the State File

One file, written atomically (write a temp file, then claim the name as below), to:

```
~/.claude/pause-state/<repo>--<branch>.json
```

`<repo>` and `<branch>` are the run's own — `run.repo` and `run.branch` on the checklist — even when the run spans several repositories. `<repo>` is `none` for a run with no repository. The other repositories are recorded inside the file, one record per stage.

Create `~/.claude/pause-state/` if it does not exist. In `<branch>`, write `-` for each `/`.

**Never replace the file of another run.** Two runs with no repository can have the same two names. Write the temp file in the same folder, then claim the name:

```bash
ln ~/.claude/pause-state/<temp file> ~/.claude/pause-state/<repo>--<branch>.json && rm ~/.claude/pause-state/<temp file>
```

Exit `1` means that the name is taken. Read that file. It is this run's own when it holds this run's checklist url, or its session id where one of the two has no url: replace it with `mv -f`. Otherwise leave it, put `-2`, or the next free number, before `.json`, and claim that name the same way. Write to the claimed name for the rest of the run.

### What it carries

**Identity and position**
- repo, repo root, **worktree path**, branch, run id, session id, timestamp, reason (`quota` / `manual`), the providers the run was using, and the lines `quota.py read` printed for them at the pause.
- **One record per stage in another repository**: its `slug`, its `path`, its branch, its change request, and its worktree path while that worktree exists. The checklist carries the first four already. Copy them anyway, because the file has to stand alone.
- Skill, the fix skill that handed the run to it, step, the step's file and round — `autopilot from fix-linear, Step 6, round 2 of 3`, `~/.claude/skills/autopilot/review-loop.md`.
- **`next_action`**: the single next thing to do, written as an instruction, not a description. This is the item that earns its place; everything else supports it.
- **`goal`**: what the run is trying to achieve, in the user's terms, plus the ticket id or problem statement.

**Authority**
- The resolved flag values, as values, `--ping` and `--approve-plan` among them. `/unpause` must not re-read machine defaults — that silently reverts a mid-run `/autopilot` amendment.

**Forge state** — recorded as *inputs to a diff*, never as substitutes for looking:
- change request URL and iid, pushed or not, last-seen pipeline state.
- Per thread: id, **author class** (reviewer bot / operational bot / human / self-posted), replied yet, fix committed, fix pushed. A flat list of thread ids cannot tell a finding you posted and never fixed from genuinely new reviewer feedback, and `/unpause` would duplicate both the comment and the fix.
- Approvals: **who** approved and their class, never a bare boolean. `require_human_approval` is the gate autonomy never waives, and "approved: true" recorded when only a bot had approved reads as sufficient five hours later.
- Per CI job: retry count and the classification given. Without it a resumed run blind-retries a failure it already retried, which is the most damaging thing an unattended run can do.

**Work already published** — so `/unpause` does not do it twice:
- `diagram_attached`, `ledger_published`, and the description's pre-append state. Both links are written once and must not be duplicated. The decision fold is the one case a resume cannot get wrong on its own, because a refresh **replaces** the existing fold rather than appending beside it — record `ledger_published` so the resumed run knows the record is already visible to a reviewer, not to stop it writing twice.
- The run checklist: its items, its url, its update hash, and whether the description already carries the link. All four, because they fail differently — losing the items loses what the run owed, and losing the hash loses the only route back to the page the user has open.

**Swarms, subagents, watchers** — as gathered in Step 2.

**Git state**
- **A run with no repository has none.** Record that, and the folder that the shell stands in, in place of the repo root.
- HEAD sha, clean or dirty, and `git status --porcelain` verbatim when dirty — **once per repository the run touches**, read with `git -C <path>` for each stage in another repository. A resume compares every one of them, not only the repository the session stands in. Filter out `.claude/autopilot/**` — older runs left the stack file there untracked, and it is noise in this diff, not a change the user made.

**Stack** — when the run spans several change requests: the ordering, and which members have already merged. Without it, "never arm auto-merge on a change request whose predecessor has not merged" breaks on resume. **Read both from the run checklist's stages and items**, which carry the order, each member's repository and each merge, and which win over `~/.claude/autopilot/<run>/stack.json` wherever the two disagree. Fall back to the stack file only when the page is unreachable.

## Step 4: Arm the Return, If It Should Be Armed

Only for a **`session`-group** window. That one refills in hours, so a return armed against it brings the run back the same day.

**Any other window is the user's call: ping and stop, and say which window it was.** A `weekly`-group window can be days from its reset — measured at six on this plan — so a return armed there is an abandonment with a timer on it rather than a pause, and whether to park work that long belongs to the user. The same goes for a pause taken with **no** window meter in the reading at all, which is the ordinary state on a plan exposing no session window: there is no time to wait for, so there is nothing to arm and the ping is the whole of the hand-over. Under `--ping off` the chat line and the run checklist are. Key this on the meter's `group` rather than on an id, so a plan that renames or adds a window does not leave this step reading a meter that is not there.

**`~/.claude/scripts/quota.py read` already made that decision**, for every provider it was asked about: its `return` line holds a time only when each window at the floor is a `session`-group one, and `none` otherwise. With both providers at the floor the time is the later of the two, so one return covers both. A pause the user asked for can come below the floor, and then there is no `return` line. When its reason is a `session`-group window, use the reset time on that window's own line. Otherwise there is nothing to arm.

Give that time to the script, as a detached background command (`run_in_background: true`):

```bash
~/.claude/scripts/quota.py wait '<the time after return>'
```

A detached command keeps running across turns and re-invokes the session once, when it exits. **Never use a `Monitor` here**: its deadline is capped at 30 minutes, so it would need re-arming roughly ten times across a window, each wake spending the budget this exists to protect. It ends on one of two lines, and each wakes the session:

- `RESET …`: the window has reset. Run `/unpause`.
- `WAIT STOPPED …`: something ended it early, and no return is armed any more. Launch it again with the same time.

Record in the file whether the return is armed and the time it is waiting for.

## Step 5: Ping and Report

Invoke the `ping` skill. Level `paused` when the return is armed, `blocked` when it needs the user. A pause that leaves a Step 1 hazard behind, such as an apply half done or a merge nobody verified, is `blocked` either way. Both levels send at either threshold, so a pause always reaches the phone. Under `--ping off`, send no ping: the run silenced the session at its Step 0, and the run checklist says where the run stopped.

The body says what the run was doing, how far it got, and whether anything is needed. **If a hazard from Step 1 applies — an apply the run abandoned part-way, applied infrastructure with no merge, a merge with no verified deploy — that is the thing the ping leads with.**

Then say in chat, in one line, where the state file is and what `/unpause` will do with it.

## Keeping the journal — what makes this affordable

Pause is cheap only if the state is already on disk. During a long run, append to the state file at every step boundary — it is one small write, the same way the decision ledger is already appended to as decisions happen. Four fields are enough to keep current: **step and round**, **`next_action`**, the **ledger text**, and the **run checklist's items, url and hash**. Everything else is read from the forge or from `git` at pause time, which is affordable; prose is not.

## Important Rules

1. **A truncated state file is worse than none.** Write identity, `next_action` and the ledger first; enrich only if budget remains. Write by temp-file-and-rename so a partial write never replaces a good file.
2. **Never discard or stash the user's uncommitted work** to make the tree tidy for a pause. Record it instead.
