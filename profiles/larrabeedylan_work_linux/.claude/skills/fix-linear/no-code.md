## The path for a ticket that needs no commit

Step 2 or the plan opens this file when the work changes no file in any repository. The run cuts no branch and no worktree, makes no commit and opens no merge request. **It keeps the plan, the approval and the checks**, because nobody reviews a merge request here. Then it closes the ticket itself.

### Switch to this path

1. **Tell the user in one line** that the ticket needs no commit, and why. Name each flag in the invocation that does nothing here: `--branch`, `--quick-description`, `--diagram`, `--review`, `--merge` and `--max-rounds`. **`--merge false` does not hold the close**: there is nothing to merge.
2. **Record `--review` as `false`, whatever it was**, and note its old value beside it. No later step decides it again, or adds a label for it.
3. **Skip every item of the page from `commit` to `merge` or `ready`, in one command**, with each item that this page has:

   ```bash
   ~/.claude/scripts/run-checklist.py tick <items>.json \
     'commit=skipped:the ticket needs no commit' \
     'describe=skipped:the ticket needs no commit' \
     '<each later item>=skipped:the ticket needs no commit' --publish
   ```

- **When the `Stop` hook says that no checklist tracks the branch of this checkout, end the turn again.** It is not a second run: the page names a branch that this path never cuts.
- **On a pause, write in `next_action`** that the run is on this path, and has no branch and no worktree by design.
- **When the run already has a worktree, stay in it**, and name it and its branch in the report as unused. Never remove either one: Rule 1 leaves that to the user.

### What changes in Steps 3 and 4

Do both steps as `context.md` and `plan.md` say. A ticket with only its close left gets a plan too, and its steps are the checks. Add these points to the implementer's brief. When the plan opened this file, send them to the implementer and get the plan back revised:

- **The checkout is read-only for the whole run**, and so is a worktree that the run already has. The implementer creates, edits and deletes nothing in it, before or after the approval. Give the checkout's absolute path in place of the worktree's.
- It reads *Do the work*, below, before its first step, in place of `build.md`.
- The plan has no `files`, `branch`, `base` or `branch_mode`, and its `after_merge` is `nothing`.
- Each step says what changes, on which system, and how to undo it.
- The implementer may stop a service or a process that the approved plan names. The ban on stopping any other one stays.
- **Under `--autopilot false`, the implementer does only the steps that stay on this machine**, and the plan names every other step as the user's.
- `verification` covers each acceptance criterion and each "Done when" line of the ticket, and says which checks only the user can do. It holds 8 entries, so group checks of one kind.
- Here an infrastructure apply counts as a step that cannot be undone, so under `--approve-plan true` it goes in `questions`.

**A plan that lists a file ends this path**: go back to Step 2, as below.

**Put a step or a check that only the user can do on the page after the approval**, with `run-checklist.py add` as `plan.md` shows, `--actor user --after implement --blocks verify`. Never re-seed the page for it: this path has no stage.

### Do the work

The implementer follows these rules after the approval:

- **Do only the steps that the approved plan names.** Any other step needs a revised plan and a new approval.
- **Leave each git and forge step to the main session**, such as a tag and its push, and each write to this ticket. Report the exact command when its turn comes.
- **Stop at a step that needs a changed file in any repository**, and report what is already done.
- Run every check in `verification`, and report each one with its command, its exit status and its result. A check that nobody could run is reported as not checked, never as passed.

**When a file must change, the main session goes back to Step 2 for a branch.** Set each item that this path skipped, `implement` and `verify` back to `pending`, and restore the old `--review`. Send the implementer the new worktree's path, and say that `build.md` replaces this file. Then get a revised plan that names the steps already done, and its approval by the plan gate, before any more work.

When the implementer reports the work done, **the main session repeats each check that only reads, itself**. Tick `implement` after that report, and `verify` once every check passed or was waived, with both counts in its note.

### Close the ticket

**Close the ticket only when no step is open, and every check passed or was waived by the user.**

- **A check that failed, or that nobody ran, keeps the ticket open** and closes no parent.
- **So does an open human step, whatever its tag, and a check that only the user can do.** Print the steps in the chat and ping at `blocked`, or send none under `--ping off`. Then ask by item 4 of Step 1e. After `Done`, run again each check that the user's step can change. Anything short of `Done` or a waiver ends the run with the ticket open.
- **The user can waive a check or a step in their own words, and you never can.** Write it in the ticket comment as waived, never as passed.

**Then do Step 11 of `~/.claude/skills/autopilot/close.md` in this session**: the rule at its top, then items 1, 4 and 5. Read "the change has landed" there as the condition above, and the merge request's URL as what was done, with the result of each check. The ticket it closes is the one this run started from. When the ticket asks for results in a comment, this is that comment. Skip items 2, 3 and 6, and the integration check in item 1. The choices you made go in the report.

- **Never hand this run to `autopilot`**, not even when `/autopilot` started it: its other steps need a commit.
- **When the ticket stays open, still comment what was done and what holds it**, and tick `verify` and each open step of the user as `skipped:<what holds it>`.
- **The closing ping is `failed` when a check failed, `blocked` when the ticket waits for the user, and `done` otherwise.** It carries no deploy verdict.

**On `--autopilot false`, skip Step 11 and change nothing on the ticket**: no comment, no state and no box. The Step 7 ping takes its level from the rule above. It says that nothing was committed, in place of its usual text, and names the ticket as ready to close, or what holds it.

## Next

After the switch, open `~/.claude/skills/fix-linear/context.md` for Step 3, or go back to `plan.md` when the plan opened this file. After the approval, come back to *Do the work*. After the close, do Step 7 in `~/.claude/skills/fix-linear/SKILL.md`.
