---
name: fix-linear
description: Implement a Linear ticket — read it, plan it against the code, cut a feature branch and worktree, write the change, and, unless autopilot is switched off, push, open the pull request, work the review and merge. Use when the user names a ticket identifier such as ENG-123, says fix this ticket or pick up this issue, or runs /fix-linear; use fix-freeform instead when no ticket exists.
---

# Fix — Linear Ticket Implementation

Implement the changes required by a Linear ticket, and — unless you are told otherwise — take it all the way to a change request that is ready to merge.

**Parameter:** `$ARGUMENTS` — a Linear ticket identifier, plus optional flags.

| Argument | Env key | Effect |
|---|---|---|
| A Linear ticket identifier (`ENG-123`, `PLAT-3276`) | — | **Required.** The ticket to implement. |
| `--branch new\|default` | `fix_branch` | `new` cuts `<FIRST_NAME>/<TICKET_ID>` off the default branch in its own git worktree. `default` commits onto the repository's default branch, with no pull request. **Step 2** owns this, and three conditions can force `new` whatever the flag said. |
| `--quick-description [true\|false]` | `fix_quick_description` | `true` writes the description in the same turn, with no workflow. `false` runs the full four-persona debate, which yields the turn until the swarm reports. |
| `--diagram [true\|false]` | `fix_diagram` | Run `changes-diagram` and attach the published page to the pull request. |
| `--review [true\|false\|codex\|claude\|codex,claude]` | `fix_review` | Run the `review-code` adversarial swarm over this branch's diff, and feed its confirmed findings through `fix-feedback`. A provider name turns the review on and picks who reviews, and `codex,claude` runs both. Brackets and spaces are optional, as in `[codex]` or `[codex, claude]`. `true` uses this machine's `review_provider`. |
| `--autopilot [true\|false]` | `fix_autopilot` | `true` hands the finished implementation to `autopilot`, which pushes, opens the pull request, works the review and merges. `false` stops at the commit and the description, and nothing leaves this machine. |
| `--merge [true\|false]` | `fix_merge` | `autopilot`'s flag, forwarded. `false` drives the run to a green pipeline, a clean review and a ready pull request, then stops without merging. |
| `--max-rounds N` | `fix_max_rounds` | `autopilot`'s flag, forwarded. Review rounds with the same reviewer before escalating. |
| `--ping info\|warn\|off` | `fix_ping` | The session's ping threshold for this run. `info` sends every notification; `warn` sends only questions, permission prompts, failures, a quota pause and the run's closing ping. `off`, or `false`, sends nothing at all and silences the session, questions included. |
| `--spec [true\|false]` | `fix_spec` | `true` asks the user up to 5 questions, one at a time, after the investigation and before the plan. The plan and the change description then carry requirements with acceptance criteria. **Step 4** owns it. |
| `--approve-plan [true\|false]` | `fix_approve_plan` | `true` approves the finished plan without asking. The plan is still published and linked, and its open questions are still asked. **Step 4** owns it. |

**No default is written in this file.** They differ between machines, so **Step 0** reads them out of `skill-env.sh`, and a flag in the invocation overrides them. A bare flag means `true`: `--diagram` is `--diagram true`.

**`--review` takes what follows only when it is one of its values**, so `--review PLAT-123` is a bare `--review`.

Parse the flags out of `$ARGUMENTS` **first**; whatever remains is the ticket identifier. If nothing remains, ask the user for the ticket ID and stop.

## Step 0: Resolve the Defaults

```bash
~/.claude/scripts/skill-env.sh check
```

Read `fix_autopilot`, `fix_branch`, `fix_quick_description`, `fix_diagram`, `fix_review`, `fix_merge`, `fix_max_rounds`, `fix_ping`, `fix_spec` and `fix_approve_plan`, lay any flag the user passed over the top, and **write the ten resolved values down where you can still see them hours later**. `/autopilot` can amend any of them mid-flight.

Then state the resolution in one line before doing anything else, and add the checklist link to it once the page exists:

> `PLAT-3276 · branch new · full description · diagram · review by codex · autopilot, stopping before the merge · pings at warn · no spec questions · plan needs your approval · checklist: <url>`

A missing key, or a missing or malformed `~/.claude/environment.json`, is not an error: `skill-env.sh` carries working defaults in code.

**Name who reviews in that line**: the provider `--review` named, or `review_provider` for a plain `true`. Everywhere below, a `--review` that names a provider counts as `true`. **On `--approve-plan true`, end it with `plan approved in advance`.**

**Under `--ping off`, silence the session now, before the checklist publish**, so no ping sent between the two can arm it:

```bash
~/.claude/hooks/notify.py --silence
```

From then on nothing reaches the phone, questions and permission prompts included, and every `ping` call prints `not sent`. `false` is the same value as `off`: write it down as `off`.

<!-- profile-only: home -->
**On this machine the ticket can decide `--review`.** When the invocation passes no `--review` and `fix_review` resolved `false`, record `--review` as `from the ticket`, write `review: from the ticket` in the resolution line, and seed the checklist without `--review`. **Decide `--review` from the ticket**, under Step 3d, sets it. An explicit `--review`, in the invocation or a `/autopilot` amendment, always wins, and so does a `fix_review` of `true`.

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

Exit `3` with a login message is a dead credential: fire **The re-auth gate** in Step 5, with `codex login` as the command. On any other failure, give the user its message and carry on, with the review still owed. Never switch the review to Claude yourself: which model reviews is the user's choice.

## Step 1: Identify the User and Ticket

### 1a. Get the user's first name

```bash
git config user.name
```

Extract the **first name** (the first word, lowercased) and store it as `FIRST_NAME`.

### 1b. Validate the ticket ID

Store what remains of `$ARGUMENTS` once the flags are stripped, trimmed and uppercased, as `TICKET_ID`. If it does not match a pattern like `TEAM-123`, warn the user and stop.

### 1c. Compute the branch name

The target branch name is `FIRST_NAME/TICKET_ID`, such as `dylan/ENG-123`. Store this as `BRANCH_NAME`.

The identifier must survive into the branch name literally: the forge integration matches it there, or in the pull request title, to link the pull request to the ticket. A link that never forms leaves the ticket in its pre-review state after the merge, with nothing reporting it.

**The branch name carries exactly one identifier, so it links this ticket and no other.** It structurally cannot carry a second, and widening it is not the answer. For several tickets, **`autopilot` Step 4b owns what those further tickets are owed, and its Step 11 owns checking they got it**, in `~/.claude/skills/autopilot/open.md` and `~/.claude/skills/autopilot/close.md`.

### 1d. Confirm the ticket is still work to do — before the worktree exists

A completed or canceled ticket is not a change to implement, so settle this before Step 2 spends a branch and a worktree.

Load `mcp__claude_ai_Linear__get_issue` via `ToolSearch` (query: `select:mcp__claude_ai_Linear__get_issue`) and call it with `id: TICKET_ID`, `includeRelations: true` and a narrow selection:

```
fields: ["id", "title", "description", "status", "statusType", "completedAt", "canceledAt", "url", "attachments", "relations"]
```

Then list its subtasks with `mcp__claude_ai_Linear__list_issues` and `parentId: TICKET_ID`. **When `ToolSearch` finds nothing for a Linear tool name in this file, the connector has renamed it**: search by keyword, such as `+Linear issue`, and follow the schema of the tool whose description matches the job.

**Read `statusType`, never `status`**: `status` is the team's own display name for the column, while `statusType` is a fixed enum (`backlog`, `unstarted`, `started`, `completed`, `canceled`, `triage`). **`attachments` is where the closing pull request lives**, as a `title` and a `url`.

**A `Repo:` line in the description that names another repository — stop here.** Compare it with the path of `git remote get-url origin`, which is `org/api` for `git@host:org/api.git`, ignoring case. On a mismatch, create nothing: name the ticket's repository and its checkout, usually a folder beside this one's main checkout, and print `/fix-linear <TICKET_ID>` to run in a session started there. Do not carry on in that folder yourself: a session can only enter a worktree of the repository it started in.

**`statusType` of `completed` or `canceled` — do not proceed to Step 2.**

Verify the claim from the repository. A squash merge leaves `git merge-base --is-ancestor` false, so grep the log for the identifier, with `DEFAULT_BRANCH` from Step 2a:

```bash
git fetch origin <DEFAULT_BRANCH> --quiet
git log origin/<DEFAULT_BRANCH> --oneline --grep='<TICKET_ID>'
```

Then report, in one short block:

