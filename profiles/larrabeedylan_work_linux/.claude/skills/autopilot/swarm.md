## Step 5b: The Review Swarm — launched with the watcher, not after it

When `--review` resolved to `true` or to a provider — off this machine's `fix_review`, or off the invocation, or off a mid-run amendment — invoke the `review-code` skill using the `Skill` tool **in the same turn that arms the monitor**, with no arguments, or with `--provider <list>` when `--review` named one — the branch is pushed, so its Local mode diffs exactly what the merge request contains.

Arm the monitor first and launch the swarm second, then yield once for both. Neither is a precondition for the other: CI and the forge's reviewer are already running on the push, and the swarm reads the diff from disk. Waiting for one before starting the other adds a full swarm's latency to a run whose entire purpose is to need nothing from anybody.

**Why an unattended run wants both reviews.** The forge's reviewer makes a single pass over the finished diff. The swarm attacks it from independent angles and then has a panel of skeptics try to refute every candidate finding, so what it reports has already survived a filter the bot never applies. Interactively that is a nice-to-have, because a human reads the diff before it lands. Here there is no such human: the review *is* the only thing standing between this run and the default branch.

The swarm's completion notification wakes you exactly as the monitor's does. When it is the swarm that woke you, its confirmed findings are a new source of review feedback — go to Step 6 and let them enter the loop where a bot's threads do.

**Two providers send two notifications, and the review has reported only after both.** `review-code` makes one report of them, so take no findings to Step 6 after the first. Leave the `review` item as it is: it names both runs, and it reads as finished only when both have ended.

**The swarm runs once per run, not once per round.** It reviews the diff as first pushed, and re-running it after every round would spend a fleet re-reviewing code it has already passed. **A size skip from the forge's reviewer adds no second swarm:** this swarm is the replacement Step 6 calls for.

**Where a round changed the shape of the change rather than patching it — a redesign, not a fix — a second pass is worth *offering*, and never launching.** Say in one line that the shape changed and that a re-run is available, then carry on with the round; the user answers or they do not. The flag authorised **one** swarm, and a second costs the same ~4M subagent tokens and quarter of a session window the first did, so the budget decision is theirs and not one of the calls the standing instruction hands you. The global `CLAUDE.md` carves budget out of *trust your judgment for everything after the code is written* for exactly this reason. This sentence used to read "one re-run is justified when…", and a run cited it to spend a second swarm nobody had asked for — the condition was real and the authority was never here.

**Never report a change request as ready while a review you commissioned is still running.** The user reads "green, mergeable, no reviewer configured" as "this is waiting on me" — and on a repository with no reviewer of its own they are right to read it that way. So they merge it, and the review's findings land afterwards with nowhere to go.

So while a review is outstanding: either say nothing about mergeability, or say in the same breath that it is not ready and why. One line is enough — *"holding this until the review I started comes back."* And never describe an absent reviewer without naming what is standing in for it and when that will report.

If `review-code` is not installed, record that in the run notes and continue on the forge's reviewer alone.

**An incomplete or failed review does not satisfy `--review`, and it blocks the apply and the merge.** A result with `complete: false`, a `run-codex.js` exit other than `0`, and a workflow that threw are all this case. Work any finding it did confirm, then continue the review with `/workflow-resume <run id>`: it keeps every reviewer that finished and runs the rest. With `shortVotes` above 0, start it again in full instead, because a finished reviewer left out a claim and a resume keeps that answer. Tick `review` in flight again with the id it prints. Neither is a second swarm: the flag bought one review, and it has not arrived. **When a usage limit caused it, pause per Step 0c**, and `/unpause` continues it after the reset. Never shrink the change, the scale or the provider list to get a review through. When it is incomplete a second time, escalate per Step 11. Only the user can waive the review.

**A Codex review that failed on a login fires The re-auth gate**, with `codex login` as the command. Once the user has logged in, continue that review with `/workflow-resume <run id>`: it is still the one the flag bought. **Never relaunch it on Claude unless the user asks**: which model reviews is the user's choice.

When `--review` resolves to `false`, skip this step in silence — do not mention the swarm you did not run, do not offer it, and do not treat the forge's reviewer as a lesser substitute in the run notes. It is the review this run was asked for.

## Next

When the watcher or the swarm wakes the run, open `~/.claude/skills/autopilot/review-loop.md` for Step 6.
