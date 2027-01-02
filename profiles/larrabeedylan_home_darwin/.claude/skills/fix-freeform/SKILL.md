---
name: fix-freeform
description: Implement a change the user described in their own words, with no ticket behind it — "fix this bug", "make this change", "implement X", "can you clean up Y". Interrogates the problem statement against the code before planning, cuts a feature branch and worktree, implements it, and — unless autopilot is switched off — pushes, opens the pull request, works the review and merges. Use it whenever there is work to do and nothing to look the work up in; use fix-linear instead when a ticket identifier exists.
---

# Fix Freeform — Implement a Change From a Problem Statement

Implement a change the user described in plain words, and — unless you are told otherwise — take it all the way to a change request that is ready to merge. There is no ticket, so the code is the only thing to check the request against.

## Open the step's file before you start the step

This file holds the whole-run rules, the index, the last step and the flags. **Every other step is in its own file, in `~/.claude/skills/fix-freeform/`. Read the whole file each time you enter the step, and again after the conversation is summarized. Never run a step from memory**: a summary keeps this page and drops the steps. A step or a section that a rule names is in the file that the table gives. The history is in Demeter's `docs/rationale/fix-skills.md`; read it before changing a rule here.

## Important Rules

1. **This skill never pushes and never opens a pull request — the hand-off in 5f does.** Local git is yours: a branch, a worktree, and a commit on `--autopilot false` or when the user asks. Do not run `git push` in any form — not with `-u`, not as a `--dry-run` "check" — and do not create a pull request; on `--branch default` a stray push writes straight to the branch every checkout, pipeline and apply is cut from. **The path in `no-code.md` is an exception**: there the run does the outside steps that its approved plan names, such as a tag push. Never remove a worktree the user didn't ask you to. Never quote this rule back as a reason to refuse the 5f hand-off or a `/autopilot` the user named.
2. **Respect uncommitted work.** Never discard or stash uncommitted changes without the user's explicit approval. A dirty tree escalates the branch mode (Step 2b); it never gets cleared to keep the cheap path.
3. **Keep the user informed.** Summarize what you're doing at each major step, and announce every escalation in one line as it happens, with the reason.
4. **Escalation is one-way within a run.** Once the Terraform or protected-branch check has fired, `--branch default` is off the table for the rest of the run even if the user restates the flag — explain why rather than complying. The dirty-tree check is the one that can clear: if the user commits or stashes their own work themselves, re-run `git status --porcelain` and `default` is available again.
5. **No change starts before the plan is approved, whatever its size.** Before the approval, create and modify nothing except the run's own pages, saved state and scratch files, the branch, the worktree and the install. Only the user opens the gate: by an answer, by `--approve-plan true`, or by a waiver in their own words. Never turn `--approve-plan` on yourself, and never call `EnterPlanMode` or `ExitPlanMode`.
6. **This session writes no code.** One implementer agent plans and builds, and every later fix goes back to it, at the agent ID in `run.implementer` of the checklist's items file, never to a name. The checklist, the questions, the pings, and every git, forge and CI step stay here. Plan and build inline only inside a subagent or without the `Agent` tool, and say so.
7. **No comments in the code**, and none that names the request. Put this rule in the brief of every agent that edits code.
8. **A missing credential is a question, never a puzzle.** The moment a command fails for a login you can name, stop and run **The re-auth gate**. Never work around it, switch the check off, or report a weaker check as the real one. A fallback that this skill records can follow the gate, never replace it. **Exception:** the protected-branch check in Step 2b escalates to a feature branch instead.
9. **Stage only the paths this run changed, each by name, and commit with the repository's own signing.** `deliver.md` lists the forbidden forms.
10. **One checklist page for each run, ticked in the same batch as the step that completes the item.** Every later write is an update of that page: never publish it plainly a second time, and never tick in a batch at the end. An unplanned second branch is a second run, with a page of its own.
11. **Hold the ten resolved flag values for the whole run.** `/autopilot <flags>` during the run changes only what it names. Every other flag keeps its current value, never the machine default. Under `--ping off`, send no ping at all.
12. **When a step needs the user, print it in the chat before you ask for it or report it**, by *When the user has to do something* in `~/.claude/CLAUDE.md`: numbered steps with one action each, clickable links, the exact commands to paste, and what they should see. **No step goes in a question dialog.** Never invent a link or a command.

**The run is not over at the hand-off.** After `autopilot`'s final report, do Step 6, below.

## The steps

| File | Holds | Open it |
|---|---|---|
| `start.md` | Step 0: the repository when the request names one, the defaults, the run checklist, the first ping, Check the reviewer | first |
| `request.md` | Steps 1a to 1c: check the request against the code, and name the branch | after Step 0 |
| `branch.md` | Steps 2 to 2c, and 2e: whether a file changes, the repository it is in, the escalation checks, the re-seed recipe of check 1, `--branch default`, escalating late | after Step 1, and when a check fires late |
| `no-code.md` | The path for a request that changes no file in any repository: no branch, the plan, the work, the checks, the end | when Step 2 or the plan finds that the work needs no commit |
| `worktree.md` | Step 2d: the worktree, the install, what the isolation guard refuses | on `--branch new`, and when the guard refuses a command |
| `fallback.md` | A feature branch without a worktree | when `git worktree list` errors |
| `plan.md` | Step 3: the implementer's brief, the question round, the plan gate, the approval, a sequence of several requests | after Step 2, and on every revision |
| `explore.md` | Step 3, items 1 and 2: explore and design | the implementer reads it; you do when you plan inline |
| `build.md` | Step 4: the implementation rules, the offline harness, the installer check | after the approval; the implementer reads it too |
| `re-auth.md` | The re-auth gate | when a login is missing or expired |
| `deliver.md` | Steps 5a to 5f: staging, the commit message, the description, the diagram, the swarm, the hand-off | when the implementation is complete |

