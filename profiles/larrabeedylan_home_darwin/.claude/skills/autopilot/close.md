## Step 11: Close the Loop and Ping

When the PR merges, when a `--branch default` run has pushed, or when you stop for any reason:

**Do what is left yourself, before items 4 and 5.** Take each step that this run would leave to the user, an open `After merge` human step included:

- **You can do it here:** do it now. A command, a check, a log to read and the cleanup of what this run made are never the user's. Drop a step that nothing needs.
- **It waits for a result that comes within a day:** start one background command (`run_in_background: true`) that checks for the result and for its own deadline, and exits at the first of the two. Use a `Monitor` only for a wait under 30 minutes, because it stops then. Tick `close=in-flight:<what it waits for>`, and do the step when the command ends. A check that waits for an event with no date, such as the next release, is not a step: report it as not checked.
- **It is a hazard that Step 10c names**, in `~/.claude/skills/autopilot/deploy.md`: ask for permission by `~/.claude/skills/autopilot/asking.md`, and do it on a yes.
- **Only the user can do it**, because it needs their login, a secret value, their device or a decision: leave it to the user, and say in the report why you cannot do it.

This rule overrides none of these holds: `--autopilot false`, `--merge false`, an open `Before merge` step, **The re-auth gate**, and **Never remediate** in Step 10b. **A run that ends `failed` or `blocked` sends its closing ping at once** and waits for nothing first.

1. **Record it where the work lives — on every ticket the change covers, not just the one in the title.** Comment the PR URL and what shipped — **not the decision ledger**, which belongs in the description fold and must not be duplicated as a wall of text on the ticket as well. Anything noteworthy beyond those two is a line, not a section. A `--branch default` run has no PR, so record the pushed commit SHA and its forge URL instead. Work you deliberately did not do becomes its own ticket, linked back — never a buried bullet in a closing comment.

   <!-- profile-only: home -->
   **On this machine the rule above about work you did not do yields to `filing.md` beside this file, which decides whether that work gets a ticket, as for every other problem the run noted.** File what earns one now, on a run that stopped or failed too. The fix skill's close-out then reports it.

   <!-- end profile-only -->
   **The covered list comes from the items file's `ticket` field**, which Step 4b wrote with every identifier in it. Read it from there rather than from this context, which may have been compacted since. One identifier is the ordinary case and this step then reads exactly as it always did.

   **For each covered ticket, select `statusType`, `description`, `pullRequests` and `attachments` by name, and check whether the integration got there first.** The ticket is linked when the pull request's URL is in either list. An empty `attachments` proves nothing, because the link can show only in `pullRequests`. That integration is asynchronous, so a ticket unlinked on the first read may link a moment later — read it again before concluding it was missed. Where the pull request's URL is absent from both, attach it by hand. **An answer that the URL has "already been linked" is a success**: do not retry, and report the ticket as already linked. The answer does not prove who made the link, so claim it neither for this run nor for the integration.

   **Then name in the report which tickets the integration linked and which this run linked by hand.** That claim comes from what this run did, never from reading the ticket back: **an attachment carries no provenance** — measured here, where one ticket's integration-made attachment and another's hand-made one were identical in every field the API returns, same title and same url, with nothing marking which was which. So the only question a ticket can answer is *is this URL present*, and the only thing that knows *who put it there* is the run.

   **Read its `## Human steps` section in the same call, and list every open step in the report**, the `After merge` ones in full, as the user's to do where the rule above leaves them to the user. Confirm and tick by Step 1e in `~/.claude/skills/fix-linear/human-steps.md`. The `needs human` label stays while a box is open.

   **Once the change has landed, move each ticket it closes that is still open, however it got linked.** It closes a ticket named in the title, behind a closing word in the description, or in the commit of a `--branch default` run. Read that ticket's `statusType` again first, because the integration may move it a moment later. Where it is still not `completed`, move the ticket to its own team's completed state, by state type where the tool takes one, and read it back. Leave a `canceled` or `duplicate` ticket as it is. A ticket the change only contributes to keeps its state. **A change that has not landed moves no ticket.**

   <!-- profile-only: home -->
   **A ticket that this run filed or linked a blocker for keeps its state**, because it cannot be finished, or cannot run, until that problem is fixed. Name it in the report with its blocker. In the parent rule below, it counts as an open subtask, even when it reads `completed`.

   <!-- end profile-only -->
   **Then close a parent ticket that has no open subtask left.** Do this once the change has landed, Step 10b did not report the deploy as failed, and every covered ticket is settled. Find the Linear tools by keyword, as `~/.claude/skills/fix-linear/ticket.md` and `~/.claude/skills/fix-linear/human-steps.md` do. For each covered ticket whose `statusType` reads `completed`, whoever moved it:

   - **Ask for its parent by name.** A default read can leave the field out, and a reply without it is a failed read, never a ticket with no parent. With no parent there is nothing to close.
   - **Read the parent's `statusType` and that of every subtask, to the last page of the list.** `completed`, `canceled` and `duplicate` all count as closed.
   - **When every subtask is closed and the parent is open, move the parent to its own team's completed state**, by state type where the tool takes one, and read it back. A parent that is already closed gets no write: Linear closes it by itself where the team has that setting on.
   - **One open subtask closes nothing, and neither does a read that failed or stopped part way.** Linear can be set to complete every subtask left under a parent that is marked done, so a parent closed too early closes unfinished work.
   - **Then ask the same of the parent you closed**, until a ticket has no parent or its parent still has an open subtask.

   Name in the report each parent you closed, and each parent that a failed deploy, read or write left open, with the reason.

   **A change that has not landed closes no parent.** When its tickets are the only open subtasks of a parent, as they can be on a `--merge false` run, name that parent in the report as the user's to close after the merge, unless Linear closes it by itself.
