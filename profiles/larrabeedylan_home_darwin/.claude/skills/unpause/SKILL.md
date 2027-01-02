---
name: unpause
description: Bring back a run that /pause suspended — re-verify the world, restore swarms from cache, re-arm watchers, and carry on from where it stopped. Use when the user says unpause, resume the run, pick the run back up, carry on with that ticket, my quota reset, start it back up, or invokes /unpause. Also fires automatically when the session-quota watcher armed by /pause wakes the session.
---

# Unpause — Bring a Paused Run Back

Pick up a run that `/pause` suspended. The state file says what it was doing; **the world says what is true now**, and those are not the same thing after a few hours.

The history behind its rules is in Demeter's `docs/rationale/other-skills.md`; read it before changing a rule here.

**The governing rule: re-verify the world, never replay intentions.** While the run was paused the change request may have merged, the pipeline may have finished, the reviewer may have commented, somebody may have pushed, the branch may have been deleted and the worktree removed. Every recorded value is an *input to a diff*, never a substitute for looking. A resumed run that acts on what it remembers is confidently acting on a world that moved.

**Parameter:** `$ARGUMENTS` — optional.

| Argument | Effect |
|---|---|
| *(none)* | Find the paused run for the current repository, else one saved with the repository `none`. Outside every repository, look at them all. If several, list them and ask. |
| A branch or repo name | Use that run's state file. If several, list them and ask. |
| A path to a state file | Use it directly. |

## Step 1: Load, and Check It Is Still Real

State files live in `~/.claude/pause-state/`. Read the one that matches, then **before anything else, check the run still exists**:

- Is the branch still on the remote? Is the recorded HEAD still reachable?
- Has the change request already merged, or been closed?
- Does the recorded worktree path still exist?

**On the `no-code.md` path, a missing branch, change request or worktree is by design**: use the recorded repo root. **A run saved with the repository `none` has no root and no HEAD either**: resume it from any folder, and never call it superseded for that.

**When the shell stands outside the recorded repo root, `cd` there first, in a command of its own**: the worktree cannot be entered from elsewhere.

**If the run was superseded — merged by someone else, branch deleted, HEAD unreachable — do not act on it.** Say what happened, archive the state file rather than deleting it, and stop.
<!-- profile-only: home -->

**A superseded run can still hold the merge mutex.** Where the state file says that the run kept it after an apply, settle that before you archive the file, from the recorded repo root:

- **The change request merged**: run `merge-claim.sh release`, then write the queue page.
- **It was closed without a merge**: do the same. Then report each applied directory as infrastructure that no merged code describes, and ask whether to keep it or to undo it.
- **It is still open**: release nothing. Report that it holds the mutex, and ask what to do with the change.
<!-- end profile-only -->

**If the file records `--ping off` and this session is not the one it records, silence this session now**, before any step below can ask a question:

```bash
~/.claude/hooks/notify.py --silence
```

A resumed session starts unsilenced, so until this runs its questions and permission prompts still reach the phone. The recorded session was silenced at the run's Step 0 and needs nothing.

If the file is older than a few days, say so and confirm before continuing.

## Step 2: Get Into the Right Place

**Enter the recorded worktree, if any, before doing anything else**, with `EnterWorktree` on the recorded path.

The wake may land while the session's working directory is somewhere else entirely, and **subagents inherit the session's working directory** — so a swarm launched from the wrong place reviews the wrong repository and looks entirely plausible doing it. If the worktree is gone, say so and ask; do not re-create it silently, because its uncommitted state is not reproducible.

**Then load the rules of the skill the run is in, before you open any of its step files.** When the state file records a step of `autopilot`, `fix-linear` or `fix-freeform`, invoke that one skill with the `Skill` tool and no arguments. Do this in the recorded session too, because a summary can drop a skill whole. For any other recorded skill, such as a swarm, load nothing here, because the call would start it again. The loaded skill's main file holds the whole-run rules and the step table; a step file holds neither. **The call loads the rules and starts nothing**: take none of its ways in, restart no finished step, and ask for no ticket or problem statement.

## Step 3: If This Wake Was an Interruption

