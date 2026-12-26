### A step only the user can take holds the landing

A ticket's `## Human steps` section lists what an agent cannot do, one checkbox each, tagged `Before start`, `Before merge` or `After merge`. Step 1e in `~/.claude/skills/fix-linear/human-steps.md` owns its form, the question to ask, and the rule for ticking a box.

**While a `Before merge` box is open, the change is not ready to land**: no apply comment, no auto-merge, no merge, and no push to the default branch. An open `Before start` box holds it as well.

**Read the section again right before each of those four actions**, in the description of every ticket in the items file's `ticket` field. The ticket outlives a pause, a compaction and a re-seeded page, and the user may have ticked a box since the last read. A run with no ticket, or a ticket with no such section, holds nothing here. **Ask for each description by name, here and at every later read**: a default read can leave the field out, and a reply without it is a failed read, never a ticket with no such section. **A read that failed is not an empty section**: hold until it works.

The pipeline and the review carry on while a box is open. When the landing is all that is left:

1. Run the step's confirmation, or ask, as Step 1e says. Tick the box when that settles it.
2. Before you ask, put the step on the run checklist as the user's, in a few words, because that page is public:

   ```bash
   ~/.claude/scripts/run-checklist.py add <items>.json before-merge-1 '<what the user does>' \
     --actor user --blocks merge --publish
   ```

   `--blocks` names the item that waits: `merge`, `apply`, `push`, or in a stack the `merge@<stage>` of the first member it holds. When a read finds the box ticked, tick this item `done`, whoever ticked the box.
3. `Not yet` follows the `No` path of **The re-auth gate**: name what is held and on which step, and pause when nothing else is left.

**The apply goes first when the step needs what the apply creates**, such as a value for a secret that the apply makes. The step then holds the merge alone.

**In a stack, an open box holds every member**, because the items file does not say which member a ticket belongs to. The one exception is a step that needs what an earlier member lands: it holds from the next member on, never that earlier one.

On a merge request, `--merge false` lands nothing, so there is nothing to hold and nothing to ask. Step 9's hand-over names each open step instead. A `--branch default` push lands the change whatever `--merge` says, so it is always held.

## Next

Go back to the step that sent you here. The table in `SKILL.md` names its file.
