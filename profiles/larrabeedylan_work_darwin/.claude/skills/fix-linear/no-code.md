## The path for a ticket that needs no commit

Step 2 or the plan opens this file when the work changes no file in any repository. The run cuts no branch and no worktree, makes no commit and opens no merge request. **It needs no repository, so never ask for a checkout here**, and work from the folder that the shell stands in. **It keeps the plan, the approval and the checks**, because nobody reviews a merge request here. Then it closes the ticket itself.

### Switch to this path

1. **Tell the user in one line** that the ticket needs no commit, and why. Name each flag in the invocation that does nothing here: `--branch`, `--quick-description`, `--diagram`, `--review` and `--max-rounds`. **`--merge false` holds only an infrastructure apply, never the close of a ticket without one**: there is nothing to merge.
2. **Record `--review` as `false`, whatever it was**, and note its old value beside it.
3. **Skip every open item of the page except `arm`, `plan`, `implement`, `verify` and `close`, in one command.** Take the items from the page, because they differ with the flags:

   ```bash
   ~/.claude/scripts/run-checklist.py tick <items>.json \
     'commit=skipped:the ticket needs no commit' \
     '<each other item>=skipped:the ticket needs no commit' --publish
   ```

- **When the `Stop` hook says that no checklist tracks the branch of this checkout, end the turn again.** It is not a second run: the page names a branch that this path never cuts.
- **On a pause, write in `next_action`** that the run is on the `no-code.md` path, with no branch by design, and which folder it works in.
- **When the run already has a worktree, stay in it**, and name it and its branch in the report as unused. Never remove either one: Rule 1 leaves that to the user.

### What changes in Steps 3 and 4

Do both steps as `context.md` and `plan.md` say. A ticket with only its close left gets a plan too, and its steps are the checks. Add these points to the implementer's brief. When the plan opened this file, send them to the implementer and get the plan back revised:

- **Every checkout is read-only for the whole run**, and so is a worktree that the run already has. The implementer creates, edits and deletes nothing in one, before or after the approval. In place of the worktree's path, give it the folder that the shell stands in, and say whether that is a checkout.
- It reads a repository somewhere else with `git -C <its checkout>`, after the check in `explore.md` that the tree is current. Step 2a, run there, gives the default branch.
- It tests each claim of the ticket on the system that the claim is about, with commands that only read.
- **When Step 2 was in doubt, it first looks for a file that this work must change**, in the checkouts that the listing in `branch.md` prints. When there is one, the plan lists it. A file that only sets up what the work stops or checks is not one.
- It reads *Do the work*, below, before its first step, in place of `build.md`.
- The plan has no `branch`, `base` or `branch_mode`, and no `files`, also not in a step. Its `after_merge` is `nothing`.
- Each step says what changes, on which system, and how to undo it.
- **A step that changes a live system depends on each open `Before start` and `Before merge` step.** The implementer never starts it before the main session says that the step is done.
- The implementer may stop a service or a process that the approved plan names. The ban on stopping any other one stays.
- **Under `--autopilot false`, the implementer does only the steps that stay on this machine**, and the plan names every other step as the user's.
- `verification` covers each acceptance criterion and each "Done when" line of the ticket, and says which checks only the user can do. It holds 8 entries, so group checks of one kind.
- **Under `--merge false`, no infrastructure apply runs**, because an apply is the landing. The plan names it as the user's step, and the ticket stays open until it is done.
- **Under `--approve-plan true`, two more kinds of step go in `questions`**: an infrastructure apply that this run does, and a step that interrupts other people, such as a restart of a service they use.

**A plan that lists a file, also in one step, ends this path**: go back to Step 2, as below.

**Put each step or check that only the user can do on the page, right after the approval tick**, with `run-checklist.py add … --actor user` as `plan.md` shows. One that the work needs first takes `--after plan --blocks implement`, one between two steps takes `--after plan --blocks verify`, and any other takes `--after implement --blocks verify`. Never re-seed the page for it: this path has no stage.

