## Step 0: Resolve the Defaults

### Stand in the ticket's repository first

**Settle this before any other command.** The flags, the checklist and the first ping read the repository that the shell stands in, and `EnterWorktree` refuses every path while the shell stands in none.

Read the ticket that the invocation names, with the tool and the fields of Step 1d, in `~/.claude/skills/fix-linear/ticket.md`. Step 1d then uses this read. A failed read is never a ticket with no `Repo:` line. When the ticket cannot be read, report that and stop.

Take the first `owner/name` on the `Repo:` line of the description, because other words can follow it. Compare it, ignoring case, with the path of `git remote get-url origin`, which is `org/api` for `git@host:org/api.git`.

- **They match, or the shell stands in a repository and the ticket has no `Repo:` line**: go on to *Resolve the flags*.
- **The line names no repository**, such as `none, on the Pi`, **or there is no line and the shell stands outside every repository**: ask with `AskUserQuestion` which checkout to use, and always offer `Stop`. Never guess from the Linear project.
- **Anything else**: find the checkout of the ticket's repository.

Search the folder that this session started in. When the shell stands in another folder, `cd` back there first.

```bash
find . -maxdepth 4 -path ./Library -prune -o -path '*/.git/config' -print0 2>/dev/null | xargs -0 grep -HA2 -F '[remote "origin"]' | grep -iE '[:/]<owner/name>(\.git)?/?$'
```

Each line starts with the `.git/config` of one checkout.

- **One checkout printed, or one that the user chose**: run `cd <checkout>` in a command of its own, then `pwd` in the next call. When `pwd` shows that checkout, tell the user in one line where the run moved, and go on. Do not `cd` away before the worktree is entered.
- **Several printed**: ask with `AskUserQuestion` which one to use, and always offer `Stop`.
- **None printed, or `pwd` shows another folder: stop and create nothing.** Clone nothing. A session that started in one repository cannot enter a worktree of another, so print this message with its blanks filled in:

  > This session cannot move to a checkout of `<owner/name>`: I searched `<folder>`. I created nothing. Run `/fix-linear <TICKET_ID> <flags>` in a session started in that checkout, or in your home folder when the checkout is in it.

### Resolve the flags

```bash
~/.claude/scripts/skill-env.sh check
```

Read `fix_autopilot`, `fix_branch`, `fix_quick_description`, `fix_diagram`, `fix_review`, `fix_merge`, `fix_max_rounds`, `fix_ping`, `fix_spec` and `fix_approve_plan`, lay any flag the user passed over the top, and **write the ten resolved values down where you can still see them hours later**. `/autopilot` can amend any of them mid-flight.

Then state the resolution in one line before doing anything else, and add the checklist link to it once the page exists:

> `PLAT-3276 · branch new · full description · diagram · review by codex · autopilot, stopping before the merge · pings at warn · no spec questions · plan needs your approval · checklist: <url>`

A missing key, or a missing or malformed `~/.claude/environment.json`, is not an error: `skill-env.sh` carries working defaults in code.

**Name who reviews in that line**: the provider `--review` named, or `review_provider` for a plain `true`. Everywhere in this skill, a `--review` that names a provider counts as `true`. **On `--approve-plan true`, end it with `plan approved in advance`.**

**Under `--ping off`, silence the session now, before the checklist publish**, so no ping sent between the two can arm it:

```bash
~/.claude/hooks/notify.py --silence
```

From then on nothing reaches the phone, questions and permission prompts included, and every `ping` call prints `not sent`. `false` is the same value as `off`: write it down as `off`.

<!-- profile-only: home -->
**On this machine the ticket can decide `--review`.** When the invocation passes no `--review` and `fix_review` resolved `false`, record `--review` as `from the ticket`, write `review: from the ticket` in the resolution line, and seed the checklist without `--review`. **Decide `--review` from the ticket**, in `~/.claude/skills/fix-linear/context.md`, sets it. An explicit `--review`, in the invocation or a `/autopilot` amendment, always wins, and so does a `fix_review` of `true`.

<!-- end profile-only -->
### Publish the run checklist — before Step 1, not later

The checklist is the record of what this run still owes: **one published page, seeded from the resolved flags and updated in place as the run advances**. `~/.claude/skills/autopilot/checklist.md` owns the full contract, and `~/.claude/scripts/run-checklist.py rules` prints the guarantees. This step owes the first publish:

```bash
~/.claude/scripts/run-checklist.py template \
  --title 'TICKET_ID: <the change in a few words>' \
  --repo '<repository name>' --branch 'BRANCH_NAME' --ticket 'TICKET_ID' \
  --request-name "$(~/.claude/scripts/skill-env.sh get change_request)" \
  --branch-mode new > <items>.json
~/.claude/scripts/run-checklist.py publish <items>.json
```

