## Step 1: Implement — direct invocations only

**Skip this step entirely when you were reached by hand-off.** A fix skill that invokes this skill has already done everything in it, and invoking one back would restart the work that just finished. Go to Step 2.

On a direct invocation, invoke `fix-linear` (ticket id) or `fix-freeform` (anything else) with the `Skill` tool, forwarding every flag from the invocation. That skill resolves the defaults, sets up the branch, plans, implements, produces the commit message and the description, and hands the run back here. You do not re-do any of it.

**A run that changes no file ends in the fix skill**, by that skill's `no-code.md`, and hands nothing back. Then none of the steps below is owed.

**Its interactive gates stay open, and that is deliberate.** The automation starts after the code is written, so a vague ticket gets a question, an ambiguous requirement gets `AskUserQuestion`, and the plan gets shown — because the user who typed `/autopilot` is, at that moment, still at the keyboard. What they asked not to be interrupted for is the pipeline, the review and the merge, which is hours of waiting they should not have to sit through. Suppressing the questions as well would buy nothing and cost a whole implementation when a reading was wrong. **The one exception is the plan approval under `--approve-plan true`**: the user gave it in advance, so the plan is shown and not asked about. Its open questions are still asked.

Two things hold on every route:

- **Start the decision ledger, and append to it as you go.** Every call nobody reviewed gets one line in the scratchpad ledger at the moment you make it, the locked plan's own judgment calls included. Nothing is published to the forge here, because there is no change request yet; the ledger stays local until Step 4b, which puts whatever it holds into the description as the request opens. See **The decision record**.
- **The no-comments rule still applies** (Rule 9). No explanatory comments, banners, new docstrings, TODOs or ticket references.

**Every flag but `--merge` and `--max-rounds` belongs to the fix skill.** `--branch`, `--quick-description`, `--diagram`, `--review`, `--ping`, `--spec` and `--approve-plan` are resolved there, against this machine's defaults, and this skill does not second-guess any of them. In particular, an unattended run is not grounds to turn a swarm on that the machine's default left off, nor to spend the full description panel where it left the inline write.

**The swarm and the diagram are this skill's to run, and that is about *where*, not whether.** The fix skill deliberately does not run either on an autopilot run. `review-code` fires at **Step 5b**, in the turn that arms the watcher, because the branch is pushed by then and `fix-feedback` needs a merge request to anchor each confirmed finding to — fired before the push, those findings would have nowhere to land. `changes-diagram` runs at **Step 8b**, once the review is settled and before the merge: the code has stopped moving by then, and the branch and the worktree it derives its base from both still exist. On a `--branch default` run neither reasoning survives, because there is never going to be a merge request: the fix skill runs its own diagram and its own swarm there, and Steps 5b and 8b are skipped.

## Next

The fix skill hands the run back at Step 2. When it moved to another checkout, first do Steps 0 and 0b in `~/.claude/skills/autopilot/setup.md` from there, and keep the flag values that it passed. Then open `~/.claude/skills/autopilot/commit.md`, and `~/.claude/skills/autopilot/stack.md` first when the work is several requests.
