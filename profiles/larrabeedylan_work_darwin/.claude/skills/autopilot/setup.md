## Step 0: Resolve the Environment — do this before anything else

Nothing in this skill may hardcode a forge, a reviewer's name, or an artifact store. Read them:

```bash
~/.claude/scripts/skill-env.sh check
```

The values that matter here:

| Key | Used for |
|---|---|
| `forge`, `api_script` | Which API helper to call for every forge operation. |
| `change_request`, `change_request_short` | What to call the thing in everything you write and say. |
| `review_bots` | Whose threads are AI review feedback. |
| `review_job` | The CI job to re-run to request a fresh review. |
| `operational_bots` | Whose comments are plumbing and must never be treated as review feedback. |
| `iac_bot`, `iac_plan_marker`, `iac_apply_marker` | The infrastructure apply gate. |
| `require_human_approval` | Whether a bot approval alone may merge. |
| `artifact_store` | Where the diagram and the run checklist go. |
| `tasks_folder` | Which folder the run checklist is filed in, on a machine with a self-hosted store. Empty means no folder, never a name to invent. |
| `default_remote` | The remote to push to, and to delete the source branch from at Step 9a. |
| `fix_merge`, `fix_max_rounds` | This skill's two flags, when the invocation did not set them. |
| `fix_branch`, `fix_quick_description`, `fix_diagram`, `fix_review`, `fix_autopilot`, `fix_ping`, `fix_spec`, `fix_approve_plan` | The fix skill's flags. **On a hand-off, take these from the values the fix skill passed, not from here** — it already resolved them and the user may have amended one since. Read them here only on a direct invocation.

**Every one of these may be empty, and empty means "this machine does not have that".** An empty `review_bots` does not mean there is no review — it means you cannot identify the reviewer by name, so treat every unresolved thread that is not from an `operational_bots` account as real feedback. An empty `iac_bot` disables the apply gate entirely. An empty `review_job` means you cannot re-trigger a review and must say so rather than retrying something that does not exist.

Use `$(~/.claude/scripts/skill-env.sh get api_script)` for the helper path throughout. Run it with `help` before calling a subcommand — that prints every subcommand with the arguments it takes, generated from the script's own source, which is cheaper and more reliable than reading the script. **Do not assume a subcommand exists on both forges**, because the two helpers are not symmetric and the GitHub one is thinner.

## Step 0b: Work out how this change reaches production

**On a direct invocation where the shell does not stand in the repository that changes, leave this step until the fix skill hands the run back.** `implement.md` says when. Never ask for a checkout here: a run that changes no file needs none and never comes back.

Merging is not shipping, and the gap between the two is where an unattended run goes quietly wrong: the merge succeeds, the run reports success, and the change is sitting in a pipeline that went red twenty minutes later with nobody watching. So **before** the merge gate, not after it, work out what happens when this lands and what would prove it worked.

Do this **contextually, from the repository in front of you.** There is no list to match against here on purpose: repositories differ, the same repository changes, and a baked-in expectation is worse than none because it keeps passing after it has gone stale. You are establishing three things, and the third is the one that gets skipped.

1. **The trigger** — what fires when a commit lands on the default branch. The repo's own CI configuration is the first place to look, and the question is narrower than "what CI exists": *which jobs run on a push to the default branch*, as opposed to on a tag, on a schedule, or on a manual dispatch. A repo whose deploy runs on a tag does not deploy when you merge, and reporting that it did would be a lie with a green tick next to it.
2. **The target** — what the trigger actually changes. A job called `deploy` might roll a container workload, hand off to a GitOps controller, apply infrastructure, publish a package, upload a static build, or print a plan and stop. Read the job, not its name.
3. **The observable signal** — the thing you could point at afterwards and say *that proves the new code is running*. This decides whether verification is possible at all, and it has to be specific enough to check: a workload's running revision, a published version, a URL serving the new build, an apply marker. "The pipeline is green" is a signal about the pipeline, not about the deploy.

Then establish two facts about your own position, because both change what you are allowed to claim later:

- **Can this session observe that signal at all?** Credentials, a cluster context, a VPN, a registry token — any of them may be missing. Probe it now, read-only, rather than finding out after the merge. A session that cannot reach the deploy target can still merge; it just cannot afterwards say the deploy worked. Probe **every** tool the signal needs, not the first one: one expired credential often disables several commands at once, and a session that proves `gcloud` is dead still learns nothing about `kubectl` until it tries it. Probing one and assuming the rest pushes the discovery into Step 10b, which is exactly where it is too late to pick a different signal.
- **How long does it normally take?** Read that off the repository's own recent successful default-branch runs rather than inventing it. That number becomes the verification budget in Step 10b, and a budget guessed from nothing is either a false alarm or a watch that never ends.

Record all of it with the run state, and **say it in one line before the merge gate**:

> `On merge: deploy job on the default branch rolls the api workload; observable via the cluster, ~6 min typical.`

**"Nothing deploys" is a complete and common answer.** Libraries, config repos, dotfiles and most internal tooling do not deploy on merge. Record it, say it, and skip Step 10b — a run that invents a deploy to verify will eventually report a failure for something that was never meant to happen.

