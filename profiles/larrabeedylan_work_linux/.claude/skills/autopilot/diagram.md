## Step 8b: Attach the Diagram — while the branch still exists

**Runs when `--diagram` is true and this run opened a merge request.** Skip it in one line otherwise. On a `--branch default` run the fix skill drew the diagram at its own diagram step, so there is nothing to produce here — carry the link it handed back into the Step 11 report and the ticket comment.

**The code has already stopped moving here, which is what makes this the right place rather than a compromise.** The review is settled, every thread is clear and no further push is expected, so a diagram drawn now is a diagram of what merges. It sits *after* Step 8 rather than before it because the apply gate can send a run back to Step 6 with a code change, and a diagram of the branch as it stood before that change is exactly what this step exists to avoid.

Invoke `changes-diagram` with the `Skill` tool and **pass it no base**. The derived one is correct here, and that is the whole reason for running at this point; supplying one by hand is the workaround this step removes. Then add its link to the MR description. **Add it bare**: `**Diagram:** <url>`, on its own line, with nothing after the URL. That skill tells you in chat what the page embeds and who can reach it, and none of that belongs in the description (Rule 17).

**Put the line above the decision-record fold, not at the very end.** The fold may already be in the description by now — it goes in as early as Step 4b and is rewritten whenever the ledger grows — and it owns the last position, because it is the block that keeps changing. Appending blindly at the end puts the diagram link *inside* or below a collapsed fold, where the one reader it exists for will not see it.

**Record the url and its update hash with the run state, because this step can run more than once.** Step 11 could not: it sat after the merge and was reached once. Step 8b sits on a cycle — Step 9's late verdict re-read sends a blocking verdict back to Step 6 branch 1, `fix-feedback` pushes, and Step 6 branch 3 returns through Step 8 to here. So a second visit is the ordinary shape of a run that took a review round, not an edge case.

**On a second visit, redraw the same page and append nothing.** Both halves matter and they fail in opposite directions. **Redraw**, because the round pushed code and the diagram drawn before it is now stale — which is the staleness this step exists to prevent, so skipping outright would trade a duplicate line for a wrong picture. **Onto the same page**, by passing `changes-diagram` the hash you recorded: it revises in place and the link holds, where a fresh invocation with no hash mints a second page on the self-hosted store and leaves the url in the description pointing at the older one. Then **append only when the description carries no `**Diagram:**` line** — after a redraw it already does, and that line is still correct because the url did not move. This is Step 4b's "this step is already done" and Step 8's "once and idempotently" applied to the one step that previously needed neither.

**It never fails the run and never holds the merge.** A diagram that errored, is unavailable or is not installed is one line and then Step 9. Do not retry it, do not draw it yourself, and do not wait on it — the merge does not depend on a picture.

Then go to **Step 9**. On `--merge false` that is where the run ends, so the diagram is attached to a merge request that is still open, which is when a reviewer can act on it.

## Next

Open `~/.claude/skills/autopilot/merge.md` for Step 9, on a held run and without a diagram too.
