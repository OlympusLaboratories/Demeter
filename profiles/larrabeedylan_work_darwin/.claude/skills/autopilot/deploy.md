## Step 10b: Verify the Deploy

Runs once the change has actually landed on the default branch — by merge, or by a `--branch default` run's push. Skip it when Step 0b established that nothing deploys.

**The rule that carries this whole step: verify the new revision, not that something succeeded.** Every subtle post-merge failure has the same shape — something went green, about the wrong commit. A default-branch pipeline that passed for the commit before yours. A rollout that reported success because the manifest never changed. A GitOps application sitting Healthy on the revision it synced an hour ago. A mutable image tag that let the workload restart onto the same old image. Every one of those is indistinguishable from a good deploy if you are standing one step back from it.

So **every check is tied to the commit that landed.** Resolve that SHA once, and make each check answer *is this SHA what is now running* rather than *did a job pass*. Where a signal cannot be tied back to the SHA, say so and treat the result as unverified — not as confirmation.

Arm a `Monitor` in the turn the merge confirms. Never a sleep loop, never an in-turn poll, exactly as Step 5. Poll remote APIs no faster than every 60 seconds and bound the watch with the budget from Step 0b. **An expired `Monitor` is not the Timed out state below**: where the budget is longer than 30 minutes, re-arm at each expiry as Step 5 says, and keep the first deadline. **Every terminal state emits a line** — same reason as Step 5: a watch that only speaks on success is indistinguishable from a watch that died. Step 5's four rules about failure apply here unchanged, and the first two matter more on this watch than on that one: a failed poll emits rather than being swallowed by `|| true`, and the script is smoke-tested with a single pass before it is armed. A deploy watch that went silent because a tool is missing reports no deploy at all, which this step is required to treat as unverified rather than as success.

**Step 5's rule about the monitor's working directory applies here too, and it bites harder on this watch than on that one: Step 10d follows it.** This is the watcher most likely to still be alive when the worktree is reclaimed, so take the same `cd` to a path outside every repository, pass every file by absolute path, and pass `--repo` where the watch syncs a checklist — the `cd` otherwise points `reconcile` at the wrong repository and it says nothing about it.

Five terminal states, and the difference between the last three is most of this step's value:

| State | What it means | What to do |
|---|---|---|
| **Confirmed** | The signal names the commit that landed, and the target is healthy | Report it in the ping with the evidence, not just the word |
| **Failed** | The deploy ran and did not work — pipeline red, rollout stuck, workload not becoming ready, image pull failing, apply errored | **Ping immediately** with what failed and where to look |
| **Waiting on a human** | The deploy is gated: a protected environment, a manual job, an approval step | Ping with what to click. This is not a failure and must not be reported as one |
| **Cannot observe** | No access to the signal — no cluster context, no token, no VPN, or Step 0b recorded the path as unknown | Ping saying the change is merged and the deploy is **unverified**, naming the check a human should run |
| **Timed out** | The budget expired with no terminal answer | As cannot-observe: merged, unverified, and say how long you waited |

**Never report a deploy as successful because you could not watch it fail.** Cannot-observe and timed-out are not success. Collapsing either into "done" is the single outcome that makes this step worse than not having it, because the user stops checking on the strength of something that was never established.

### Never remediate — warn

A failed deploy gets a ping and nothing else.

- **No rollback, no revert, no re-deploy.** Reverting a merge is itself a production change, with its own blast radius, decided by something that has just demonstrated it does not understand the current state.
- **Never re-run a deploy job.** Step 7's retry classification is about CI jobs, which are expected to be idempotent. A deploy job is not, and a half-applied deploy run a second time can do what neither run would have done alone.
- **Never touch the runtime.** No restarting or deleting workloads, no scaling, no editing a live manifest, no forcing a sync.
- **Do gather evidence thoroughly**, since that is the part that actually helps: the failing job's log, the workload's recent events, the controller's sync status. The specifics go in the Step 11 report; the diagnosis goes in the ping.

### In a stack

Verify after **each** merge, not only after the last one. Every merge to the default branch fires its own deploy, so an intermediate failure is a real failure. **If an intermediate deploy fails, stop the stack** — do not merge the next change onto a default branch that is currently broken — and say that is why you stopped.

## Step 10c: Run the Deploy Yourself

Step 0b established whether a command is what makes this change take effect. If one is, and this session can reach the target, **run it.**

Do not end a run by handing the user a block of commands they could have watched you execute. This is the most common way an unattended run fails at being unattended, and the shape of the failure is particular: everything hard is already done, the report reads like completion, and the user discovers at the bottom that they have been given homework by something which had the credentials, the access and the authority to do the job. A merge is irreversible and this skill performs it without asking. A scripted, idempotent deploy is almost always *less* consequential than the merge that preceded it, so stopping short of it is backwards.

Run it when all of these hold, which is the normal case:

- Step 0b identified the command, and a read-only probe showed this session can reach the target.
- It is the repository's own documented deploy path, not one you composed for the occasion.
- It is idempotent, or this is its first run.
- It destroys nothing beyond what this change replaces.

Then verify per Step 10b, and report what you **ran** rather than what they should run.

**Ask first only for the specific hazards**: a step that interrupts other people, a one-way data migration, anything that spends money, or a target the change request never mentioned. **Ask with `AskUserQuestion` and wait for the answer.** Say exactly what you intend to run, inside the question. Never hand over the commands and call it a hand-off.

**Report the side effects, because they are the part the diff does not show.** A restarted service and what it dropped, a cache cleared, a window where something was unavailable. "Restarted the server; no sessions were live" is the sentence that makes a deploy auditable.

If the command fails, that is Step 10b's **failed** state: gather the evidence, ping, and change nothing else. Never remediate.

## Next

In a stack with a member left, take it by Step 10 in `~/.claude/skills/autopilot/stack.md`. Otherwise open `~/.claude/skills/autopilot/reclaim.md` for Step 10d when this run merged, or `~/.claude/skills/autopilot/close.md` for Step 11 when it did not.