**`implement` stays `pending` while a step that it waits for is open**, or every later tick exits `1`. Leave `implement` out of the approval tick when the plan has such a step, and set it back to `pending` before you `add` one later. Tick it in flight when the step is done.

### Do the work

**An open `Before start` or `Before merge` step holds every step that changes a live system**, because nothing lands later here. The main session prints it, pings at `blocked` unless `--ping off`, and asks by item 4 of Step 1e, before that work and not at the close. Reading and checks go on. When only held work is left and the answer is not `Done` or a waiver, go to *Close the ticket*.

The implementer follows these rules after the approval:

- **Do only the steps that the approved plan names.** Any other step needs a revised plan and a new approval.
- **Leave each git and forge step to the main session**, such as a tag and its push, and each write to this ticket. When its turn comes, report the exact command, then stop and wait. Start no step that depends on it before the main session says that it succeeded. The main session runs a tag and its push with `git -C` in a checkout that the search of Step 0 finds, or in a clone in the scratch directory.
- **Start no step that waits for the user**, for a step, a check or an answer that the ticket asks for, before the main session says that it is settled. The approval of the plan is not that answer. The main session asks when that step is next, and not at the close.
- **Stop at a step that needs a changed file in any repository**, and report what is already done.
- Run every check in `verification`, and report each one with its command, its exit status and its result. A check that nobody could run is reported as not checked, never as passed.

**When a file must change, the main session goes back to Step 2 for the repository and a branch.** Set each item that this path skipped, `implement` and `verify` back to `pending`, and restore the old `--review`. Send the implementer the path of the checkout that Step 2 gives, a worktree or not, and say that `build.md` holds for the steps that change a file, and *Do the work* for every other step. Then get a revised plan that names the steps already done, and its approval by the plan gate, before any more work.

When the implementer reports the work done, **the main session repeats each check that only reads, itself**, in place of the `git diff` that `plan.md` asks for. Tick `implement` after that report, and `verify` once every check passed or was waived, with both counts in its note.

### Close the ticket

**Close the ticket only when no step is open, and every check passed or was waived by the user.**

- **A check whose result comes within a day is neither**: wait for it first, by the rule at the top of Step 11.
- **A check that failed, or that nobody ran, keeps the ticket open** and closes no parent.
- **So does an open human step, whatever its tag, and a check that only the user can do.** Print the steps in the chat and ping at `blocked`, or send none under `--ping off`. Then ask by item 4 of Step 1e. After `Done`, run again each check that the user's step can change. Anything short of `Done` or a waiver ends the run with the ticket open.
- **The user can waive a check or a step in their own words, and you never can.** Write it in the ticket comment as waived, never as passed.

**Then do Step 11 of `~/.claude/skills/autopilot/close.md` in this session**: the rule at its top, then items 1, 4 and 5. Read "the change has landed" there as the condition above, and the merge request's URL as what was done, with the result of each check. The ticket it closes is the one this run started from. When the ticket asks for results in a comment, this is that comment. Skip items 2, 3 and 6, and the integration check in item 1. The choices you made go in the report.

- **Never hand this run to `autopilot`**, not even when `/autopilot` started it: its other steps need a commit.
- **When the ticket stays open, still comment what was done and what holds it**, and tick every item that is still open, except `close`, as `skipped:<what holds it>`.
- **The closing ping is `failed` when a check failed, `blocked` when the ticket waits for the user or a check was not run, and `done` otherwise.** It carries no deploy verdict.

**On `--autopilot false`, skip Step 11 and change nothing on the ticket**: no comment, no state and no box. The Step 7 ping takes its level from the rule above. It says that nothing was committed, in place of its usual text, and names the ticket as ready to close, or what holds it.

## Next

After the switch, open `~/.claude/skills/fix-linear/context.md` for Step 3, or go back to `plan.md` when the plan opened this file. After the approval, come back to *Do the work*. After the close, do Step 7 in `~/.claude/skills/fix-linear/SKILL.md`.