2. **Attach the diagram only if Step 8b did not.** Normally it did, and this is one line saying where the link already is. The attach moved to **Step 8b**, before the merge, because `changes-diagram` derives its base from a branch and a working tree that Steps 9a and 10d both destroy. Two cases arrive here instead:

   - **A `--diagram true` amendment landed after Step 8b had passed.** The amendment table commits to honouring it even on a merged request, so honour it.
   - **A `--branch default` run.** The fix skill drew it; carry its link into the report and the ticket comment, since there is no description to append to.

   **On a run that has already merged, the base has to be supplied, and only one recipe is sound.** `changes-diagram` Step 2 documents it: the base is the merge commit's parent *and* the working tree has to be moved to the merge commit, because that skill reads the after-side of every diff from disk rather than from a ref. **Never improvise `<sha>~1..<sha>`** — a range satisfies `git diff` and is silently rejected by the `git show` that reads the before-side, so every file renders as added and the page is confidently wrong instead of absent. Append the link exactly as Step 8b does, bare, and let nothing here fail the run.
3. **Refresh the decision record — this is its last write, not its first.** The fold went into the description the moment the ledger had an entry, and has been rewritten at every boundary where it grew, so what this step owes is the entries from Steps 9 and 10: the verdict cleared at Step 9, the apply, a deploy signal that did not prove what it was meant to. **Has the ledger grown since the last write?** No means say so in one line and move on. Yes means one edit, replacing the existing fold whole. On a run whose first decision came after the last boundary, there is no fold yet and this is the first publish — which is the only case left where the record reaches a request that has already merged, and it is the case this step cannot help. An empty ledger publishes nothing and ticks `ledger=skipped:no unreviewed calls`. **Never post it as a comment**: if the description edit fails, say so in one line and carry the ledger in the report instead.
4. **Close the checklist.** One last `tick --publish`, against the identity recorded at the first publish so the link the user has open is the link that changes. Every item ends `done` or `skipped` **with a reason** — the renderer refuses a `skipped` item that carries none, and an item left `pending` on a finished run is the run telling the user it dropped something, which is exactly what the page is for. It should print `complete`; anything else names what the run did not finish. On `complete`, delete `~/.claude/pause-state/<repo>--<branch>.spec.md`, where each `/` in the branch is written as `-`, if a `--spec` run left one.
5. **Ping the user.** Invoke the `ping` skill with the `Skill` tool. This is the **closing** ping — the run's first ping already armed the session, and Step 4b already carried the pull request's link, so this is a report rather than an announcement or the first the user hears of the change request. **Pick the level from the outcome**: `failed` for a failed deploy or apply, `blocked` for a deploy waiting on a human, merged and unverified, or timed out, `ready` for a change request held unmerged under `--merge false`, otherwise `done`. At either threshold it is the message the user is guaranteed to read, so it carries what happened and whether anything is needed — a ping that says "done" wastes it. **It names every open human step**, `After merge` ones included, because nothing after this message does. **It carries Step 10b's verdict in Step 10b's own words**: deployed and verified, deploy failed, waiting on a human, or merged and unverified. "Merged" alone is the one word that reads as finished while leaving out whether the change is actually running. **A `--branch default` run says so in the ping**: the change is on the default branch, unreviewed, and already live. That is what the user chose, and it is also the single fact most worth knowing on a phone. **A run that held an infrastructure apply says that**, and on such a run it outranks everything else in the message: the plan is reviewed and not applied, applying it is theirs, and the change request looks finished while no infrastructure has moved. **`done` and `ready` send at either threshold**, so the closing ping reaches the phone at `warn` too. Under `--ping off` send none, and tick `close=done:no closing ping, pings are off`.
6. **Name any signal that did not prove what it was meant to.** Where Step 0b's reading of the deploy path did not match what Step 10b actually observed, say so in the report in one line — the path you expected, the path it took, and which check turned out not to answer *is this SHA running*. A signal that looks authoritative and is not is the thing most likely to make the next run report a deploy it never saw, so it is worth naming even on a run that ended confirmed.