- the status and `statusType`, and the `completedAt` or `canceledAt` date,
- every attachment's title and url — the pull request that closed it,
- the landed commit where the grep confirms one, or a plain statement that none could be confirmed.

**An unconfirmed merge is not evidence of an open ticket.** The work can land with no identifier in its subject, ship from another repository, or be canceled. Let the state field stand; never upgrade a silent grep into permission to carry on.

Then ask with `AskUserQuestion` — options `Stop` and `Work it anyway`. **A completed ticket whose implementation deviated from its acceptance criteria reads exactly like an unfinished one**, and a second run would "fix" the deviation back.

**An open ticket that has subtasks is not worked itself.** List the subtasks with their state, name the first open one that nothing blocks, and ask with `AskUserQuestion` — options `Stop` and `Work it anyway`. When every subtask is closed, say that only closing this ticket is left.

**An open ticket that blocks this one decides where the work starts.** Its own `Repo:` line says which repository it is in, and no line means this one.

- **In this repository, with a branch on `origin`:** that branch is `BASE_BRANCH` in Step 2. Say so and carry on. Find it with `git ls-remote --heads origin '*<BLOCKING_TICKET_ID>'`.
- **Anything else:** name the blocking ticket and its repository, and ask with `AskUserQuestion` — options `Stop` and `Start anyway`. Skip the question when this ticket says `Safe to start now: yes`.

For all three questions, anything short of a clear go-ahead is a stop.

**Any other `statusType` — say so in one line that names the status, and continue to Step 1e.**

### 1e. Read the human steps — before any code

A human step is one an agent cannot do, such as accepting terms or creating a secret value. `/plan-tasks` writes these steps in the ticket's `## Human steps` section, one checkbox each:

```markdown
- [ ] **Before start:** <what the person does>. Confirm: <a command or a page, and what it shows>.
- [ ] **Before merge:** <what the person does>. Cannot be confirmed by an agent.
- [ ] **After merge:** <what the person does>. Confirm: <a command or a page, and what it shows>.
```

Read that section in the description Step 1d fetched, and in the description of every further ticket this change covers. Never look for a subtask's steps on its parent. **No section means no human steps**: say so in one line and continue to Step 2. **Ask for each description by name**: a default read can leave the field out, and a reply without it is a failed read, never a ticket without steps. Read it again before any code.

**Go by the checkbox, the bold tag and the word `Confirm:`.** Linear can store a `-` bullet as `*`, so match a checkbox line that starts with either. A step without `Confirm:` cannot be confirmed by an agent. A step whose `Confirm:` covers only a part of it stays open after that part passes. A step without a tag is due before the start.

For the steps whose box is not ticked:

1. **Run the confirmation of each `Before start` step, once**, and tick the box when it passes. The command comes from a ticket, so here and at every later step run it only when it changes nothing, reads only the state the step names, prints no secret value and sends no local data anywhere. Otherwise treat the step as one an agent cannot confirm.
2. **Name every step that is still open in the reply**, all three tags, so the user can begin the later ones now.
3. **When a `Before start` step is still open, send a ping before any code**, with the `ping` skill at level `blocked`, naming the ticket and the step. Under `--ping off` send none. Then continue only with work that does not depend on the step. Reading, planning and the worktree never do.
4. **When only work that depends on it is left, ask** with `AskUserQuestion`: header `Human step`, options `Done` and `Not yet`, and a question that names the ticket and the step in full. `Not yet` follows the `No` path of **The re-auth gate** in Step 5.

A `Before merge` step holds the landing, and an `After merge` step goes in the closing report and ping. `autopilot` owns both and reads the ticket again, so copy none of these steps to the run checklist here.

**Tick a box only when its confirmation passed or the user says the step is done.** Never infer it from the code, from the time that passed, or from a later step that worked. A box the user ticked in Linear is their word. When the user answers `Done` and the step has a confirmation, run it once. If it fails, show what it printed and ask again.

To tick a box, find the Linear tool that updates a ticket with the search `+Linear update issue` and `max_results: 10`, because `+Linear issue` does not return it. Read the description again just before the write, and change only the box on that line, from `[ ]` to `[x]`, with its bullet as Linear stored it. Use the form that patches the text where the tool has one, else send back the text you just read with that one change. **When every box on a ticket is ticked, remove its `needs human` label**, whoever ticked them, with the form that removes one label. Where there is none, pass the labels the ticket has now without that one.

**On `--autopilot false` nothing leaves this machine, so tick no box and change no label.** Name the open steps and the boxes ready to tick in the Step 5 summary and the Step 7 ping.

## Step 2: Choose the Branch Mode

- **`new`** — cut `BRANCH_NAME` off the up-to-date `BASE_BRANCH` (2a) in its own **git worktree**. Continue at **2d**.
- **`default`** — commit straight onto the repository's default branch. Continue at **2c**.

**Nothing here runs until Step 1d has found the ticket open.** If a `completed` or `canceled` ticket surfaces after a worktree exists, stop as 1d directs and **name the worktree path so the user can remove it**. Never remove it yourself.

**No-worktree fallback.** If `git worktree list` errors, the repo cannot host worktrees: read `~/.claude/skills/fix-linear/fallback.md` and follow it in place of Steps 2d and 2e. No flag selects it.

### 2a. Determine the default branch

```bash
git symbolic-ref refs/remotes/origin/HEAD 2>/dev/null | sed 's@^refs/remotes/origin/@@'
```

If that fails, fall back:

```bash
git branch -r | grep -E 'origin/(main|master)$' | head -1 | sed 's@.*origin/@@'
```

Store the result as `DEFAULT_BRANCH`. **`BASE_BRANCH`, where the work starts, is that same branch**, unless Step 1d or the note in 2e names the branch of a predecessor that has not landed.

### 2b. Run the escalation checks — all three, before the first edit

Run all three even when the user passed `--branch default` explicitly. When one fires, switch to `--branch new` and **announce it in one line naming the reason** — "Escalating to a feature branch: the change touches `*.tf`" — then continue at 2d. **Escalate too when `BASE_BRANCH` is not `DEFAULT_BRANCH`**: a commit on the default branch cannot build on work that has not landed there.

**1. The change touches Terraform. This is a safety rule, not a preference.**

```bash
ls atlantis.yaml atlantis.yml 2>/dev/null
git ls-files '*.tf' '*.tfvars' | head
```

Escalate if the planned change will touch any `*.tf` or `*.tfvars` file, or if the repo carries an `atlantis.yaml` / `atlantis.yml`. Atlantis posts its plan on the **pull request**, where a human reads it before the apply, and a commit straight onto the default branch skips that review. No "it is a one-line change" makes that acceptable, and the user cannot waive it with a flag. If you cannot yet tell whether this change reaches the repo's `*.tf` files, leave the question open and settle it in the plan (Step 4) — never by starting to edit and seeing what happens.

**When this check answers yes, the run owes an apply.** Re-seed the checklist here, with every flag it was last seeded with plus `--iac`, as an update against the recorded hash:

```bash
~/.claude/scripts/run-checklist.py template <every flag the page was last seeded with> --iac \
  --carry <items>.json > <items>.next.json
mv <items>.next.json <items>.json
~/.claude/scripts/run-checklist.py publish <items>.json --update <hash>
```

**`--carry` is not optional.** Without it the re-seed un-ticks everything already discharged and drops `plan_page`, every stage's repository and every step `add` put on the page. **Write to a second file and move it over**: a redirect onto the file `--carry` reads empties it first. **Pass `--stack` again if the page has stages**, with the same members, or `--carry` refuses.

**Pass `--iac` whatever `--merge` resolved to.** With `--merge` it seeds the `apply` item Step 8 in `~/.claude/skills/autopilot/apply.md` discharges; without it, it marks the hand-over as unapplied.

**Where this check left the question open for the plan**, the re-seed goes in the same batch as the plan tick at Step 4. Never pass `--iac` on a guess: an `apply` item the run never applies has to be cleared with `skipped:<reason>`.

**2. The default branch is protected.** Detect this **before** committing.

```bash
$(~/.claude/scripts/skill-env.sh get api_script) help
```

`help` prints every subcommand the script has, each with its arguments, and needs no token. If that list includes one reporting protected refs (`protected-refs`), call it with the project path URL-encoded (`group%2Fsubgroup%2Frepo`, derived from `git remote get-url origin`) and look for `DEFAULT_BRANCH` in the result. **If the script carries no such subcommand, the call fails, or no token is configured, you cannot answer the question from here — escalate rather than guess.**

