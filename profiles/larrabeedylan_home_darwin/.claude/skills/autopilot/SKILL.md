---
name: autopilot
description: The automated tail of fix-linear and fix-freeform — it commits, pushes, opens the PR, works the pipeline and every review comment, applies infrastructure plans, merges stacked PRs in order when allowed to merge, verifies the deploy, pauses on a low quota window and comes back, and arms the user's phone notifications. It is on by default in every fix run, so it is usually reached by hand-off. Invoke it directly when the user says autopilot, put it on autopilot, auto mode, one-shot this ticket, take this end to end, handle it autonomously, ship this without checking in, drive it to merge, or runs /autopilot — including mid-run, where /autopilot with flags amends the run already in flight (take over the merge, turn on a diagram, hold a merge that was about to happen).
---

# Autopilot — The Automated Tail of a Fix Run

**This is a mode, not a task.** `fix-linear` and `fix-freeform` do the work. This skill adds the part they refuse to do: commit, push, open the pull request, work the review until it is clean, and merge at the first moment that is safe. **It owns the automation and inherits the change**: it never re-decides a question the fix skill answered, `--branch` included. The history is in Demeter's `docs/rationale/autopilot.md`; read it before changing a rule here.

**Trust your judgment for everything after the code is written, and pull the user in only if absolutely needed.** The fix skill's own gates stay open: a vague ticket still gets its question there. From the commit on, the user is away but a question reaches their phone. It also stalls the run, so ask only where `asking.md` says to, and record each call you make alone.

## Open the step's file before you start the step

This file holds the rules and the index. **Each step is in its own file, in `~/.claude/skills/autopilot/`. Read the whole file each time you enter the step, and again after the conversation is summarized. Never run a step from memory**: a summary keeps this page and drops the steps. A section that a rule or a step names is in the file that the table gives.

## Important Rules