The watcher can fire while the user is mid-conversation about something completely unrelated. The wake is an event, not a user turn, and it is not permission.

- Say in one line that the paused run's window has reset.
- **Do read-only re-verification freely** — it is cheap and it is what Step 4 needs anyway.
- **Do not take an irreversible action on an interleaved wake without announcing it first.** No push, no merge, no apply, no comment. The user is in the middle of something else and a merge arriving unannounced is indistinguishable from a bug.

If several runs were paused, several pollers may fire at once. Handle them one at a time and say which you are on.

## Step 4: Check There Is Budget To Resume Into

Read every provider the state file records, with one command:

```bash
~/.claude/scripts/quota.py read <claude, or claude,codex>
```

A state file that names no provider means `claude`, plus `codex` when one of its swarms is a `wf_codex-…` run. The decision line says whether there is budget. Never call a usage endpoint yourself.

**A reset window is necessary, not sufficient.** Check all of it:

- The **window** meter the pause recorded — the one whose `group` is `session` or `weekly` — which is the one that reset. The percentage is quota **used**. **Read it by `group` rather than by the id `session`**: this account's cache exposes no `session` meter at all, so a resume keyed on that id has nothing to confirm a reset against and the two halves of the pause disagree about which window mattered. Where the pause recorded no window meter, there was no return to arm and nothing reset — this wake is a hand-invoked `/unpause`, so say so and judge the budget on what the reading does carry.
- `weekly`, of each provider — **re-read it now, not at pause time**, whether or not it was the window that reset. It may have been at 70% when the watcher was armed and 99% by the time it fired, spent by other sessions. Resuming into a dead weekly quota buys one round and a second pause.
- `scoped:<Model>` — a session at 40% with a model-scoped meter at 100% fails every agent while the headline number looks healthy.
- `spend` — same reasoning.

If headroom is thin, **downgrade rather than refusing**: do the cheap, high-value parts — the forge-state diff, the merge gate, a pending apply confirmation where the flag allows one — and leave the expensive swarm restoration for later. Say which parts you are deferring and why. If there is no useful headroom at all, re-pause and ping; do not start work that will die halfway.

## Step 5: Diff the World Against the File

Produce one short block. **With the repository `none`, read only the infrastructure and the run checklist**: every other line needs a repository.

- **Pipeline**: recorded state → actual state now.
- **Threads**: which are new since the pause, which you had already replied to, which carry a fix that was committed but never pushed. The recorded author class matters here: a finding this run posted and never fixed is not new reviewer feedback, and treating it as such duplicates both the comment and the fix.
- **Approvals**: who has approved now, and their class. Re-read them regardless of what was recorded.
- **Git**: HEAD then → HEAD now. Whether the tree is still dirty in the same way. Do this for every repository the file records, each with `git -C <path>` and fetched first, because a member in another repository moves on its own.
- **Infrastructure**: for every planned directory, whether an apply note that counts is now present, by *Running the apply* in `~/.claude/skills/autopilot/apply.md`. A note from before the last push does not.

<!-- profile-only: home -->
- **The merge queue**: where the state file records that this run was in it, read the queue with `merge-claim.sh queue` rather than assuming. Where the pause released this run's entry, it is **not** in the queue now and has to re-join at the back — Step 7 owns that. **Where the state file says that the run kept the mutex after an apply, the queue must still mark this change request as the holder, with the recorded `epoch`.** When it does not, or when the file says that the run lost the mutex, stop and report what holds the mutex instead, because another run can have applied over this one. Report who holds the mutex, if anyone, because that is what the run will be waiting behind. Read the queue page the run checklist records as `queue_page` only for the link; the queue itself is the answer, and the page is only as fresh as its last writer.
<!-- end profile-only -->
- **The base check is void, whatever it recorded.** A `basecheck=done` taken before the pause says nothing about now: commits can have landed on the base while the run was parked. Re-run it per *Account for what landed on the base* in `~/.claude/skills/autopilot/merge.md` — never carry the recorded answer through, which is how a resumed run merges onto a tree no pipeline evaluated.
<!-- profile-only: home -->
- **And the recorded answer was taken under a mutex this run released**, so its staleness was never only a question of elapsed time. Re-run the check under the mutex, in the order *Serialize the merge* gives in `~/.claude/skills/autopilot/merge-queue.md`: join the queue, take the mutex, then account for what landed. A run that kept the mutex after an apply re-runs the check too, because a person can still merge by hand.
<!-- end profile-only -->