**3. The working tree already has unrelated uncommitted changes.**

```bash
git status --porcelain
```

If the tree is dirty with work that is not yours, escalate: the worktree gives you a clean tree and leaves theirs untouched. Never stash or discard it to clear this check — that is Important Rule 2.

**Escalation is one-way within a run.** Once a check has fired, `--branch default` is off the table even if the user restates the flag: explain why rather than complying. Only the dirty-tree check can clear: when the user commits or stashes their own work, re-run `git status --porcelain`, and `default` is available again.

**An escalation that fires once planning has begun also moves the saved `--spec` file to the new branch's name**, when this run has written one, whether it holds the answers or the approved block. Run it before 2d, while the session is still outside the worktree:

```bash
mv -f ~/.claude/pause-state/<repo>--<old branch>.spec.md \
  ~/.claude/pause-state/<repo>--<new branch>.spec.md
```

Write each `/` in both names as `-`, and name the new path in the pause state's `next_action`.

Record which checks fired, for the summary and the commit context.

### 2c. `--branch default` — work on the default branch

There is **no pull request**: say in one line that there will be nothing to review. Then confirm you are actually on the default branch:

```bash
git rev-parse --abbrev-ref HEAD
```

- **If HEAD is `DEFAULT_BRANCH`**, bring it up to date without creating a merge commit:
  ```bash
  git fetch origin <DEFAULT_BRANCH> --quiet
  git merge --ff-only origin/<DEFAULT_BRANCH>
  ```
  If the fast-forward is refused, stop and tell the user what is there — do not resolve it with a merge commit on their default branch.
- **If HEAD is some other branch**, stop and ask which they meant, and never switch branches under the user silently. If they answer "the branch I am on", continue here with that branch in place of `DEFAULT_BRANCH` — the protection check in 2b still applies to it.

Then go to Step 3. An autopilot run ends at Step 4a in `~/.claude/skills/autopilot/open.md` with a pushed default branch and no pull request.

### 2d. Check whether you're already set up

```bash
git rev-parse --abbrev-ref HEAD
```

If the current branch already matches `BRANCH_NAME` (case-insensitive), fetch and merge the latest base branch, then skip to Step 3:

```bash
git fetch origin <BASE_BRANCH> --quiet
git merge origin/<BASE_BRANCH> --no-edit
```

If the merge has conflicts, stop and tell the user.

### 2e. Create and enter the worktree

> **The base branch is not always the default branch, and only the ticket knows.** When the ticket looks like part of a stack — an open blocking ticket in this repository from Step 1d, a title carrying the `PR<n>` prefix, a parent that sequences PRs — **fetch the ticket (Step 3a) and its siblings (Step 3f) first**. Before assuming a named predecessor is unmerged, grep `git log origin/<default>` for its ticket ID rather than trusting `git merge-base --is-ancestor`, which a squash merge leaves false. If it landed, the default branch **is** the right base. **A predecessor in another repository is never the base**, and this log cannot show it: its ticket's state says whether it landed.

Set `WORKTREE_PATH` to `.claude/worktrees/<BRANCH_NAME>` (relative to the repo root). Run these commands from the **main repo root**.

1. Fetch the latest base branch:
   ```bash
   git fetch origin <BASE_BRANCH> --quiet
   ```