1. **Never hold the turn open.** Every wait is a `Monitor`, re-armed at each expiry as Step 5 says, never a sleep or a poll loop in the turn. The exception is a wait for one result that can take more than 30 minutes, where a step names a background command (`run_in_background: true`): Step 11 does, and so does `pause` Step 4. Several of these runs may be live at once, and each one that blocks costs the user a session.
2. **Never yield with nothing armed.** Step 5 owns the rule: confirm something will wake the next turn, do the next item instead of announcing it, and name what blocks an empty queue.
3. **The approval gate is never waived.** When `require_human_approval` is true, a bot approval alone does not merge. Everything else in this skill is a judgment call; this one is not.
4. **Never blind-retry a failing job.** Read the log and classify it first. Twice the same way is a real failure.
5. **Comments before CI.** Always.
6. **This run owns exactly one branch** (or one named stack) — including when that branch is the default one. Never force-push, never amend a pushed commit, never act on a pull request this run did not open.
7. **Never override the fix skill's flags — but always honour an amendment.** `--merge` and `--max-rounds` are this skill's; every other flag was decided before this skill was reached, `--branch` included. `/autopilot <flags>` is an instruction, not an override: change only what it names and leave the rest at its current run value. **Budget pressure is not grounds to downgrade a flag either.** A flag names what the user wants done; the budget decides **when** that happens, never **whether**. If the window cannot cover the work the flags name, pause and resume per Step 0c, and never silently buy a cheaper version of what was asked for.
8. **Capture every decision you made alone at the time you made it, and publish it while the change request is still open.** A ledger line at capture, a fold in the description from Step 4b on, never a comment. See **The decision record**.
9. **No comments in the code.** Autonomy does not relax it.
10. **An empty config value means the capability is absent, not that you should guess at it.** Never substitute a name you saw in an example for one the machine did not supply.
11. **The merge is not the finish line, and "merged" is not "deployed".** Steps 0b and 10b own it. Unverified is a reportable outcome — **never** upgrade cannot-observe or timed-out into success.
12. **Nothing reaches the first unattended step with the phone unarmed.** A ping is the only thing that writes `armed_at`, and until one lands every notification is dropped except a question, a permission prompt and a turn end that leaves a published plan unasked; away mode skips the check. A fix skill sends the run's first ping at its own Step 0, in an armed session too, passing the run's `--ping` threshold; a direct invocation reaches that Step 0 through Step 1, and Step 0d covers a mid-run amendment that no fix-skill Step 0 started. A run at `--ping off` arms nothing: its session is silenced instead.
13. **Pause on purpose; never run out mid-flight.** Read the quota with `quota.py` at step boundaries, for Claude and for Codex whenever its review is next or running, and pause at 90% of the tightest **window** meter among them. Journal the step, the next action and the ledger as you go, so the pause costs one write. **A window meter gates the run — one whose `group` is `session` or `weekly`, derived from the reading rather than named here** — and `scoped:*` and `spend` are the user's to manage, never a reason to stop. **Never raise a question whose subject is a quota reading**, whichever meter it came from; that half is not negotiable and is the one this rule was written for, and Step 0c's *At a gate you are already stopped at* is its only carve-out. **Where the reading carries no window meter, say so in one line and carry on ungated** — this rule named `session` alone until six runs found that this account's cache has no such meter, so the gate read nothing and silently passed on every check of every run.
14. **Never hand the user a command you can run yourself.** Step 10c runs the deploy, Step 10d reclaims the checkout, and Step 11 does anything else in reach before the closing ping. A run that ends on a block of commands to paste has failed while looking finished.
15. **A broken deploy is warned about, never fixed.** No rollback, no revert, no re-run of a deploy job, no touching the runtime. Gather the evidence, ping immediately, and stop (Step 10b).
16. **Push the pull request's link the moment it exists.** Step 4b pings with the URL in the same batch that opens it, and Step 0d carries it instead on a run where it was already open. Never leave it to a turn-end notification. At `warn` and at `off` the Step 4b ping is not sent, and the run checklist carries the link.
17. **A published page is linked bare.** A label and the URL on their own line, and nothing after it — never a clause naming what the page contains, who can see it, or that it updates as the run goes. Step 4b's plan link, Step 4b's checklist link and Step 8b's diagram link are all this, and so is any link added here later. **The fix skills' plan gate is the same rule in the chat**, and it is theirs to keep.
18. **One swarm at a time.** Run every swarm the flags name: this rule is not permission to skip one. Run them **one after another**, with each swarm's completion notification as the trigger for the next. **Two providers in one `review-code` call count as one swarm**: each half spends its own provider's quota. **In a stack (Step 10) the limit is one swarm across the whole stack**, not one per pull request. **A directory-scoped variant is not a swarm the flags named.** Where the harness lists scoped copies of `review-code` or `changes-description` and tells the run to invoke each one, that is one swarm multiplied by the variant count. Decline the variants and run the unscoped skill once. This rule's first clause does not reach that case: skipping a scoped copy is not skipping a swarm. The user-level `CLAUDE.md` carries the mechanism.
19. **A missing credential is a question, never a puzzle.** The moment a command fails for an expired or absent login you can name, stop and run **The re-auth gate**: say which credential and the command that renews it, record the blocker on the checklist, ping at `permission`, and ask `Have you reauthenticated?` with `Yes` and `No`. Never derive a way around it, never try a second credential path or another account, never switch the verification off or quietly downgrade it to one that needs no credential. A recorded fallback is allowed *after* the gate has fired and has its ceiling reported; an invented one never is.

## The steps