**"Nothing deploys on merge" is not the same as "nothing left to do."** Plenty of changes reach their target through a command somebody runs afterwards — a bootstrap or setup script, an `scp` and a remote install, a `make deploy`, a config pushed to a box. That is still the deploy, and **Step 10c runs it**. So when the trigger question answers "nothing", ask the follow-up before moving on: *is there a command that makes this change take effect, and can this session run it?* Record the command and whether this session can reach the target, exactly as you recorded the rest.

**Never carry an expectation you did not derive here.** If the deploy path is genuinely unreadable from the repository — a pipeline shelling out to an opaque internal script, a controller configured somewhere else entirely — then *that* is the finding. Record it as unknown and let Step 10b report the change as merged-but-unverified, rather than manufacturing a check that passes for the wrong reason.

On a `--merge false` run this line is still worth producing, and it is arguably worth more: it tells the user what pressing the button is going to set off.

**Step 0c comes next, before Step 0d sends a ping.** Open `~/.claude/skills/autopilot/budget.md`, read the quota, then come back here for Step 0d.

## Step 0d: Arm the Notifications — before the first unattended step

**Engaging autopilot is the gesture that says the user is walking away, so nothing may reach the unattended tail with their phone unarmed.** The one exception is a run at `--ping off`, below. Usually the run's first ping has already gone out when this step runs — a fix skill sends it at its own Step 0, carrying the run checklist URL and the run's ping threshold — and this step's job is then to confirm that rather than to send again. Where it has not, this step is the last place it can be.

Notifications are **opt-in per session** and the opt-in is a sent ping: `notify.py` writes `armed_at` only on a successful send, and until then it drops the session's notifications as `skip: session not armed`. Only a question, a permission prompt and a turn end that leaves a published plan unasked reach the phone unarmed (`notify_when_blocked`), and away mode skips the arming check. So an autopilot run that only pings at Step 11 arms the session *after the run is over*, which is the one moment the arming is worth nothing.

**So send one ping here when no fix-skill Step 0 sent the run's first ping**, via the `ping` skill with the `Skill` tool, once the run checklist exists. Level `progress`: the work is starting and continues. Pass the run's `--ping` value as `--info` or `--warn`: a ping that sets the threshold always sends, and `notify.py` appends the tracked checklist URL when the body lacks it. The body says what is being taken over and where the run will stop, because that is the thing the user wants to confirm as they leave:

> `Taking PLAT-3276 from here: open the MR, work the review, stop before the merge. Nothing needed unless I get stuck.`

That single send does both jobs — it tells them the hand-off happened, and it arms the session, at the run's threshold, for every automatic notification that follows.

**An armed session is not a reason to send nothing.** An `armed_at` from an earlier run says nothing about this run's checklist URL or this run's threshold, so the threshold flag sends the ping in an armed session too.

**On a hand-off and on a direct invocation, the send is the fix skill's, not this step's.** Both fix skills send the run's first ping at their own Step 0, on every run and in an armed session too, because their plan approval is the gate a user actually walks away from. A **direct** invocation reaches that Step 0 through Step 1, after the checklist exists; a ping sent here before Step 1 could not carry the checklist URL. Confirm it in one line and move on; sending anyway hands the user two announcements for one run. What this step still exists for is a **mid-run amendment** on work that no fix-skill Step 0 started, the moment it lands and before acting on its flags. A late `--ping` sends its own ping, per `amend.md`.

**Never arm when `--autopilot false`**, which is a rule about *this* skill and not about the run. There is no unattended tail here to notify about. It is not a reason for a fix skill to withhold its own Step 0 ping on an `--autopilot false` run: that run still has a plan gate, so it still arms, and both fix skills say so explicitly.

**Under `--ping off`, send nothing and arm nothing.** The user asked this run not to reach their phone. The fix skill's Step 0 already ran `~/.claude/hooks/notify.py --silence`. On a route that no fix-skill Step 0 started, run it here. Tick item 1 `arm=skipped:pings are off`. Never pass `off` to the `ping` skill: its Step 0 reads a lone `off` as a disarm.

**When a merge request for this branch is already open, this ping carries its URL.** That is the resumed and amended routes below: `/autopilot --merge` landing on work that is already pushed, or a run picking up the merge request an interrupted one left behind. Read it before composing the body — the forge helper's branch lookup answers it — and put the URL in the body, which discharges Step 4b's link ping as well. One that does not exist yet gets no placeholder and no promise; Step 4b sends the link the moment there is one.

**A failed send never fails the run.** A missing or unconfigured `~/.claude/notify.json` makes the ping a no-op, and the `ping` skill deliberately does not write `armed_at` on a failed send. Report what it said in one line and carry on — the work is not contingent on the notification.

**Then tick item 1 on the run checklist**, with the outcome rather than the intention: `done` on a send, `skipped` with the reason on a failed send. Where a fix skill's Step 0 sent it, the item is already ticked. An item ticked `done` on a send that never landed is worse than no item at all.

## Next

Open `~/.claude/skills/autopilot/implement.md` for Step 1 on a direct invocation. On a hand-off, open `~/.claude/skills/autopilot/commit.md` for Step 2, and `~/.claude/skills/autopilot/stack.md` first when the work is several requests.
