# autopilot: a flag arriving late

The four rules below govern every row of the table. After the amendment, go back to the step the run is in.

### Amending a run in flight

`/autopilot <flags>` during a fix run is an **amendment to that run**. It is not a new run, not a restart, and not a question to put back to the user — they have told you something, and the only thing owed back is one line saying what changed and what it caused to happen now.

Four rules govern every amendment:

- **Only the flags they named change.** Every other flag keeps its **current run value**, not the machine default. This is the one thing an amendment gets wrong most easily: re-reading `skill-env.sh` and starting from its values would silently revert an earlier amendment, which is worse than ignoring the new one.
- **An amendment never re-does a completed step for its own sake.** It changes what happens from here, plus the specific catch-up each flag names below.
- **Record the new value next to the run state**, the same way Step 0 did. `--merge` in particular is read hours later, at Step 9.
- **Send the run's first ping if no fix-skill Step 0 sent it** (Step 0d), in an armed session too. An amendment is often the first moment the run became unattended, so it is often the first moment that ping is owed.

**Refuse a late `--branch default` once a feature branch exists**, in one line: escalation is one-way within a run.

| Flag | Arriving late | What to do |
|---|---|---|
| `--merge true` | any time before the merge | The common case: the user has got their go-ahead. Re-check the Step 9 gates and merge as soon as they pass. If the run has already parked at "ready", resume it — do not wait for anything else. **On an infrastructure change, re-enter Step 8 and apply before merging**: a held run never posted the apply comment, so merging straight from here merges a plan that was never applied — the same failure Step 9 refuses to arm auto-merge for. |
| `--merge false` | before the merge | Hold. Do not arm auto-merge, and **disarm one that is already armed** — an armed auto-merge fires on green and will beat this instruction. Where the repository cannot arm auto-merge at all there is nothing to cancel and the run was going to merge directly (Step 9), so holding is simply not making that call. **On an infrastructure change it also holds the apply** — if the apply comment is not yet posted, do not post it, and if the apply has already run, say plainly what is applied and do not try to unwind it. After the merge has landed, say plainly that it is already merged and do not revert it. |
| `--autopilot false` | any time | Stop the automation where it stands and report. Leave the branch, the merge request and the threads exactly as they are — **never delete a pushed branch or close a merge request** to honour this. It means *stop driving*, not *undo*. |
| `--max-rounds N` | any time | Applies to rounds from here. A run already past the new cap escalates at the next round rather than retroactively. |
| `--diagram true` | any time | Generate and attach it now if the code has settled, otherwise at Step 8b as usual. If the merge request is already merged, publish it anyway and put the link in the ticket and the report — a diagram is still worth having after the fact, and `changes-diagram` Step 2 documents the base to use once the branch is gone. |
| `--diagram false` | any time | Skip the Step 8b attach. Never delete one already attached. |
| `--review true`, or a provider (`codex`, `[codex]`, `claude`, `[codex, claude]`) | before the merge | Run the swarm now against what is pushed (Step 5b), with `--provider <list>` when one is named, and feed its confirmed findings through `fix-feedback` as a fresh round. This is the amendment most likely to arrive with `--merge false` beside it, and the pair means *hold on, let me see it reviewed first*. |
| `--review false` | before the merge | Stop starting new swarm rounds. Never discard findings already posted to the merge request — they are the reviewer's now. |
| `--quick-description false` | after the description exists | The user wants the thorough version. Re-run `changes-description` with no flag — the full panel, which yields the turn until it reports — and replace the description on the merge request, then put back the requirements block of a `--spec` run, straight after the new text, and **re-append the decision fold**. The replacement drops both. |
| `--quick-description true` | after the description exists | A no-op. Nobody wants a hand-written rewrite of text a panel already produced; say so in one line. |
| `--branch new` | before the push | This is the fix skill's own escalation path and it is always available: cut the branch, move the commits, if any, and the saved `--spec` file (its "escalating after work has already started" step in `~/.claude/skills/fix-freeform/branch.md`, or Step 2b in `~/.claude/skills/fix-linear/branch.md`), and carry on. |
| `--branch default` | once a feature branch exists | Refuse, in one line. Escalation is one-way within a run, and the commits live on a branch created for a reason. |
| `--ping info\|warn` | any time | Send one `progress` ping now with `--info` or `--warn`, saying what the run is doing: a ping that sets the threshold always sends, changes this session's stored threshold, and carries the tracked checklist URL. Record the new value with the other flags, so a pause carries it. |
| `--ping off` | any time | Run `~/.claude/hooks/notify.py --silence` and send nothing: the session stops reaching the phone, questions included. Record `off` with the other flags, so a pause carries it. A later `--ping info` or `--ping warn` sends its own ping and turns the session back on. |
| `--spec true` | before the plan is approved | Run the question round now, by the planning step in the fix skill's `plan.md`, and send the answers to the implementer, which returns the plan with `requirements`. A plan already published is revised on its own page, and the approval is asked again. |
| `--spec true` | after the plan is approved | Say in one line that it is too late, and change nothing: requirements written now would only describe the code already written. |
| `--spec false` | before the plan is approved | Ask no further question. The answers already given still count, the implementer settles the rest and lists each in `decisions`, and the plan drops `requirements`. |
| `--spec false` | after the plan is approved | A no-op. The requirements are part of what the user approved, so they stay in the description. Say so in one line. |
| `--approve-plan true` | before the plan is approved | Send the change to the implementer first, because it wrote its plan for a user who would read it. It returns the plan with every step that cannot be undone or that costs money in `questions`, apart from the merge and the infrastructure apply. Ask each open question, then approve the finished plan by the planning step in the fix skill's `plan.md`. A plan already published is revised on its own page, and an approval question already open needs no answer. |
| `--approve-plan true` | after the plan is approved | A no-op. Say so in one line. |
| `--approve-plan false` | before the plan is approved | The plan gets its approval question. |
| `--approve-plan false` | after the plan is approved | Too late for this plan. Say so in one line, with the plan's link when `run.plan_page` holds one, and carry on. The plan stays approved in advance, so the flag checkpoint still publishes its page when it has none. A change the user then asks for is a revision, and that revision gets the approval question. When the user approves it, tick `'plan=done:approved by the user'`, because a plain `plan=done` keeps the old note. |
| `--autopilot true` | on a run that had it off | Engage from Step 2: commit if needed, push, and carry on as normal. **Check the notifications first** (Step 0d), unless the run is at `--ping off` — a fix run sent the run's first ping at its own Step 0 whatever `--autopilot` said, so on that route this is a confirmation; on work that was never a fix-skill run nothing has sent it, so send it with the run's threshold, in an armed session too. |