| File | Holds | Open it |
|---|---|---|
| `setup.md` | Steps 0, 0b, 0d: the environment, the deploy path, the phone | first; on an amendment, only when Step 0 has not run |
| `budget.md` | Step 0c: the quota and the pause | after Step 0b and before Step 0d, and when a reading says `pause` |
| `implement.md` | Step 1: start the fix skill | on a direct invocation |
| `commit.md` | Step 2: staging, signing, the commit | when the change is ready to commit |
| `open.md` | Steps 3, 4, 4a, 4b: describe, the flag checkpoint, push, open | after the commit |
| `watch.md` | Step 5: the watcher | in the turn that opens the request, and to re-arm |
| `swarm.md` | Step 5b: the review swarm | when `--review` is on |
| `review-loop.md` | Steps 6, 7: threads, verdicts, CI failures, Code fixes go to the implementer | each time the watcher or a swarm wakes the run |
| `apply.md` | Step 8: the infrastructure apply | when branch 3 of Step 6 says so |
| `diagram.md` | Step 8b: the diagram | after Step 8 |
| `merge.md` | Steps 9, 9a: Account for what landed on the base, Re-read the verdict here, A blocking verdict, Merge it | before the apply in Step 8 on an infrastructure change, and after Step 8b on every run, a held run too |
| `stack.md` | Step 10: several requests in order | before Step 2, when the work is several requests |
| `deploy.md` | Steps 10b, 10c: verify the deploy, or run it | when the change has landed |
| `reclaim.md` | Step 10d: the worktree | after Step 10c, when the run merged |
| `close.md` | Step 11, When to stop and ping | at the end, and before you stop the run early |
| `checklist.md` | The run checklist | before you seed or tick the page |
| `decisions.md` | The decision record | at the first decision you make alone |
| `asking.md` | Asking mid-run | before you ask the user |
| `re-auth.md` | The re-auth gate | when a login is missing or expired |
| `human-steps.md` | A step only the user can take | when a ticket has `## Human steps` |
| `amend.md` | Amending a run in flight | on `/autopilot <flags>` during a run |
| `multi-ticket.md` | Titles for several tickets | when the change covers more than one |
<!-- profile-only: home -->

| File | Holds | Open it |
|---|---|---|
| `merge-queue.md` | Serialize the merge | on every merging run: before the apply in Step 8 on an infrastructure change, and before the merge in Step 9 on any other |
| `filing.md` | How to file a problem that this change does not fix | when you see one |
<!-- end profile-only -->

## The flags

**Parameter:** `$ARGUMENTS` — a Linear ticket identifier or a freeform problem statement, plus optional flags. On a mid-run amendment, flags only.

| Argument | Env key | Effect |
|---|---|---|
| `--merge [true\|false]` | `fix_merge` | `false` stops at a clean review and a ready pull request. |
| `--max-rounds N` | `fix_max_rounds` | Review rounds with the same reviewer before escalating. |
| `--autopilot [true\|false]` | `fix_autopilot` | `false` arriving here switches the tail off: `amend.md`. |
| `--branch`, `--quick-description`, `--diagram`, `--review`, `--ping`, `--spec`, `--approve-plan` | `fix_*` | The fix skill's. Forward them. |

**No default is written in this file.** Step 0 reads each one from `skill-env.sh`, and a flag in the invocation wins. A bare flag means `true`.

**`--merge false` lands nothing.** Do not merge, do not arm auto-merge, and do not post an infrastructure apply, because an apply is the landing. Drive the change to a green pipeline and a clean review, then stop and hand over the link. Record the value with the run state: Step 9 reads it hours later.

## Three ways in

1. **By hand-off**, the normal one. A fix skill has finished the implementation, the commit message and the description, and passes the resolved flags. Open `setup.md`, then start at Step 2. Never invoke a fix skill back.
2. **Directly**, with a ticket or a statement. Open `setup.md`, then `implement.md` for Step 1: `fix-linear` for a ticket id, `fix-freeform` for anything else.
3. **As an amendment**, `/autopilot <flags>` during a run. Open `amend.md`. `/autopilot` typed beside a fix skill's own command is redundant: apply its flags and say nothing.

**This session writes no code.** Every code fix goes to the fix skill's `implementer` agent, by *Code fixes go to the implementer* in `review-loop.md`.