2. Check whether a worktree for this branch already exists:
   ```bash
   git worktree list --porcelain
   ```
   If `BRANCH_NAME` (or `WORKTREE_PATH`) is already listed, **enter it** with the `EnterWorktree` tool (`path:` = that worktree's path), merge `origin/<BASE_BRANCH>` (`--no-edit`), then skip to Step 3 — its dependencies are already installed, so skip Step 2f too.
3. Check whether the branch already exists locally or on the remote:
   ```bash
   git branch --list <BRANCH_NAME>
   git branch -r --list origin/<BRANCH_NAME>
   ```
4. **If the branch exists** (locally or remotely) but has no worktree, add a worktree on it:
   ```bash
   git worktree add <WORKTREE_PATH> <BRANCH_NAME>
   ```
   Then call `EnterWorktree` with `path: <WORKTREE_PATH>`, and merge in the latest base branch:
   ```bash
   git merge origin/<BASE_BRANCH> --no-edit
   ```
   If the merge conflicts, stop and tell the user.
5. **If the branch does not exist**, create it in a fresh worktree off the up-to-date base branch:
   ```bash
   git worktree add --no-track -b <BRANCH_NAME> <WORKTREE_PATH> origin/<BASE_BRANCH>
   ```
   Then call `EnterWorktree` with `path: <WORKTREE_PATH>`.

**When `BASE_BRANCH` is a predecessor's branch, this change is its successor in a stack.** Open the change request against `BASE_BRANCH`, and merge it only after the predecessor's, as Step 9a in `~/.claude/skills/autopilot/merge.md` and Step 10 in `~/.claude/skills/autopilot/stack.md` describe. Keep `--no-track`: a branch that tracks the predecessor's reads as finished once that one is deleted, and `wtclean` then deletes it.

Then confirm to the user which worktree and branch they are now in. Every later step runs inside it.

> **Cleanup is manual**: once the branch is merged or abandoned, the user runs `git worktree remove <WORKTREE_PATH>`. See `WORKTREES.md` in the Demeter repo.

### 2f. Install dependencies

**Install dependencies without asking.** A fresh worktree has none, and lint, tests and type-check all need them. Detect the project's package manager from files present in the worktree and run its install command now, on any run, with autopilot on or off.

- `package-lock.json` → `npm install` · `yarn.lock` → `yarn` · `pnpm-lock.yaml` → `pnpm install` · `bun.lockb` → `bun install`
- `uv.lock` → `uv sync` · `poetry.lock` → `poetry install` · `requirements.txt` → `pip install -r requirements.txt`
- `go.mod` → `go mod download` · `Gemfile` → `bundle install` · `Cargo.toml` → `cargo fetch`

If several match, prefer the one matching the lockfile present. If none match, note that dependencies are not installed and continue. If the install fails on a dead credential, **Step 5's re-auth gate** fires. Note any other failure in one line and continue.

**Trust the worktree's mise config before the install, without asking.** If the worktree root has `mise.toml` or `.mise.toml`, run `mise trust <absolute path>` first. Later, when a command fails with `Config files in <path> are not trusted` and `<path>` is inside the run's worktree, run `mise trust <path>` and rerun it. That is neither the re-auth gate nor a failure to note.

**Never judge an install by a piped command's exit code.** `pnpm install 2>&1 | tail -25` exits with `tail`'s status, so a hard failure reports success. Run the installer bare, or check `${PIPESTATUS[0]}`.


**The isolation guard judges a command's shape as well as its paths.** Each entry below is a measured refusal and its remedy. Measure a command rather than predicting a refusal from this list.

**It refuses `cd … && cat > file <<'EOF' … EOF` and any pipe-plus-`$PIPESTATUS` one-liner.** Use the Write and Edit tools on files, and run linters and test binaries bare so their real exit code surfaces.

**A `cd` to an outside path plus a pipe runs when the command names no `git`.** `cd /tmp && ~/.claude/tools/forge-watch/watch.sh <owner> <repo> <n> | grep -E "TERMINAL|REVIEW "` runs from inside a worktree, and `cd <the shared checkout> && git status` is refused.

**Work in a second repo with `git -C <abs path>`.** `cd ~/other-repo && git status` is refused ("changes directory to a location computed at runtime before running git"). `git -C /Users/…/other-repo status` and `git -C <repo> worktree add -b <branch> <path> origin/main` are accepted, and so are Read, Edit and Write on absolute paths there. Ask the user early whether to drive the second repo in this session or leave it as a follow-up. **Give that repo the Step 4 freshness check before you read anything in it.**

**A `for` loop and a compound `A; echo ---; B; echo ---; C` are refused**, even when they never touch git. Issue separate plain calls, batched into one message. `terraform -chdir=<abs path>` is accepted.

**No single construct is the trigger: a `git` command is refused on the whole command's static complexity.** **Accepted** from inside a worktree: `git fetch origin main --quiet` and `git merge-base HEAD origin/main` as two lines of one call, or joined by `;`; `git --no-pager diff --name-status origin/main -- . | grep -c .`; a lone `DEFAULT_BRANCH=$(git symbolic-ref … | sed …)` capture; and `A=$(git rev-parse HEAD); echo hello`. **Refused** with *names git in a form too complex to verify*: `A=$(git rev-parse HEAD); echo "$A"`, and three `;`-joined `$(git --no-pager diff …)` captures. So the newline decides nothing: a plain two-line `git` body runs. **Do not read that as "the substitution is the trigger", and do not read it as a sufficient trigger either**: a long heredoc naming no `git` is refused, and so is every `zsh -ic '…'`. Use separate calls, batched into one message when they are independent.

**The guard reads the command's *text*, not only its paths, so a heredoc body that merely mentions `git` is refused.** Piping one into `~/.claude/scripts/github-api.sh` or `~/.claude/hooks/notify.py` fails with *feeds &lt;script&gt; text naming git in a plain command*. **Redirect from a file instead**, written with the Write tool: both scripts read stdin.

**A redirect's path operand must be written out literally.** `S=<dir> && ~/.claude/scripts/github-api.sh help < $S/f1.md` is refused with *names git in a form too complex to verify*, because the script's filename carries the word. With the path spelled out it runs. The assignment is not the trigger and neither is the redirect, and a variable passed as a *positional* argument runs.

**Setting `HOME` is refused in every form.** The `HOME=<scratch> <cmd>` prefix, the `env HOME=<scratch> <cmd>` prefix and an `export HOME=<scratch>` line all answer *this command sets HOME, injecting git configuration whose effect on where git writes can't be verified*. Do not hide the assignment in a wrapper script. Leave the worktree with `ExitWorktree`, by the installer bullet in Step 5.

## Step 3: Fetch the Linear Ticket

### 3a. Fetch by identifier

Use `mcp__claude_ai_Linear__get_issue` with `id: TICKET_ID` and `includeRelations: true`. It returns the full issue, with its relations and the **`parent`** field. Step 1d already settled the ticket's state, so do not re-litigate it here.

**`get_issue`'s default response omits `parentId` entirely**, even with `includeRelations: true`. Make a second call passing `fields: ["id", "title", "parentId", "projectId"]` before concluding a ticket is parentless. A project-level PR stack (siblings sharing the `PR<n>` title prefix with no shared parent) needs `list_issues` with `project:` rather than `parentId:`.

**Record now whether the issue has a parent, and its identifier.** Step 3f is mandatory either way.

### 3b. If not found

Tell the user the ticket could not be located and ask them to provide the ticket title and description manually.

### 3c. Fetch ticket comments

Fetch all comments on the ticket. Find the tool with `ToolSearch`, trying these queries in order until one returns it:
1. `select:mcp__claude_ai_Linear__list_comments`
2. `select:mcp__claude_ai_Linear__get_comments`
3. `+Linear comment`

Call it with the issue ID. If none is available, tell the user that comments could not be fetched.

### 3d. Display the ticket

Display a brief summary:
> **TICKET_ID: Title**
> Priority: ... | Status: ...
> Description (first ~3 sentences or 200 chars)

Restate Step 1d's verdict beside the status. **If Step 1d did not run, do it in full now, before Step 3e**, and name any existing worktree's path in the stop. Do the same with Step 1e.

If comments were fetched, display ALL of them below the summary, because they often carry decisions that shape the implementation:
> **Comments** (N total):
> - **Author** (date): comment body (first ~2 sentences or 150 chars each)

<!-- profile-only: home -->
### Decide `--review` from the ticket

Run this only when Step 0 recorded `from the ticket`. Read the labels and the priority from the Step 3a result, or call `get_issue` again with `fields: ["id", "labels", "priority"]` when either key is absent. Priority 0 is No priority, 1 Urgent, 2 High, 3 Medium and 4 Low. Compare label names without case, treat a space, a hyphen and an underscore alike, and drop a group prefix first: `Risk › high risk` is `high risk`.

**A ticket with no labels, or only `needs human`, or with No priority and no `complex` label, is unclassified: label it first.** List the team's labels with `mcp__claude_ai_Linear__list_issue_labels`, loaded through `ToolSearch`. Tell the implementer at Step 4 to put in the plan's `decisions` the labels the ticket should carry, from that list only and read against the code, and a working priority when it has none, which is never written to the ticket. Decide once the plan is approved, on the ticket's labels plus the approved ones, and on its priority or the approved working one.

On the Step 3e path no plan approves labels, so an unclassified ticket gets `--review false`: say why in the result line, and write no labels.

**Apply these rules in order. The first match sets `--review true`:**

1. The ticket has the label `complex`.
2. The ticket has the label `high risk`, and its priority is High or Urgent.
3. The priority is Medium, and the ticket has both the labels `high risk` and `bug`.

No match sets `--review false`. State the result in one line with the rule that fired:

> `review: true · rule 2 · high risk at High`

**The result replaces `from the ticket` in your notes and is the run's `--review` from then on.** When it is `true`, the user's standing request for one swarm, run Step 0's **Check the reviewer**, then re-seed the checklist by Step 2b check 1's recipe, adding `--review` to every flag the page was last seeded with, and pass it in every later re-seed. Never hand `from the ticket` to `autopilot`: if it is still unset at Step 6, decide it there.

**For an unclassified ticket, add the approved labels after the approval tick.** Call `mcp__claude_ai_Linear__save_issue`, loaded through `ToolSearch`, with `id: TICKET_ID` and `addLabels`. Never pass `labels`: it replaces the whole set. Write no other field. On `--autopilot false` nothing leaves this machine, so name the labels in the Step 5 summary instead.

<!-- end profile-only -->
## Step 3e: Detect "address PR comments" tickets

Check if the ticket is about **addressing comments or feedback left on a pull request**: its title or description mentions "address comments", "address feedback" or "follow up" on a pull request/PR, or its description links to a pull request on GitHub.

If the ticket matches this pattern:
1. Extract the PR URL from the description.
2. **Invoke the `fix-feedback` skill** using the `Skill` tool, with that URL as the argument.
3. After it completes, skip Steps 4 and 5.
4. Under `--spec true`, say in one line that the flag does nothing on this ticket. Under `--approve-plan true`, say the same: there is no plan to approve.
5. Proceed directly to Step 6.

Otherwise continue to Step 3f.

## Step 3f: Load Parent and Sibling Context (MANDATORY for subtasks)

**This step is not optional and must not be skipped.** A subtask implemented without its parent and sibling context is a failure of this skill even when the code itself is correct.

**If the issue has NO parent:** read the title and description of every ticket it is blocked by or blocks, from the Step 3a relations. Then state explicitly to the user — "This ticket has no parent; its context comes from its spec and N related tickets" — and continue to Step 3g, which loads the spec.

**If the issue HAS a parent, you MUST load all of the following before planning:**

1. **Parent ticket** — call `get_issue` with `id:` set to the parent's identifier and `includeRelations: true`. Read its full title, description, and comments (as in Step 3c).
2. **Sibling tickets** — call `mcp__claude_ai_Linear__list_issues` with `parentId:` set to the parent's identifier. Read each sibling's title and description to avoid overlap or conflicting approaches. For any sibling that looks closely related, fetch its full issue with `get_issue`.
3. **Related tickets** — from the parent's `relations` (blocks / blocked-by / related) and its `project`, fetch the linked issues.

Do not treat a failed or empty tool call as "no context." Retry it or try the alternate tool, and only move on once you have genuinely confirmed there is nothing there.

**Checkpoint — you may not start planning (Step 4) until you have stated all of the following to the user**, because the implementation should fit that larger design:
- the parent ticket's identifier and overall goal,
- how many siblings exist and what each covers,
- any related/blocking tickets that affect the approach.

**This skill never closes the parent.** Step 11 in `~/.claude/skills/autopilot/close.md` does.

## Step 3g: Load Linked Notion Pages (MANDATORY when present)

**This step is not optional when the ticket links a Notion doc** — implementing without reading the linked spec is a failure of this skill even if the code is correct.

**The document on the ticket's `Spec:` line is just as mandatory, whatever service holds it.** Load it first, with the tool for that service (`+Linear document` in `ToolSearch` for a Linear one), and name it in the checkpoint below as you would a Notion page.

1. **Scan for Notion links.** Search the ticket **title, description, comments**, and its **attachments/links/relations** for any Notion URL: `notion.so/...`, `www.notion.so/...`, or a workspace subdomain such as `<workspace>.notion.site/...`. Collect every distinct page.

2. **If NO Notion link is found:** state explicitly to the user — "No Notion pages linked in this ticket" — and continue to Step 4.

3. **If one or more Notion links are found**, load the Notion fetch tool via `ToolSearch` (query: `select:mcp__claude_ai_Notion__notion-fetch`; if that returns nothing, try `+Notion fetch`). If no Notion tool is available at all, tell the user that the linked spec could not be loaded, and continue without it.

4. **Fetch each linked page** with `mcp__claude_ai_Notion__notion-fetch`, passing the page URL (or its extracted page ID) as `id`.
   - If a fetched page **links to further Notion pages** that are clearly part of the same spec, fetch those too, one level deep.
   - Do not treat a failed or empty fetch as "nothing there." Retry once or try `notion-search` with the page title, and only move on once the content is confirmed unreachable.

5. **Checkpoint — before planning, state to the user:** which Notion page(s) you loaded (title + URL), what each contributes, and any link that could not be fetched.

Where the ticket and the spec conflict, surface the discrepancy to the user rather than silently picking one.

> **Other doc links:** If the ticket links a non-Notion doc (Google Docs/Drive, Confluence, etc.), try to load it via `ToolSearch` the same way. If you cannot, tell the user which doc couldn't be loaded and continue.

## Step 4: Plan the Implementation

**Start only when the checkpoints of Steps 1d, 3f and 3g are satisfied**: the ticket is open or the user confirmed working a closed one, and you have stated what the related tickets, the spec and any Notion pages contribute, or what could not be loaded.

**The plan gate is not waivable, and the size of the change is not a reason.** Whether an approach needs the user's eyes is their judgement. Only the **user** opens it without an answer: `--approve-plan true` approves the finished plan in advance, and a waiver, which means no plan, is ticked `plan=skipped:<reason>`, on their word, never yours. **Never turn `--approve-plan` on yourself**, however simple the change looks. `run-checklist.py tick` refuses the later items while `plan` is `pending`.

**Never call `EnterPlanMode` or `ExitPlanMode` in this skill**: both leave an unattended run stopped on permission prompts. Plan in the session's own mode, then gate on `AskUserQuestion`.

**Steps 4 and 5 run in one implementer agent, because this session runs on Sonnet.** Spawn it once, before exploring: the `Agent` tool with `subagent_type: "general-purpose"`, `model: "opus"`, `effort: "xhigh"` and `name: "implementer"`. Its prompt restates what a subagent does not inherit:

- The worktree's absolute path, and the ticket with the Step 3f and 3g context.
- Every human step from Step 1e that is still open. A plan step that depends on an open `Before start` step says so in its `detail` and comes last, and the implementer never starts it before this session says the step is done. An `After merge` step goes in `after_merge`, and a `Before merge` step in `approving`. The plan page is public, so name each step in plain words, with no account name, console address or value.
- Until the approval message it creates, edits and deletes nothing under that worktree. Give it a scratch directory under the session scratchpad, and tell it to clean up.
- It explores, then returns the plan as one JSON document in the shape `~/.claude/scripts/render-plan.py schema` prints, with open questions in `questions` and every default it took for the user in `decisions`. It never publishes, asks the user, ticks the checklist or pings.
- Whether `--spec` is on. When it is, it returns its draft questions first and the plan after the answers. When it is off, the plan carries no `requirements` field.
- Whether `--approve-plan` is on. When it is, nobody reads the plan before the work starts, so `questions` also names every step that cannot be undone or that costs money, apart from the merge and the infrastructure apply.
- It makes no git write: no commit, push, stage, stash or checkout.
- It writes no code comments, by the rule in Step 5, and it invokes the `ponytail` skill.
- It follows the exploration and implementation rules in Step 4 and Step 5 of `~/.claude/skills/fix-linear/SKILL.md`. The spawn, publish, gate and task-list instructions there are this session's, never its own.
- It reports a credential failure, or a step that must leave the worktree such as the scratch-`HOME` installer run, with the exact command and output, and never works around either. When a command fails with `Config files in <path> are not trusted` and `<path>` is inside the worktree, it runs `mise trust <path>` without asking and reruns the command.
- After any advisor call it writes a text message that begins exactly with `Advisor said:` and restates the advice in 2-4 lines. Its report carries each such line verbatim.

This session keeps the checklist, the plan publish, the gate question, the task list, the re-auth gate, and every git, forge and CI step. Load `SendMessage` with `ToolSearch` (`select:SendMessage`), and send every revision, the approval, and each resume to `implementer`. If none answers, spawn a fresh one with the same prompt plus the checklist's `plan_page` URL and the current diff; never implement inline on that account. When it reports the work done, read `git diff` yourself, and repeat each `Advisor said:` line in its report as a message of your own that begins with `Implementer's advisor said:`. **Exception:** inside a subagent, or without the `Agent` tool, do Steps 4 and 5 inline and say so in one line.

**Nothing is created or modified before the plan is approved**: no Edit, no Write, no `git` command that changes state, no install, no network write.

**Confirm the tree you are about to read is current.** Step 2's fetch does not settle it, so fetch again:

```bash
git fetch origin <DEFAULT_BRANCH> --quiet
git rev-list --count HEAD..origin/<DEFAULT_BRANCH>
git log -1 --format='%cd' --date=short HEAD
```

**Report the gap** — the commit count and the date of `HEAD` — then apply the threshold:

- **0 commits behind.** Read the working tree normally.
- **1 or more.** Test each path you check a claim against, in both directions. No output from `git log --oneline HEAD..origin/<DEFAULT_BRANCH> -- <path>` means the working tree is still authoritative for that path. Output means upstream moved it, so run `git log --oneline origin/<DEFAULT_BRANCH>..HEAD -- <path>`. When that is silent, read the path with `git show origin/<DEFAULT_BRANCH>:<path>`. **When it is not, never read the upstream blob**, which carries none of this branch's own work: merge `origin/<DEFAULT_BRANCH>` in and read the result, or treat every claim about that path as unsettled.
- **`git show` exits `fatal: path … does not exist in origin/<DEFAULT_BRANCH>`.** That is the answer, not an error: the claim is about a file that no longer exists.
- **`HEAD` more than 7 days old.** Run the per-path test over every path you touch, not only the ones the ticket names: a symbol that moved is never named at its new path.

**Every additional repository gets the same three commands, fetch included, against its own default branch.**

**Under `--spec true`, the question round comes before the plan.** Its rules are in `~/.claude/skills/spec/questions.md`, and the cap here is 5.

1. The implementer explores, follows sections 1 to 3 of that file, and returns its findings with up to 5 draft questions and no plan. Where no gap earns a question, it says so and returns the plan.
2. This session ticks `'plan=in-flight:your answers to the spec questions'` with `--publish`, then asks by section 4.
3. Append each question and its answer to `~/.claude/pause-state/<repo>--<branch>.spec.md` as it arrives, each `/` in the branch written as `-`, and name that file in the pause state's `next_action`. The first answer replaces a file an earlier run left there.
4. Send every answer to `implementer` in one message, with the questions it must settle itself. It returns the plan with its `requirements` field written by section 5, and lists each question it settled itself in `decisions`.

Then, from the ticket, its comments and the Step 3f context:

1. **Explore the codebase**: the relevant files, existing patterns and architecture. **Re-verify the ticket's own factual claims against the source, every path it names included, and do not trust its call-site count.** Where ticket and code disagree, implement what the code says and say so explicitly, but if the count above was not `0`, read the contradicting line through `origin/<DEFAULT_BRANCH>` first. Run the ticket's own "done when" greps *before* planning, not just after.

   **Grepping for a constructor misses call sites that go through a test helper**: `rg 'Owner\('` misses `owner(fetch=..., transform=...)`, a factory in `tests/conftest.py`. When deleting a field or parameter, also grep for the *lowercase helper* and any `**kwargs` forwarder, or treat the first typecheck run as part of discovery.

   **Never pass `-r` to `rg`**: it is `--replace`, and `rg -rn 'foo-bar' .` rewrites every match to `n`.
2. **Design an implementation approach**: which files change, how, and in what order, by each field's `hint` in the schema. The user decides without having seen the code, so write every field but `steps` and `files` in plain words. State which branch the work lands on, and whether an escalation fired. Tag each step `mechanical` or `judgement` in its `kind` field. One quoted edit repeated across files, a symbol rename listed by path and a block quoted verbatim are mechanical; an edit whose shape differs between sites is judgement. The plan's `Done when:` line is its `verification` list: each exact command, and the result it must give.
3. **Ask clarifying questions** with `AskUserQuestion` when the ticket is ambiguous or missing details, before finalizing the plan. Under `--spec true` the question round has done this.

<!-- profile-only: home -->
**Note a problem this change does not fix as soon as you see it**, by `~/.claude/skills/autopilot/filing.md`. Tell `implementer` to end its report with each one: the file, the line and what shows it.

<!-- end profile-only -->
**Then gate on the plan, in this order and in one turn:**

1. Save the implementer's JSON as `<plan>.json` in the scratch directory, and write the output of `~/.claude/scripts/render-plan.py <plan>.json --text` into your reply, unchanged.
2. Render the page with `~/.claude/scripts/render-plan.py <plan>.json <plan>.html`, never by hand. Exit `2` names each field at fault: send those lines to the implementer, and never shorten or reword a refused value yourself.
3. Publish the page and record its URL in one command. **Never pass `--folder` with a name of your own.**

   ```bash
   URL=$(~/.claude/scripts/publish-artifact.sh <plan>.html \
     --purpose plan --expires 7d \
     --title '<the ticket id and the change in a few words>' \
     --description 'implementation plan') \
     && URL=$(printf '%s\n' "$URL" | tail -n 1) \
     && echo "plan_page=$URL" \
     && ~/.claude/scripts/run-checklist.py tick <items>.json \
       'plan=in-flight:approval of the plan' --run plan_page="$URL" --publish
   ```

   - **A `plan_page=` line with a non-zero exit status**: only the tick failed. Run the tick again on its own, with that URL: the whole command mints a second plan page.
   - **Exit status 3 with no `plan_page=` line**: there is no self-hosted store. Publish the same HTML with the **Artifact** tool, and record the link it returns with that tick, run on its own. The tick exits `3` too: follow its `next=` line.
   - **Any other non-zero status with no `plan_page=` line**: say what it printed in one line, then ask with no link. **Never hold the gate open waiting for a link.**

4. Send one line as a message of its own, `Plan: <url>`, and nothing else. A hook refuses the first question when that message holds more than the link and a short label.
5. Call `AskUserQuestion`: one line naming the change, then `Approve` and `Change something`, and nothing else. Anything other than a clear approval is a revision: send it to the implementer.

**Never end the turn between the publish and the question**, and make no tool call between them except that tick and the checklist republish that follows it. The `Stop` hook refuses only the first turn end that leaves a published plan unasked, so do not rely on it. If a plan genuinely needs no question, clear the marker with `~/.claude/hooks/notify.py --gate-clear`.

**A revision replaces the plan page and never publishes a second one.** Read `run.plan_page` from the items file, never from context. Render the revised JSON, and run the same `publish-artifact.sh` command with `--update <the last path segment of run.plan_page>` added, or the first command when `run.plan_page` is empty. Then send the link and ask again, in the same turn. Where the Artifact tool published the page, a plain publish creates a new one, so use that tool's own update form on `run.plan_page`. With the `claude-artifacts` tools that is `get_artifact` on the link, then `publish_version` with its `slug`, its `version` as `base_version`, and the `shared_live` and `artifact_title` values the tool asks for.

**An answer that asks to spec it out turns `--spec` on.** With the flag off, that is `spec`, `/spec`, `--spec` or "help me spec this" in reply to the approval question. Record `--spec` as `true`, run the question round against the plan already written, and have `implementer` revise it with `requirements`. Tick `plan=in-flight:approval of the plan` again, then republish and ask as for a revision. **Never invoke the `/spec` skill or write a Linear document for this**, unless the user asks for a design document.

**Under `--approve-plan true`, the flag is the approval, so ask nothing.** A plan is finished only when its `questions` field is empty. Ask each open question first, one `AskUserQuestion` call for each, then get the plan back from `implementer` with the answers. Where `AskUserQuestion` is unavailable, stop and report the open questions. After **every** plan publish, a revision included, send the `Plan: <url>` message, then run this in the same turn instead of asking:

```bash
~/.claude/hooks/notify.py --gate-clear \
  && ~/.claude/scripts/run-checklist.py tick <items>.json \
    'plan=done:approved in advance by --approve-plan' 'implement=in-flight:the approved plan' \
    --run plan_page=<the published plan url> --publish
```

That is the approval tick the paragraphs below wait for. **The clear comes first**, because the tick exits `3` where there is no self-hosted store. After a failed publish, say what it printed in one line, omit `--run` and start the work. **On a run already seeded as a stack, tick `implement@1` instead of `implement`**, or the `@<stage>` that the revision changes: a tick that names `implement` exits `1` and records nothing.

When the user approves, tick it with the URL again, and without `--run` when the publish failed:

```bash
~/.claude/scripts/run-checklist.py tick <items>.json \
  plan=done 'implement=in-flight:the approved plan' \
  --run plan_page=<the published plan url> --publish
```

**When the approved plan carries `requirements`, save their block in the same batch as the approval tick**, over the answers in that file, where Step 6 reads it. Write both paths out in full, with no variable, and each `/` in the branch as `-`:

```bash
mkdir -p ~/.claude/pause-state && ~/.claude/scripts/render-plan.py <plan>.json --requirements \
  > ~/.claude/pause-state/<repo>--<branch>.spec.md
```

**A deferred `--iac` lands here too.** Where Step 2b check 1 left open whether this change reaches `*.tf` files, say which it is in one line. If it does, re-seed with `--iac` by that step's recipe once the approval tick has landed. On a `--branch default` run, then escalate by Step 2b before the first edit, which also moves the saved `--spec` file.

<!-- profile-only: home -->
**A deferred review decision lands here too.** For a ticket that **Decide `--review` from the ticket** found unclassified, add the labels and decide `--review` by that section once the approval tick has landed.

<!-- end profile-only -->
**When the approved plan spans several repositories, or has a step only the user can take, put the whole sequence on the run checklist in the same batch as the approval tick**: a stage per change request, its repository on the stage, and every step the template does not seed. The re-seed moves `implement` to `implement@1`:

```bash
~/.claude/scripts/run-checklist.py template <every flag Step 0 passed> \
  --stack '<first member>|<second member>' --carry <items>.json > <items>.next.json
mv <items>.next.json <items>.json
~/.claude/scripts/run-checklist.py tick <items>.json \
  plan=done 'implement@1=in-flight:the approved plan' \
  --run 2:slug=<owner/name> --run 2:path=<~/its main checkout> --publish --update <hash>
~/.claude/scripts/run-checklist.py add <items>.json <id> '<what the user does>' \
  --actor user --after <the item it follows> --blocks <the item it gates> \
  --publish --update <hash>
```

- **A member in another repository is a stage with its own `slug` and `path`**: the forge's `owner/name`, and that repository's main checkout, `~`-relative because the page is public. Its branch keeps the derived name, cut from that repository's own default branch.
- **A step only the user can take is `add … --actor user`**: a grant, a console approval, a secret. Your own step, such as a backfill, omits `--actor`. A step found mid-run gets the same `add`, except one in the ticket's `## Human steps` section.
- **`--after` names what a step waits for, and `--blocks` names what waits for it.** A stack already seeds `merge@N` after `merge@N-1`; a member that waits on a deploy instead takes `--run merge@2:after=verify@1`.
- **Take the next step from the page, not from memory.** A user step goes `in-flight` when you ask for it, with what they must do as what it waits on.

Then send the approval to `implementer`.

## Step 5: Implement the Changes

**Keep a task list, whatever the size of the change**, with `TodoWrite`. **Where that tool is not available in the session, say so in one line and keep the list on the run checklist instead**; never read its absence as permission to keep no list.

The implementer executes the approved plan by these rules:
- The implementer keeps every `judgement` step. It may hand the `mechanical` steps to one executor: the `Agent` tool with `subagent_type: "general-purpose"` and `model: "sonnet"`, briefed with those steps' literal text. The brief names every path the executor may touch and forbids touching any other. It forbids every git write, restates the no-comments rule below, the `Advisor said:` rule and the implementer's `mise trust` rule, and tells the executor to stop and report a step that does not apply as written. When the executor returns, the implementer reads `git diff` against the plan and its `Done when:` line, then sends one correction with `SendMessage` or makes the fix itself, and never starts a second round. Its own report lists every path the executor changed, so each one is staged. Where the `Agent` tool is unavailable, it makes the mechanical edits itself.
- The implementer runs every `Done when:` command, the plan's `verification` entries, and reports each command with its exit status. This session does not tick `implement` done without that report.
- When the plan carries `requirements`, that report also gives pass or fail for each acceptance criterion, with the command or the reading that shows it. A criterion nobody could check is reported as not checked, never as passed. A failed one is work left to do.
- **Work that depends on an open `Before start` human step waits.** The implementer finishes the rest and reports what is left, and this session asks by Step 1e.
- Write clean, minimal code that matches the existing codebase's patterns, style, naming and architecture.
- **Add no comments to the code you write or change**, by the global rule in `~/.claude/CLAUDE.md`: no explanatory comment, banner, new docstring, `TODO` or commented-out code, and never a reference to the Linear ticket, task or initiative (`# ENG-123`, `// per PLAT-1180`). Machine-read directives stay allowed, and explanation goes in the commit message and PR description. Leave existing comments alone unless your change makes one untrue; then correct or delete it. **A comment-dense file is no exception**: the new code carries none, and the summary says so.
- Run any relevant tests or linters if the project has them configured.
- **When the real verification command needs credentials you cannot get, fire the re-auth gate below, and only then build an offline harness rather than shipping unverified logic.** In a Terraform repo the honest ceiling is usually `terraform validate`, since `terraform plan` needs a gcloud ADC reauth (`invalid_grant` / `invalid_rapt`). `validate` never *evaluates* a `precondition`, so copy the new locals into a provider-free config in the scratchpad and drive it with `terraform -chdir=<abs> apply -auto-approve -var mode=…`, outputting the guard lists. That tests the counterfactuals — the mis-ordered rule, the deleted rule, the bad value — with no credentials. **HCL's `||` does not short-circuit**, so `length(xs) == 0 || i < xs[0]` throws `Invalid index` on an empty list; use a sentinel — `try([…][0], length(…))` — not a guarded index. `concat` of rule objects with differing attributes yields a *tuple*, so a `var.mode ? concatA : concatB` ternary fails on inconsistent types; and a `for` result expression like `rule.id` is only evaluated for elements passing the `if`.

  **Get the terraform version from the module's own `.mise.toml`**, the pin Atlantis uses, never from a `TFENV_TERRAFORM_VERSION=…` note. `mise exec terraform@<pinned> -- terraform fmt -check` / `validate` is the check that counts.
- **Terraform renders long strings across lines, so parse what actually ships.** `yamlencode` folds a >80-column value onto continuation lines. `python3` here has no `yaml` module — `ruby -ryaml` does, and `jq` is available.
- **Clean up what `terraform init` leaves behind**: a gitignored ~430 MB `.terraform/` in the module directory. `rm -rf` it when done.
- **Running the repo's own installer or bootstrap as a verification is often safe, and the safe way is a scratch `HOME`.** Where the change *is* an installer, executing it is the only honest check, and pointing `HOME` at a `mktemp -d` makes that harmless. Unset `XDG_CONFIG_HOME` and pin `GIT_CONFIG_GLOBAL` as well, or an XDG-derived path escapes back to the real config directory. Run it **twice**: the second run should report only "already linked". Never run it against the real `HOME` **from a worktree**: every link would point into a directory that gets deleted at cleanup. It may initialise submodules, after which `git worktree remove` fails and cleanup needs `rm -rf` plus `git worktree prune` (Step 10d in `~/.claude/skills/autopilot/reclaim.md`).

  **From inside the worktree every form of the `HOME=` assignment is refused, so leave the worktree.** A wrapper script holding the assignment is accepted and is still wrong. Call `ExitWorktree` with `action: "keep"`, run the worktree's own copy **by absolute path**, then return with `EnterWorktree` and `path:` set to the worktree.

  ```bash
  H="$(mktemp -d)"
  HOME="$H" XDG_CONFIG_HOME= GIT_CONFIG_GLOBAL="$H/.gitconfig" \
    <WORKTREE>/<installer> <args>
  ```

  An installer that resolves its own root from `BASH_SOURCE` then verifies **this branch's** copy. One that trusts the working directory needs the root handed to it some other way, so read how it finds itself first.

- **A change that adds a flag to anything under `tools/` cannot be exercised through `~/.claude/tools/`, because that path symlinks into the main checkout**, which lacks the flag until the change merges. Invoke the **worktree's** copy by absolute path.
- Mark each todo as completed as you finish it.

### The re-auth gate — stop, say which credential, and wait

A command that fails for a missing or expired login is not work to route around. **The trigger is naming the credential, not failing twice**: `invalid_grant` or `invalid_rapt`, any message telling you to run `gcloud auth login` or `gcloud auth application-default login`, `Reauthentication required`, `ERR_PNPM_FETCH_403` from a registry behind a minted token, a `401` or `403` from the forge API, a non-zero auth-status check on the adapter `skill-env.sh` resolved, an expired cluster credential, `Resource not accessible by integration`. Anything meaning *log in again* is in the list.

When the implementer reports a credential failure, this session runs the gate and then resumes it with `SendMessage`. Do four things, in this order, in the same turn:

1. **Say it in the reply**, with the exact re-auth command in a fenced block of its own. The command is the user's to run.
2. **Record the blocker on the run checklist**, against whichever item is in flight — `implement=in-flight:waiting on gcloud ADC re-auth`.
3. **Send a `permission` ping** with the `ping` skill, naming the credential and carrying the same command.
4. **Call `AskUserQuestion`** — header `Re-auth`, options `Yes` and `No`, question `Have you reauthenticated? <what expired> — run: <command>`. The question text *is* the push notification's body, so it must name what to re-authenticate.

**`Yes` is verified once, with the command that failed** — the same command, not a cheaper substitute and not a variant. Still failing means the wrong account or the wrong project: say what it printed and ask again.

**`No` does not continue past the gate.** No retry, no substitute command, no second credential path, no other account. Work that genuinely does not need the credential carries on, while the credential-dependent step stays open and named, never faked and never reported as done.

**Banned outright**: deriving a new way around the credential at runtime; a token read out of somewhere it was not offered from; switching the verification off; downgrading it to a check needing no credential and reporting *that* as the check; and declaring the change unverifiable without having told the user.

**A fallback this file already names is not a workaround.** The offline harness above, and any other technique this file records, may be used *after* the gate has fired, with its ceiling reported honestly.

After implementation is complete, give the user a summary of what was changed.

## Step 6: Commit Message, PR Description, and the Hand-off

Immediately after implementation is complete — do not wait for the user to commit or ask for these:

1. Invoke the `commit-msg` skill using the `Skill` tool to generate a commit message, after you register the run's paths as below, because it reads the index. On an autopilot run Step 2 in `~/.claude/skills/autopilot/commit.md` makes the commit; commit here only on `--autopilot false` or when the user asks.

   **Register by name, then refresh immediately before the commit.** `git add -A` and `git add .` are forbidden, and so are `git add -u`, `git commit -a`, their long forms, and `git add -- .`, which is the same sweep. Register the paths this run changed, and nothing else, as soon as the implementer reports them:

   ```bash
   git add -- <every path this run changed>
   ```

   **The index is the run's record of its paths, and the content it holds goes stale.** Register a path changed after that right after the edit, never before it: `git add` on a path still equal to `HEAD` records nothing. Take the paths from the implementer's report and your own edits, never from `git status`, which names an agent's stray file too. Then refresh every registered path immediately before the commit, from the repository root:

   ```bash
   git update-index --remove --again
   ```

   It re-stages each registered path's current content, drops a registered file deleted since, and touches nothing else. **The flag order is load-bearing**: `--again --remove` refreshes nothing and exits `0`, and so does the right order run from a subdirectory, because it refreshes only the paths under the working directory. It needs an index equal to `HEAD` when the run starts editing. An empty index here means nothing registered the run's paths, so register them now from the same two sources.

   **The forbidden shapes fail in opposite directions, so never swap one for another.** `git add -A` and `git add .` commit whatever is sitting in the tree, an agent's stray file included. `git add -u` and `git commit -a` **silently drop a new file the run created**. The explicit list stages exactly the run's own paths. **It bounds paths and not content**: a stray line in a file this run also changed is staged with it.

   **When this skill made the commit, then read the tree after the commit, against the paths the commit touched.** On an autopilot hand-off it made none, so skip this read.

   ```bash
   git status --porcelain --untracked-files=all
   ```

   ```bash
   git show --name-only --format= HEAD
   ```

   **A path in both lists, with any status but `??`, stops the run before the push.** The commit left part of its content behind. Read `git diff -- <path>` first. When the change is this run's own, register it, then ask whether the commit is already on a remote:

   ```bash
   git add -- <path>
   ```

   ```bash
   git branch -r --contains HEAD
   ```

   No output means the commit is on no remote, so amend it with `git commit --amend --no-edit`. Any output means the commit is pushed, and a pushed commit is never amended: make a follow-up commit with `git commit -m "<follow-up message>"` instead, with a message from `commit-msg`. The signing rule below applies to both. Then read the tree again. When you cannot attribute the change to this run, leave it out of the commit and ask: `AskUserQuestion` naming the path and its diff, with a `question` ping.

   **Every other path it names is reported, and none is a thing to stage.** Report a tracked path outside this commit on a line of its own, and leave the user's own uncommitted work exactly where it is. Anything else is a path this run did not create: report it, with its contents when it is small, and never fold it into a commit. The read has three blind spots. A path an ignore rule hides is invisible to it, and to every staging command too. A stray write inside a path this run changed is staged with that path and not reported, so read the diff of what you staged when an agent has touched the tree. And a forgotten registration reads exactly like a stray.

   **Commit under the repository's own configuration, and never disable signing.** `git -c commit.gpgsign=false commit …` is forbidden, and so is `--no-gpg-sign`, overriding `gpg.format`, writing the repository's own config, and every other route to the same place. A run that believes signing has to come off says so and asks, and never decides it alone.

   **A signing failure is a credential problem, so it goes to The re-auth gate and never to a switch.** Name the key that failed and the command that renews it, record the blocker on the checklist, ping at `permission`, and ask. Never commit unsigned instead.

   **`error: cannot run gpg: No such file or directory` is a red herring.** Under `gpg.format=ssh` a commit is signed by `ssh-keygen`, and `gpg` makes no signature. A genuinely *unsigned* commit prints no error, just `N`. That message is git failing to **verify** a **PGP** signature, such as the forge's own on a merge commit, with no `gpg` installed. So `%G?` reading `N` beside the error means *could not verify* rather than *unsigned*. To learn whether signing works, make a commit and read `git log -1 --format='%G? %GS'`, where `G` and a signer identity mean it does.

2. **Immediately** invoke the `changes-description` skill using the `Skill` tool to generate a PR description, in the same turn as the commit message. Do NOT wait for the user to respond to the commit message first, and ignore the suggestion to run `/commit` that `commit-msg` ends with.

   **The description must come from this skill.** If you are composing prose for a description field yourself, you have skipped a required step: invoke `changes-description` with `--inline` at the very least. **Only an artefact that skill produced counts**, named by its workflow run id or by the `--inline` fact-check it ran.

   **`--quick-description true` → pass `--inline` and nothing else. `--quick-description false` → pass no flag at all** and let the full four-persona panel sit. `--inline` runs no workflow and writes the description in this same turn. `--one-shot` and `--quick` are unreachable from here.

   **The turn only yields on `--quick-description false`.** There, `changes-description` launches a background workflow and hands the turn back before the description exists. Yield with it, and never block on it (`TaskOutput`, `Monitor`, a poll loop): the completion notification brings the description. On `--quick-description true`, continue to step 3 and the hand-off in the same turn.

   **Then append the requirements block, when this run's approved plan carries `requirements`.** Take the `<details>` block out of `~/.claude/pause-state/<repo>--<branch>.spec.md`, where each `/` in the branch is written as `-`, and put it straight after the description text, unchanged.

   Never hand it to `changes-description`: it stays outside the word budget and the fact-check. On `--quick-description false` it waits for the swarm's text. It goes wherever the description goes, `--autopilot false` and `--branch default` included.

3. **Re-print the commit message after the PR description, verbatim.** In the turn that presents the description, close by repeating it, exactly as `commit-msg` produced it or as the user since corrected it, never re-worded or summarized, in its own fenced block under a `Commit message` heading.
4. **Then hand the run to `autopilot`, unless `--autopilot false` was passed.** In that same turn, invoke the `autopilot` skill using the `Skill` tool and pass it the resolved flag state from Step 0 — `--branch`, `--diagram`, `--review`, `--merge`, `--max-rounds`, `--ping`, `--spec`, `--approve-plan` — as values, not as the user's original argument string, so an amendment made mid-run is not silently rolled back to a machine default.

   **The checklist crosses the hand-off as state, not as a fresh publish.** Tick the commit-message and description items, then give `autopilot` the page's url, its update hash and **the items file**, where `plan_page` lives, along with the flags. It keeps writing to that page.

   **On `--branch new`, autopilot owns everything from here, including the diagram and the swarm.** Do not run `changes-diagram` or `review-code` yourself on that path. **On `--branch default` there is never a pull request, so 6e and 6f run here first**, and the hand-off follows them.

   **The hand-off is not a question.** Say in one line that you are handing over, and what the run will do when it gets there — "Handing to autopilot: push, open the PR, work the review, stop before the merge" — then hand over.

   The branch, the registered paths, the commit message and the description already exist, so autopilot starts at Step 2 in `~/.claude/skills/autopilot/commit.md` rather than re-entering this skill.

### 6e and 6f run on `--autopilot false` or `--branch default`

No pull request will exist on these two paths, so the diagram and the swarm are this skill's to run.

**6e. Produce the call-flow diagram when `--diagram` is true.** Invoke the `changes-diagram` skill using the `Skill` tool with no arguments on a `--branch new` run. On a `--branch default` run pass the base explicitly (`origin/<DEFAULT_BRANCH>`), because `merge-base(<default>, HEAD)` is `HEAD` there. It hands back a link, or a local file path when no artifact store is reachable; **either outcome is a success.** Print whichever you got as a single line under the commit message block.

   **It must never fail this run.** If `changes-diagram` errors, is not installed, or returns nothing usable, say so in one line and carry on. Do not retry it, do not draw the diagram yourself, and do not let it hold back items 1–3.

**6f. Run the review swarm when `--review` is true.** Once the diagram line is out, invoke the `review-code` skill using the `Skill` tool with no arguments, or with `--provider <list>` when `--review` named one. It defaults to everything that differs from the default branch, committed or not.

   **Invoking it here is the opt-in, not a question to put to the user**, and `review-code` sizes its own swarm to the diff.

   **Run it after the description, never at the same time.** A confirmed finding usually changes the code, which makes the description stale.

   It launches in the background and yields the turn, with a `wf_…` run ID for each provider. Yield with it — no `TaskOutput`, no `Monitor`, no poll loop. Present the findings when the completion notification arrives, and close by naming `/fix-feedback` as the way to work through them.

   **It must never fail this run**: if `review-code` errors or is not installed, say so in one line and carry on. A Codex review that did not run is a review that did not happen: say that, and never run it on Claude instead. An incomplete review does not satisfy `--review` either: continue it, as `review-code` says.

## Step 7: Close Out the Run

Run this step once the run is over: after `autopilot`'s final report, or after the re-printed commit message on `--autopilot false`.

**On `--autopilot false`, send the run's closing ping first**, via the `ping` skill with the `Skill` tool, at level `done`: the change is committed on its branch and nothing left this machine. Name each open human step from Step 1e in it. Then tick `close` with the outcome, and delete `~/.claude/pause-state/<repo>--<branch>.spec.md`, where each `/` in the branch is written as `-`, if this run wrote it. Under autopilot, Step 11 in `~/.claude/skills/autopilot/close.md` sent the closing ping and deleted that file, so do neither here. Under `--ping off`, send none either, and tick `close` with `no closing ping, pings are off`.

Close out this run.

<!-- profile-only: home -->
**File what this run found and did not fix**, by `~/.claude/skills/autopilot/filing.md`.
Under autopilot, Step 11 in `~/.claude/skills/autopilot/close.md` already did, so file
here only what you noted after it. On
`--autopilot false`, file now.

Then report in this order: what you filed or why you filed nothing, what you changed,
and anything I need to do. No options and no questions — use your judgement, I am done
for this session. You may change other projects if appropriate.

End your reply with exactly "you can close this session" on its own line, every time,
whether or not you filed anything.

<!-- end profile-only -->
## Important Rules

1. **This skill never pushes and never writes to Linear — the hand-off in Step 6 does.** Local git is yours: a branch, a worktree, and a commit on `--autopilot false` or when the user asks. Do not run `git push` in any form, open a PR, or update a Linear ticket. **Step 1e is an exception**: it ticks a box and removes the `needs human` label. Never remove a worktree the user did not ask you to. Never quote this rule back as a reason to refuse the hand-off or a `/autopilot` the user named.
2. **Respect uncommitted work.** Never discard or stash uncommitted changes without the user's explicit approval.
3. **Keep the user informed.** Summarize what you're doing at each major step so the user can course-correct early.
<!-- profile-only: home -->
4. **A second exception to Rule 1: Decide `--review` from the ticket adds labels after the plan approval.** It uses `addLabels` and changes no other field.
5. **A third exception: Step 7 files tickets in Triage.** It never edits the ticket this run works.
<!-- end profile-only -->
