---
name: fix-linear
description: Implement a Linear ticket — read it, plan it against the code, cut a feature branch and worktree, write the change, and, unless autopilot is switched off, push, open the pull request, work the review and merge. Use when the user names a ticket identifier such as ENG-123, says fix this ticket or pick up this issue, or runs /fix-linear; use fix-freeform instead when no ticket exists.
---

# Fix — Linear Ticket Implementation

Implement the changes required by a Linear ticket, and — unless you are told otherwise — take it all the way to a change request that is ready to merge.

## Open the step's file before you start the step

This file holds the whole-run rules, the index, the last step and the flags. **Every other step is in its own file, in `~/.claude/skills/fix-linear/`. Read the whole file each time you enter the step, and again after the conversation is summarized. Never run a step from memory**: a summary keeps this page and drops the steps. A step or a section that a rule names is in the file that the table gives. The history is in Demeter's `docs/rationale/fix-skills.md`; read it before changing a rule here.

## Important Rules

1. **This skill never pushes and never writes to Linear — the hand-off in Step 6 does.** Local git is yours: a branch, a worktree, and a commit on `--autopilot false` or when the user asks. Do not run `git push` in any form, open a PR, or update a Linear ticket. **Steps 1d and 1e are exceptions**: 1d moves the ticket to In Progress, and 1e ticks a box and removes the `needs human` label. **So is the path in `no-code.md`**: there the run does the outside steps that its approved plan names, such as a tag push, comments on the ticket and closes it. Never remove a worktree the user did not ask you to. Never quote this rule back as a reason to refuse the hand-off or a `/autopilot` the user named.
   <!-- profile-only: home -->
   On this machine Rule 1 has two more exceptions. **Decide `--review` from the ticket**, in `context.md`, adds labels after the plan approval, in the form that adds, and changes no other field. Step 7 files tickets and can move one out of Triage. All it adds to the ticket this run works is a relation.

   <!-- end profile-only -->
2. **Respect uncommitted work.** Never discard or stash uncommitted changes without the user's explicit approval.
3. **Keep the user informed.** Summarize what you're doing at each major step so the user can course-correct early.
4. **Escalation is one-way within a run.** Once a Step 2b check has fired, or `BASE_BRANCH` is work that has not landed, `--branch default` is off the table even if the user restates the flag: explain why rather than complying. Only the dirty-tree check can clear, when the user commits or stashes their own work.
5. **No change starts before the plan is approved, whatever its size.** Before the approval, create and modify nothing except the run's own pages, saved state and scratch files, the branch, the worktree, the install, the ticket's move to In Progress and a human step's box. Only the user opens the gate: by an answer, by `--approve-plan true`, or by a waiver in their own words. Never turn `--approve-plan` on yourself, and never call `EnterPlanMode` or `ExitPlanMode`. A Step 3e ticket goes to `fix-feedback` and has no plan.
6. **This session writes no code.** One implementer agent plans and builds, and every later fix goes back to it, at the agent ID in `run.implementer` of the checklist's items file, never to a name. The checklist, the questions, the pings, and every git, forge and CI step stay here. Plan and build inline only inside a subagent or without the `Agent` tool, and say so.
7. **No comments in the code**, and none that names the ticket. Put this rule in the brief of every agent that edits code.
8. **A missing credential is a question, never a puzzle.** The moment a command fails for a login you can name, stop and run **The re-auth gate**. Never work around it, switch the check off, or report a weaker check as the real one. A fallback that this skill records can follow the gate, never replace it. **Exception:** the protected-branch check in Step 2b escalates to a feature branch instead.
9. **Stage only the paths this run changed, each by name, and commit with the repository's own signing.** `deliver.md` lists the forbidden forms.
10. **One checklist page for each run, ticked in the same batch as the step that completes the item.** Every later write is an update of that page: never publish it plainly a second time, and never tick in a batch at the end. An unplanned second branch is a second run, with a page of its own.
11. **Hold the ten resolved flag values for the whole run.** `/autopilot <flags>` during the run changes only what it names. Every other flag keeps its current value, never the machine default. Under `--ping off`, send no ping at all.
12. **Tick a human step's box only when its confirmation passed or the user says the step is done**, by Step 1e. Never infer it, and tick none on `--autopilot false`.
13. **When a step needs the user, print it in the chat before you ask for it or report it**, by *When the user has to do something* in `~/.claude/CLAUDE.md`: numbered steps with one action each, clickable links, the exact commands to paste, and what they should see. **No step goes in a question dialog.** Never invent a link or a command.

**The run is not over at the hand-off.** After `autopilot`'s final report, do Step 7, below.

## The steps

| File | Holds | Open it |
|---|---|---|
| `start.md` | Step 0: the ticket's repository, the defaults, the run checklist, the first ping, Check the reviewer | first |
| `ticket.md` | Steps 1a to 1d: the ticket ID, the branch name, whether the ticket is still open, the move to In Progress | after Step 0 |
| `human-steps.md` | Step 1e: the steps only a person can take, and how to tick a box | after Step 1d, and each time a human step is due |
| `branch.md` | Steps 2 to 2c: the escalation checks, the re-seed recipe of check 1, `--branch default` | after Step 1e, and when a check fires late |
| `no-code.md` | The path for a ticket that changes no file in any repository: no branch, the plan, the work, the checks, the close | when Step 2 or the plan finds that the ticket needs no commit |
| `worktree.md` | Steps 2d to 2f: the worktree, the install, what the isolation guard refuses | on `--branch new`, and when the guard refuses a command |
| `fallback.md` | A feature branch without a worktree | when `git worktree list` errors |
| `context.md` | Steps 3 to 3h: the ticket, its comments, its parent and siblings, its spec and Notion pages, its initiative | after Step 2 |
| `plan.md` | Step 4: the implementer's brief, the question round, the plan gate, the approval, a sequence of several requests | after Step 3, and on every revision |
| `explore.md` | Step 4, items 1 and 2: explore and design | the implementer reads it; you do when you plan inline |
| `build.md` | Step 5: the implementation rules, the offline harness, the installer check | after the approval; the implementer reads it too |
| `re-auth.md` | The re-auth gate | when a login is missing or expired |
| `deliver.md` | Step 6, 6e, 6f: staging, the commit message, the description, the hand-off, the diagram, the swarm | when the implementation is complete |