- **The run checklist**: read the page back before touching it. Its items are the run's record of what it still owes, and the file's copy is only the pause-time snapshot.

Then say what changed in plain terms before acting on any of it.

### Read the checklist before the first update

**Read it, do not re-publish it.** On a machine using the **Artifact** tool, a publish to an artifact the conversation has not read or published is **refused** — and a fresh session after `/unpause` is exactly that case, every time. So `action: "read"` on the recorded url comes first, and the page's embedded items are what the resumed run works from. On a self-hosted store the read is cheaper still: `run-checklist.py items` on the fetched page.

Then make every write an update against the recorded hash or url. The link is already in the change request description and the user may still have it open, so a resumed run that publishes afresh has silently orphaned the page they are watching.

If the page is unreachable, fall back to the items in the state file, say in one line that the published checklist is stale, and carry on. The run is not contingent on the page; the user's reading of it is.

**Then put the implementer's recorded agent ID back on the items file**, before Step 6 restores a swarm and before Step 7 re-arms a watcher or handles a condition that is already met. Each of those can need the implementer, and the published page leaves the ID blank: `~/.claude/scripts/run-checklist.py tick <items>.json plan=<its present state> --run implementer=<agent ID>`. With no recorded ID, there is nothing to put back.

## Step 6: Restore the Swarms

Delegate to the **`workflow-resume`** skill rather than driving the Workflow tool yourself — it owns the cache mechanics and the resume-versus-harvest judgment.

What this skill is responsible for handing it:

- **The whole chain of run ids for each logical swarm, oldest first.** A resumed run journals only its own live agents, so resuming off the newest id alone discards the first generation's work. The chain gets merged into one cache; the generations are cumulative.
- **Both ids, kept separate**: the original run id, which is what `show`, `args` and `harvest` can resolve, and the merged id, which is what `resumeFromRunId` takes. A merged id has no manifest, so the cheap harvest path disappears if the original is lost.
- **Whether HEAD moved**, from Step 5.

**A Codex review is restored the same way.** Hand over its `wf_codex-…` id. It has one id for its whole life, so there is no chain to merge. The resume reads the change from git again. It keeps every finished reviewer when neither the code nor its base moved, and otherwise runs all of them, so both cases below hold for it with no check of yours. **Never report from the `result.json` a pause left behind**: the code can have moved since. A review that had finished and was never reported is handed over too: where nothing moved, the resume starts no reviewer and writes the same result again.

### HEAD unchanged — the ordinary case

Nothing happened while you were paused, so the diff is byte-identical and the cache is fully valid. Every finished agent replays for free and only the agents that never ran are launched.

### HEAD moved — the cache is void

A swarm's cache is keyed on each agent's whole prompt, and the diff is embedded in that prompt, so a single changed line changes every agent's key. There is no per-file partial reuse to exploit; the granularity does not exist.

**Re-run the swarm in full against the current diff.** Two reasons it is not a choice: a partial review is not a review, and the cached findings describe code that no longer exists — reusing them produces a confidently-worded review of lines that are gone. Say that the cache was void, why, and what the re-run costs. **Never stop at a harvested partial and present it as the finished review.**

Before spending anything, verify the cache is actually reachable: pass `--session` explicitly to `workflow-runs.py` rather than relying on the environment, and confirm `journalExists` is true. A worktree's project directory is unified into the main checkout's by a hook that leaves aliases behind, so a link can resolve to an alias the harness does not follow, and the resume then finds nothing after you have already paid. If the session directory does not exist yet in a fresh session, create it before linking.

Recompute the resumable prefix; do not trust any figure the state file carries.

## Step 7: Re-arm and Re-spawn