### When to stop and ping instead of continuing

Escalate — ping with a level of `question` or `blocked`, saying precisely what you need — when the list below applies. Both levels send at either threshold:

- A thread needs a product or policy decision the code cannot settle.
- An infrastructure apply failed, or would destroy something.
- **The deploy failed, or could not be verified** (Step 10b). A change that merged and did not come up is the most urgent thing this skill can discover, and it is never something to fix unattended.
- A merge conflict needs judgment about intent rather than mechanics.
- The same thread has reopened `--max-rounds` times.
- A fix would require changing a repository this run cannot reach.
- A test fails for a reason you cannot explain, and retrying has not settled it.
- `require_human_approval` is true and no human has approved after the pipeline has been green for a long time.

**Three of those are a question now, not an end.** Where you need one decision and the run could carry straight on with the answer — a product or policy call from a thread, a merge conflict whose intent is unclear, an apply that *would* destroy something — raise an `AskUserQuestion` and wait, per **Asking mid-run**. An answer given in thirty seconds from a phone beats a run that stopped and has to be restarted from a cold session.

**The rest genuinely end the run**, because asking does not help: a failed deploy, a failed apply, a test failing for a reason nobody can explain, a thread that has reopened `--max-rounds` times, a repository this run cannot reach. Each of those needs the user to *look* at something rather than choose between two options, and a question pretending otherwise stalls on a worse surface than a ping. Ping and stop. `require_human_approval` with nobody having approved yet is neither — it is a wait, and Step 9 governs it.

Stopping is reserved for this list, and asking for this list and the Step 10c hazards. Everything else — surprising test failures, undecidable details, awkward trade-offs — gets the most defensible option, recorded, and the run continues.

## Next

When a fix skill handed the run over, its last step is still owed: do **Close Out the Run**, Step 7 in `~/.claude/skills/fix-linear/SKILL.md` or Step 6 in `~/.claude/skills/fix-freeform/SKILL.md`. Read that file again, because a summary can drop it. Otherwise the run ends here. A `--merge true` amendment on a held run opens `~/.claude/skills/autopilot/amend.md`.