Pass `--review`, `--diagram` and `--merge` for each of those flags that resolved true, and `--branch-mode default` on a `--branch default` run. **Pass `--claim` as well when `merge_claim_label` came back non-empty**, because the run then owes an item for its place in the merge queue. `publish` prints `url=`, `hash=` and `page=`.

**Record the url and the hash beside the ten flag values.** Every later write is an `--update` against that hash. Never publish plainly a second time: it mints a new link and leaves the one the user is holding frozen, and nothing reports it.

**Exit `3` means this machine has no self-hosted store.** Publish the rendered `page=` file with the **Artifact** tool instead, and make every later write a publish with the url it returns. Then run `~/.claude/scripts/run-checklist.py record <items>.json <url>`: it records the url, opens the page once and prints `url=`. The checklist is the one page a run opens; the plan and the diagram stay links on it. If neither store works, keep the local file, say so in one line, and carry on.

**Then tick each item in the same tool-call batch as the step that completes it**, with one command:

```bash
~/.claude/scripts/run-checklist.py tick <items>.json \
  plan=done 'implement=in-flight:the approved plan' --publish
```

**Never tick in a batch at the end**: a page caught up only at the finish was wrong for the whole run.

**Two later signals change what the page owes: a branch-mode escalation at Step 2b, and `--iac`**, which only its check 1 can resolve. Re-seed for either by that check's recipe, as an update against the recorded hash and never as a second plain publish. Never guess at a flag this step cannot know.

**A second branch in the same session is a second run, and owes a checklist of its own — unless it is a planned member of a stack or of a cross-repo sequence.** Those are one page with one stage per member, which the plan approval step seeds. For an unplanned branch, seed a new items file, publish it, and write to both pages from then on. The `Stop` hook holds the first turn end where the session stands on a branch that **no** tracked page claims.

### Autopilot is on unless it is switched off

When `fix_autopilot` resolves true, **the run ends at a pull request, not at a commit message.** Step 6 hands the run to `autopilot`, which owns the push, the pull request, the pipeline watch, the review rounds, and — when `--merge` is true — the infrastructure apply and the merge. **`--merge false` holds both.**

**Autopilot automates the *tail* and closes none of the gates in Steps 1 through 5.** A vague ticket still gets a question, and a plan still gets shown. Autopilot decides alone only after the code is written.

### `/autopilot` can amend the run at any point

`/autopilot <flags>` during this skill is an **amendment to this run**, not a new run and not a question to put back to the user. Apply it per *Amending a run in flight* in `~/.claude/skills/autopilot/amend.md`: change only the flags they named, leave every other flag at its **current** value, never the machine default, say in one line what changed and what it caused to happen now, and carry on from where you were.

A bare `/autopilot` in the *initial* invocation is redundant: strip it, apply any flags it carries, and say nothing about it.

### Arm the phone at Step 0, on every run

**Send one ping before Step 1, on every run, unless `--ping off`**: in a session that is already armed too, and under `--autopilot false`. Use the `ping` skill with the `Skill` tool, at level `progress`, once the checklist url exists: after `publish` or `record` prints `url=`, never in the publish's batch. Pass the resolved `--ping` value to the `ping` skill as `--info` or `--warn`: a ping that sets the threshold always sends, and the session keeps that threshold from then on. The body names the ticket and what is being done to it, and carries the checklist URL.

**Arm early, never at the `autopilot` hand-off hours later.** Until a ping succeeds, `notify.py` drops this session's notifications as `skip: session not armed`, except a question, a permission prompt and a turn end that leaves a published plan unasked, and a dropped one cannot be recovered.

**Under `--ping off`, send no ping.** Ignore the `next=` line the publish printed, which names the arming ping, and tick `arm=skipped:pings are off`. Never pass `off` to the `ping` skill: it reads a lone `off` as a disarm.

**Tick `arm` with the outcome**: `done` on a send, `skipped` with the reason on a failed send. **A failed send never fails the run**: report what it said in one line and carry on.

Strip a `/ping` token from the invocation. `/ping --info` or `/ping --warn` sets `--ping`, `/ping off` sets `--ping off`, and any other note, such as `/ping tell me when the plan is up`, is a body hint for the `ping` skill.

### Check the reviewer, when `--review` is on

When the review's provider includes `codex`, find out now whether it can run:

```bash
~/.claude/skills/review-code/run-codex.js check
```

Exit `3` with a login message is a dead credential: fire **The re-auth gate**, in `~/.claude/skills/fix-linear/re-auth.md`, with `codex login` as the command. On any other failure, give the user its message and carry on, with the review still owed. Never switch the review to Claude yourself: which model reviews is the user's choice.

## Next

Open `~/.claude/skills/fix-linear/ticket.md` for Step 1.