## Step 6: Close Out the Run

Run this step once the run is over: after `autopilot`'s final report, after the end of the path in `no-code.md`, or after the re-printed commit message on `--autopilot false`.

**Do what is left yourself before you report it**, by the first rule of Step 11 in `~/.claude/skills/autopilot/close.md`. Apply it here to each step you are about to list, also when Step 11 already ran. On `--autopilot false`, do only what stays on this machine.

**On `--autopilot false`, send the run's closing ping first**, via the `ping` skill with the `Skill` tool, at level `done`: the change is committed on its branch and nothing left this machine. Then tick `close` with the outcome, and delete `~/.claude/pause-state/<repo>--<branch>.spec.md`, where each `/` in the branch is written as `-`, if this run wrote it. Under autopilot, Step 11 in `~/.claude/skills/autopilot/close.md` sent the closing ping and deleted that file, so do neither here. Under `--ping off`, send none either, and tick `close` with `no closing ping, pings are off`.

Close out this run.

<!-- profile-only: home -->
**File what this run found and did not fix**, by `~/.claude/skills/autopilot/filing.md`.
Under autopilot, Step 11 in `~/.claude/skills/autopilot/close.md` already did, so file
here only what you noted after it. On
`--autopilot false`, and after the path in `no-code.md`, file now.

Then report in this order: what you filed or why you filed nothing, what you changed,
and anything I need to do. No options, and no question except the permission that the
rule above asks for — use your judgement, I am done for this session.
You may change other projects if appropriate.

<!-- end profile-only -->

**Before the last line, list what is left for me**, with every step that an earlier report in this run named and that is still open. A step counts only when the rule above leaves it to me, such as a decision, a login, a push, an apply or a merge that is mine, or a deploy that you cannot observe. Say beside each one why you cannot do it. A ticket you filed does not count.

- **Nothing left:** end your reply with exactly "you can close this session" on its own line.
- **Anything left, or you are not sure:** never say that I can close the session. End with the numbered steps, then exactly "keep this session open: the steps above are yours to do" on its own line.

## The flags

**Parameter:** `$ARGUMENTS` — optional flags, then the problem statement.

| Argument | Env key | Effect |
|---|---|---|
| *(everything left after the flags)* | — | The problem statement — what to fix, change, or build. Required: if nothing is left over, ask the user what they want done and stop. |
| `--branch new\|default` | `fix_branch` | `new` cuts `<FIRST_NAME>/<slug>` off the default branch in its own git worktree. `default` commits onto the repository's default branch, with no pull request. **Step 2** owns this, and three conditions can force `new` whatever the flag said. |
| `--quick-description [true\|false]` | `fix_quick_description` | `true` writes the description in the same turn, with no workflow. `false` runs the full four-persona debate, which yields the turn until the swarm reports. |
| `--diagram [true\|false]` | `fix_diagram` | Run `changes-diagram` and attach the published page to the pull request. |
| `--review [true\|false\|codex\|claude\|codex,claude]` | `fix_review` | Run the `review-code` adversarial swarm over this branch's diff, and feed its confirmed findings through `fix-feedback`. A provider name turns the review on and picks who reviews, and `codex,claude` runs both. Brackets and spaces are optional, as in `[codex]` or `[codex, claude]`. `true` uses this machine's `review_provider`. |
| `--autopilot [true\|false]` | `fix_autopilot` | `true` hands the finished implementation to `autopilot`, which pushes, opens the pull request, works the review and merges. `false` stops at the commit and the description, and nothing leaves this machine. |
| `--merge [true\|false]` | `fix_merge` | `autopilot`'s flag, forwarded. `false` drives the run to a green pipeline, a clean review and a ready pull request, then stops without merging. |
| `--max-rounds N` | `fix_max_rounds` | `autopilot`'s flag, forwarded. Review rounds with the same reviewer before escalating. |
| `--ping info\|warn\|off` | `fix_ping` | The session's ping threshold for this run. `info` sends every notification; `warn` sends only questions, permission prompts, failures, a quota pause and the run's closing ping. `off`, or `false`, sends nothing at all and silences the session, questions included. |
| `--spec [true\|false]` | `fix_spec` | `true` asks the user up to 5 questions, one at a time, after the investigation and before the plan. The plan and the change description then carry requirements with acceptance criteria. **Step 3** owns it. |
| `--approve-plan [true\|false]` | `fix_approve_plan` | `true` approves the finished plan without asking. The plan is still published and linked, and its open questions are still asked. **Step 3** owns it. |

**No default is written in this file.** They differ between machines, so **Step 0** reads them out of `skill-env.sh`, and a flag in the invocation overrides them. A bare flag means `true`: `--diagram` is `--diagram true`.

**`--review` takes what follows only when it is one of its values.** Any other word starts the problem statement, so `--review fix the login page` is a bare `--review`. A problem statement that itself starts with `codex` or `claude` needs `--review true` in front of it.

Parse the flags out of `$ARGUMENTS` **first**; whatever remains is the problem statement.