## Step 7: Close Out the Run

Run this step once the run is over: after `autopilot`'s final report, or after the re-printed commit message on `--autopilot false`.

**Do what is left yourself before you report it**, by the first rule of Step 11 in `~/.claude/skills/autopilot/close.md`. Apply it here to each step you are about to list, also when Step 11 already ran. On `--autopilot false`, do only what stays on this machine.

**On `--autopilot false`, send the run's closing ping first**, via the `ping` skill with the `Skill` tool, at level `done`: the change is committed on its branch and nothing left this machine. Name each open human step from Step 1e in it. Then tick `close` with the outcome, and delete `~/.claude/pause-state/<repo>--<branch>.spec.md`, where each `/` in the branch is written as `-`, if this run wrote it. Under autopilot, Step 11 in `~/.claude/skills/autopilot/close.md` sent the closing ping and deleted that file, so do neither here. Under `--ping off`, send none either, and tick `close` with `no closing ping, pings are off`.

Close out this run.

<!-- profile-only: home -->
**File what this run found and did not fix**, by `~/.claude/skills/autopilot/filing.md`.
Under autopilot, Step 11 in `~/.claude/skills/autopilot/close.md` already did, so file
here only what you noted after it. On
`--autopilot false`, file now.

Then report in this order: what you filed or why you filed nothing, what you changed,
and anything I need to do. No options, and no question except the permission that the
rule above asks for — use your judgement, I am done for this session.
You may change other projects if appropriate.

<!-- end profile-only -->

**Before the last line, list what is left for me**, with every step that an earlier report in this run named and that is still open. A step counts only when the rule above leaves it to me, such as a decision, a login, a push, an apply or a merge that is mine, or a deploy that you cannot observe. Say beside each one why you cannot do it. A ticket you filed does not count.

- **Nothing left:** end your reply with exactly "you can close this session" on its own line.
- **Anything left, or you are not sure:** never say that I can close the session. End with the numbered steps, then exactly "keep this session open: the steps above are yours to do" on its own line.

## The flags

**Parameter:** `$ARGUMENTS` — a Linear ticket identifier, plus optional flags.

| Argument | Env key | Effect |
|---|---|---|
| A Linear ticket identifier (`ENG-123`, `PLAT-3276`) | — | **Required.** The ticket to implement. |
| `--branch new\|default` | `fix_branch` | `new` cuts `<FIRST_NAME>/<TICKET_ID>` off the default branch in its own git worktree. `default` commits onto the repository's default branch, with no pull request. **Step 2** owns this, and three conditions can force `new` whatever the flag said. |
| `--quick-description [true\|false]` | `fix_quick_description` | `true` writes the description in the same turn, with no workflow. `false` runs the full four-persona debate, which yields the turn until the swarm reports. |
| `--diagram [true\|false]` | `fix_diagram` | Run `changes-diagram` and attach the published page to the pull request. |
| `--review [true\|false\|codex\|claude\|codex,claude]` | `fix_review` | Run the `review-code` adversarial swarm over this branch's diff, and feed its confirmed findings through `fix-feedback`. A provider name turns the review on and picks who reviews, and `codex,claude` runs both. Brackets and spaces are optional, as in `[codex]` or `[codex, claude]`. `true` uses this machine's `review_provider`. |
| `--autopilot [true\|false]` | `fix_autopilot` | `true` hands the finished implementation to `autopilot`, which pushes, opens the pull request, works the review and merges. `false` stops at the commit and the description, and nothing leaves this machine. |
| `--merge [true\|false]` | `fix_merge` | `autopilot`'s flag, forwarded. `false` drives the run to a green pipeline, a clean review and a ready pull request, then stops without merging. |
| `--max-rounds N` | `fix_max_rounds` | `autopilot`'s flag, forwarded. Review rounds with the same reviewer before escalating. |
| `--ping info\|warn\|off` | `fix_ping` | The session's ping threshold for this run. `info` sends every notification; `warn` sends only questions, permission prompts, failures, a quota pause and the run's closing ping. `off`, or `false`, sends nothing at all and silences the session, questions included. |
| `--spec [true\|false]` | `fix_spec` | `true` asks the user up to 5 questions, one at a time, after the investigation and before the plan. The plan and the change description then carry requirements with acceptance criteria. **Step 4** owns it. |
| `--approve-plan [true\|false]` | `fix_approve_plan` | `true` approves the finished plan without asking. The plan is still published and linked, and its open questions are still asked. **Step 4** owns it. |

**No default is written in this file.** They differ between machines, so **Step 0** reads them out of `skill-env.sh`, and a flag in the invocation overrides them. A bare flag means `true`: `--diagram` is `--diagram true`.

**`--review` takes what follows only when it is one of its values**, so `--review PLAT-123` is a bare `--review`.

Parse the flags out of `$ARGUMENTS` **first**; whatever remains is the ticket identifier. If nothing remains, ask the user for the ticket ID and stop.