- **Watchers**: re-arm from the recorded re-arm instructions, recomputing the condition. The thing each was waiting for may already have happened, in which case handle it instead of watching for it. **Re-arm one watcher per recorded line**, each with its own forge slug, `--stage` and `--repo`, because a sequence spanning several repositories watches each member in its own repository.
- **The implementer**: send its next message to the agent ID that Step 5 put back, never to a name. With no recorded ID, or when that send returns `"success":false`, spawn a fresh one from its recorded prompt, with the `plan_page` URL, the current diff and the message that you could not send, and record the new ID.
- **Other free-standing subagents**: re-spawn from their recorded prompts.
- **Flags**: take them from the file as values. Do not re-read machine defaults — that silently reverts an amendment the user made mid-run.
<!-- profile-only: home -->
- **The merge queue**: where the pause released it and the run is still going to merge, re-join with `merge-claim.sh enqueue` — and **only once the run is ready to merge again**, which after a pause mid-review it is not. Re-joining puts it at the back, which is correct: a run that was parked has no claim on the place it held, and keeping that place is how a paused change request blocks every ready one. Tick the `claim` item with the new position. Then write the page with `~/.claude/tools/merge-queue/queue.py publish <owner/repo>`, so the new place is visible rather than the one the pause left behind. **A run that kept the mutex after an apply re-joins nothing**: it still holds its place, and `claim` stays `done`.
<!-- end profile-only -->

## Step 8: Carry On

When Step 2 loaded a skill, first open the file that its table gives for the step you resume in. A fix skill's close-out has no file of its own, so read that step in the fix skill's `SKILL.md`. Resume at the recorded `next_action`, with the Step 5 diff overriding it wherever the two disagree. **Where the run checklist names a next item, that wins over `next_action`**: the page was written at every step boundary and the state file only at the pause.

**The recorded authority still stands.** A `--merge true` from before the pause still authorises the merge — the user chose that deliberately, and an unattended run that stops to re-ask has failed at being unattended. A recorded `--approve-plan true` still approves a plan that was not approved before the pause, by the fix skill's own approval command, and any open question in that plan is still asked first. What does not carry over is the *evidence*: re-read the approvals, re-read the pipeline, and re-read the apply markers, then apply the ordinary gates to what you find. `require_human_approval` is unchanged by a pause, and so is every other gate.

Three things a resumed run must not do twice:

- **Re-post an infrastructure apply comment.** It is posted once after the last push. Re-read the markers per directory first, by *Running the apply* in `apply.md`; a directory with an apply note that counts is done, and re-posting triggers a second apply. **Re-read `--merge` before any of that.** On `--merge false` the apply is held outright, so there is no comment to re-post and none to post for the first time — idempotency is the wrong guard here, because a run paused before it reached the gate has no marker anywhere and every per-directory check passes. Confirm the flag, then the markers.
- **Re-publish the diagram, or mint a second decision fold.** The file records whether each already happened. A second apply is the expensive version of this mistake. The decision fold is the safe one: a refresh finds the existing `<details>` by its summary and replaces it, so a resumed run that writes the record again updates it rather than duplicating it — which is what makes carrying on with the ledger from the state file the right move rather than a risk.
- **Mint a second run checklist.** The page is updated in place against the recorded identity, and the description already carries its link. Re-publishing mints a second link and freezes the one the user is holding, which is the worst of these because nothing reports it.

The decision ledger continues from the text in the state file.

## Step 9: Clean Up and Say So

Archive the state file once the run is genuinely back under way — not before, because a resume that dies halfway should still be resumable. Then ping at level `progress`: the run is back, what it is doing, and whether anything is needed, with the run checklist URL in the body. Send it after Step 8's first checklist update, which records the page on this session. **In a session other than the one the file records**, pass the recorded `--ping` value as `--info` or `--warn`: that ping arms this session at the run's threshold, and a ping that sets the threshold always sends. In the recorded session pass none; at `warn` the ping is then not sent, and the page says the run is back. **A recorded `--ping off` sends no ping**, and you never pass `off` to the `ping` skill, whose Step 0 reads it as a disarm. Step 1 already silenced a session other than the recorded one.

