# Fix — Linear Ticket Implementation

Implement the changes required by a Linear ticket, and — unless you are told otherwise — take it all the way to a change request that is ready to merge.

**Parameter:** `$ARGUMENTS` — a Linear ticket identifier, plus optional flags.

| Argument | Env key | Effect |
|---|---|---|
| A Linear ticket identifier (`ENG-123`, `PLAT-3276`) | — | **Required.** The ticket to implement. |
| `--branch new\|default` | `fix_branch` | `new` cuts `<FIRST_NAME>/<TICKET_ID>` off the default branch in its own git worktree. `default` commits onto the repository's default branch — no feature branch, no worktree, no pull request. **Step 2** owns this, and three conditions can force `new` whatever the flag said. |
| `--quick-description [true\|false]` | `fix_quick_description` | `true` passes `--inline` to `changes-description`: **no workflow at all**, the description written in the same turn against that skill's template, measured word budget and fact-check. The run then goes straight on to the hand-off. `false` runs the full four-persona debate, which yields the turn until the swarm reports. |
| `--diagram [true\|false]` | `fix_diagram` | Run `changes-diagram` and attach the published page to the pull request. |
| `--review [true\|false\|codex\|claude\|codex,claude]` | `fix_review` | Run the `review-code` adversarial swarm over this branch's diff, and feed its confirmed findings through `fix-feedback`. A provider name turns the review on and picks who reviews. `codex,claude` gives a review from each. Brackets and spaces are optional, as in `[codex]` or `[codex, claude]`. `true` uses this machine's `review_provider`. |
| `--autopilot [true\|false]` | `fix_autopilot` | `true` hands the finished implementation to `autopilot`, which pushes, opens the pull request, works the review and merges. `false` stops at the commit and the description, and nothing leaves this machine. |
| `--merge [true\|false]` | `fix_merge` | `autopilot`'s flag, forwarded. `false` drives the run to a green pipeline, a clean review and a ready pull request, then stops without merging. |
| `--max-rounds N` | `fix_max_rounds` | `autopilot`'s flag, forwarded. Review rounds with the same reviewer before escalating. |
| `--ping info\|warn\|off` | `fix_ping` | The session's ping threshold for this run. `info` sends every notification; `warn` sends only questions, permission prompts, failures, a quota pause and the run's closing ping. `off`, or `false`, sends nothing at all and silences the session, questions included. The run's first ping passes it, so it applies in a session that is already armed too. |
| `--spec [true\|false]` | `fix_spec` | `true` asks the user up to 5 questions, one at a time, after the investigation and before the plan. The plan and the change description then carry requirements with acceptance criteria. **Step 4** owns it. |
| `--approve-plan [true\|false]` | `fix_approve_plan` | `true` approves the finished plan without asking. The plan is still published and linked, and its open questions are still asked. **Step 4** owns it. |

**No default is written in this file.** Every one of them differs between machines, so **Step 0** reads them out of `skill-env.sh` and a flag in the invocation overrides whatever came back. A bare flag means `true` — `--diagram` and `--diagram true` are the same thing. Run `~/.claude/scripts/skill-env.sh check` to see what an unflagged run does here.

**`--review` takes what follows only when it is one of its values**, so `--review PLAT-123` is a bare `--review`.

Parse the flags out of `$ARGUMENTS` **first**; whatever remains is the ticket identifier. Without that, `PLAT-123 --diagram false` is taken whole as the ticket ID and fails validation in Step 1b. If nothing remains once the flags are stripped, ask the user for the ticket ID and stop.

## Step 0: Resolve the Defaults

```bash
~/.claude/scripts/skill-env.sh check
```

Read `fix_autopilot`, `fix_branch`, `fix_quick_description`, `fix_diagram`, `fix_review`, `fix_merge`, `fix_max_rounds`, `fix_ping`, `fix_spec` and `fix_approve_plan`, lay any flag the user passed over the top, and **write the ten resolved values down where you can still see them hours later** — a todo, or a line in your notes. They are not read once: `--merge` decides the end of the run, and `/autopilot` can amend any of them mid-flight, at which point *what is this run set to* has to be answerable without re-deriving it.

Then state the resolution in one line before doing anything else:

> `PLAT-3276 · branch new · full description · diagram · review · autopilot, stopping before the merge · pings at warn · no spec questions · plan needs your approval`

Every one of those costs the user something, and a wrong default is cheapest to catch here. A key missing from `skill-env.sh` is not an error — it carries working defaults in code, so an absent or malformed `~/.claude/environment.json` degrades to them rather than breaking the run.

**Name who reviews in that line, as `review by codex`.** It is the provider `--review` named, or `review_provider` for a plain `true`. Everywhere below, a `--review` that names a provider counts as `true`.

**On `--approve-plan true`, end that line with `plan approved in advance`.**

**Under `--ping off`, silence the session now, before the checklist publish**, so no ping sent between the two can arm it:

```bash
~/.claude/hooks/notify.py --silence
```

It reads the session id from the environment, sets this session's threshold to `off` and drops `armed_at`. From then on the hook sends nothing to the phone, questions and permission prompts included, and every `ping` call prints `not sent`. `false` is the same value as `off`: write it down as `off`.

<!-- profile-only: home -->
**On this machine the ticket can decide `--review`.** When the invocation passes no `--review` and `fix_review` resolved `false`, record `--review` as `from the ticket`, and write `review: from the ticket` in the resolution line. Seed the checklist without `--review`. **Decide `--review` from the ticket**, under Step 3d, sets it. An explicit `--review true`, `--review false` or `--review <provider>`, in the invocation or a `/autopilot` amendment, always wins, and so does a `fix_review` of `true`.

<!-- end profile-only -->
### Publish the run checklist — before Step 1, not later

This run owes a dozen things in a fixed order, across a context long enough to be compacted, and neither this file nor your notes are a record of which ones are still outstanding. The checklist is that record: **one published page, seeded from the resolved flags, re-read and updated in place as the run advances**, which the user refreshes to see where the run is. `autopilot`'s **The run checklist** section owns the full contract — the per-machine store, the URL-stability rule, the item shape — and `~/.claude/scripts/run-checklist.py rules` prints the guarantees. This step owes the first publish.

Seed it from the values Step 0 just resolved, so the page cannot list an obligation this run does not have:

```bash
~/.claude/scripts/run-checklist.py template \
  --title 'TICKET_ID: <the change in a few words>' \
  --repo '<repository name>' --branch 'BRANCH_NAME' --ticket 'TICKET_ID' \
  --request-name "$(~/.claude/scripts/skill-env.sh get change_request)" \
  --branch-mode new > <items>.json
~/.claude/scripts/run-checklist.py publish <items>.json
```

Pass `--review`, `--diagram` and `--merge` for each of those flags that resolved true (a `--review` that names a provider did), and `--branch-mode default` on a `--branch default` run. **Pass `--claim` as well when `merge_claim_label` came back non-empty**: this machine then serializes merges in a git ref queue, and the run owes an item for its place in it. An empty value means the forge serializes merges, so pass nothing. `publish` prints `url=`, `hash=` and `page=`.

**Record the url and the hash beside the ten flag values.** Every later write is an `--update` against that hash. A second plain publish is not a cosmetic mistake: it mints a new link, leaves the one the user is holding frozen at step one, and nothing reports it.

**Exit `3` means this machine has no self-hosted store.** Publish the rendered `page=` file with the **Artifact** tool instead, record the url it returns, and make every later write a publish with that same url. Then run `~/.claude/scripts/run-checklist.py record <items>.json <url>` with that url: it records it, opens the page once and prints `url=`. `CLAUDE_CODE_ARTIFACT_AUTO_OPEN=0` stops the Artifact tool opening any page, so the checklist is the one page a run opens, and the plan and the diagram stay links on it. If neither store works, keep the local file, say so in one line, and carry on — the run is not contingent on the page.

**Report the link in the same line as the flag resolution**, or immediately after it. It is what the user opens to watch the run, so a link that arrives buried six steps later is worth nothing.

> `PLAT-3276 · branch new · full description · diagram · review · autopilot, stopping before the merge · pings at warn · no spec questions · checklist: <url>`

**Then tick each item in the same tool-call batch as the step that completes it**, with one command rather than three:

```bash
~/.claude/scripts/run-checklist.py tick <items>.json \
  plan=done 'implement=in-flight:the approved plan' --publish
```

The plan gate, the implementation, the commit message and the description are each an item here. **Never tick in a batch at the end**: the page exists so somebody can refresh it mid-run, and a page caught up only at the finish is a page that was wrong for the whole run.

**Two signals arrive after this publish and change what the page owes. Both re-seed it as an update against the recorded hash**, never as a second plain publish. Each carries the ticks already earned and a recorded `plan_page`, as Step 2b check 1's recipe says. The first is a **branch-mode escalation** at Step 2b. The second is **`--iac`**, which only Step 2b check 1 can resolve, so that check owns adding it. Never guess at a flag this step cannot know.

**A second branch in the same session is a second run, and owes a checklist of its own — unless it is a planned member of a stack or of a cross-repo sequence.** Those are seeded as one page with `run-checklist.py template --stack '<member>|<member>'`, one stage per member; the plan approval step says how. For an unplanned branch, seed a new items file, publish it, and write to both pages from then on. The `Stop` hook holds the first turn end where the session stands on a branch that **no** tracked page claims. Several pages in one session is not a fork and never holds.

### Autopilot is on unless it is switched off

When `fix_autopilot` resolves true, **the run ends at a pull request, not at a commit message.** Step 6 hands the run to `autopilot`, which owns the push, the pull request, the pipeline watch, the review rounds, and — when `--merge` is true — the infrastructure apply and the merge. **`--merge false` holds both**: an apply is the landing of an infrastructure change, so a run told not to merge is told not to apply.

**Autopilot automates the *tail* and closes none of the gates in Steps 1 through 5**: a vague ticket still gets a question, an ambiguous requirement still gets `AskUserQuestion`, and a plan still gets shown. Autopilot decides alone only after the code is written.

`--autopilot false` stops at a branch, a commit and a description, and nothing leaves this machine.

### `/autopilot` can amend the run at any point

The user may run `/autopilot <flags>` while this skill is working — to turn on a diagram they have decided they want, or to release a merge they were holding. That is an **amendment to this run**, not a new run and not a question to put back to them. Apply it per `autopilot`'s *Amending a run in flight* section: change only the flags they named, leave every other flag at its **current** value rather than resetting it to the machine default, say in one line what changed and what it caused to happen now, and carry on from where you were.

A bare `/autopilot` token inside the *initial* invocation is now redundant rather than wrong — autopilot is already on. Strip it, apply any flags it carries, and say nothing further about it.

### Arm the phone at Step 0, on every run

**Send one ping before Step 1, whatever the invocation said, unless `--ping off`**, via the `ping` skill with the `Skill` tool, once the checklist url exists: after `publish` or `record` prints `url=`, never in the publish's batch. Level `progress`: the work is starting and continues. Pass the resolved `--ping` value to the `ping` skill as `--info` or `--warn`: a ping that sets the threshold always sends, and `notify.py` appends the tracked checklist URL when the body lacks it. The body names the ticket and what is being done to it, and carries the checklist URL — the one thing the user can act on while the run is still young. Tick `arm` after the send.

**Arm early because the latch is asymmetric.** Until a ping succeeds, `notify.py` drops this session's notifications as `skip: session not armed`, except a question, a permission prompt and a turn end that leaves a published plan unasked (`notify_when_blocked`). Arming early costs one notification the user can ignore; arming late loses every event before the latch, and they cannot be recovered. Do not defer it to the `autopilot` hand-off, which is hours later.

**Send it in a session that is already armed too.** That session's notifications are live, but this run's checklist URL is not on the phone yet, and the run's threshold can differ from the session's. The threshold flag is what makes the ping go out there, and the session keeps the run's threshold from then on.

**`--autopilot false` arms too, unless `--ping off`.** Autopilot's *never arm when `--autopilot false`* covers its own tail, which such a run never reaches; a spike still has a plan gate the user can walk away from.

**A failed send never fails the run.** The `ping` skill writes no `armed_at` on a failed send. Report what it said in one line and carry on.

**Under `--ping off`, send no ping.** Step 0 already silenced the session. Ignore the `next=` line the publish printed, which names the arming ping, and tick `arm=skipped:pings are off`. Never pass `off` to the `ping` skill: its Step 0 reads a lone `off` as a disarm.

**Tick `arm` with the outcome**: `done` on a send, `skipped` with the reason on a failed send.

**Tick `arm` with the outcome rather than the intention**: `done` on a send, `skipped` with the reason on a failed send. It is item 1 of the checklist because it is the obligation these skills demonstrably skipped, and an item ticked `done` on a send that never landed is worse than no item at all.

Strip a `/ping` token from the invocation. `/ping --info` or `/ping --warn` sets `--ping`, and `/ping off` sets `--ping off`. A note it carries — `/ping tell me when the plan is up` — is a body hint for the `ping` skill.

### Check the reviewer, when `--review` is on

When the review's provider includes `codex`, find out now, while the user is still here, whether it can run:

```bash
~/.claude/skills/review-code/run-codex.js check
```

Exit `3` with a login message is a dead credential: fire **The re-auth gate** in `autopilot`, with `codex login` as the command. On any other failure, give the user its message and carry on, with the review still owed. Never switch the review to Claude yourself: which model reviews is the user's choice.

## Step 1: Identify the User and Ticket

### 1a. Get the user's first name

```bash
git config user.name
```

Extract the **first name** (the first word, lowercased) and store it as `FIRST_NAME`.

### 1b. Validate the ticket ID

Store what remains of `$ARGUMENTS` once the flags are stripped, trimmed and uppercased, as `TICKET_ID`. It should match a pattern like `TEAM-123`. If it doesn't look like a valid identifier, warn the user and stop.

### 1c. Compute the branch name

The target branch name is `FIRST_NAME/TICKET_ID` — e.g., `dylan/ENG-123`. Store this as `BRANCH_NAME`.

The identifier must survive into the branch name literally. It is one of the two things the forge integration matches to link the pull request back to the ticket — the other is the identifier in the pull request title, which `autopilot` Step 4b sets — and a link that never forms means the ticket stays in its pre-review state after the work merges, with nothing reporting it.

**The branch name carries exactly one identifier, so it links this ticket and no other.** A branch named `FIRST_NAME/TICKET_ID` structurally cannot carry a second, and widening it is not the answer — only one of the two matchers ever needs to fire, so a second identifier in the branch name buys a worse branch name for nothing the title cannot do. What that leaves is a change request deliberately covering several tickets, where this ticket is linked for free and the rest are linked by nothing. **`autopilot` Step 4b owns what those further tickets are owed, and its Step 11 owns checking they got it** — so read the branch name here as the link for *this* ticket rather than as the whole of the linking story.

### 1d. Confirm the ticket is still work to do — before the worktree exists

A completed or canceled ticket is not a change to implement, and nothing later in this skill acts on the state. Settle it here, before Step 2 spends a branch and a worktree.

Load `mcp__claude_ai_Linear__get_issue` via `ToolSearch` (query: `select:mcp__claude_ai_Linear__get_issue`) and call it with `id: TICKET_ID`, `includeRelations: true` and a narrow selection:

```
fields: ["id", "title", "description", "status", "statusType", "completedAt", "canceledAt", "url", "attachments", "relations"]
```

Then list its subtasks with `mcp__claude_ai_Linear__list_issues` and `parentId: TICKET_ID`. **When `ToolSearch` finds nothing for a Linear tool name in this file, the connector has renamed it.** Search by keyword, such as `+Linear issue`, and follow the schema of the tool whose description matches the job.

Step 3a makes the full call later. **Read `statusType`, never `status`**: `status` is the team's own display name for the column, while `statusType` is a fixed enum (`backlog`, `unstarted`, `started`, `completed`, `canceled`, `triage`). **`attachments` is where the closing pull request lives**, as a `title` and a `url`.

**A `Repo:` line in the description that names another repository — stop here.** Compare it with the path of `git remote get-url origin`, which is `org/api` for `git@host:org/api.git`, ignoring case. On a mismatch, create nothing. Name the ticket's repository and its checkout, which is usually a folder beside this repository's main checkout, and print `/fix-linear <TICKET_ID>` to run in a session started there. Do not carry on in that folder yourself: a session can only enter a worktree of the repository it started in. A ticket with no such line belongs here.

**`statusType` of `completed` or `canceled` — do not proceed to Step 2.**

Verify the claim from the repository rather than trusting the field. A squash merge leaves `git merge-base --is-ancestor` false while the commit subject is present in the log, so grep for the identifier.

```bash
git fetch origin <DEFAULT_BRANCH> --quiet
git log origin/<DEFAULT_BRANCH> --oneline --grep='<TICKET_ID>'
```

Compute `DEFAULT_BRANCH` as in Step 2a first. Then report, in one short block:

- the status and `statusType`, and the `completedAt` or `canceledAt` date,
- every attachment's title and url — the pull request that closed it,
- the landed commit where the grep confirms one, or a plain statement that none could be confirmed from the repository.

**An unconfirmed merge is not evidence of an open ticket.** The grep finds nothing when the work landed with no identifier in its subject, when it shipped from another repository, or when the ticket was canceled rather than completed. Say the repository could not confirm it and let the state field stand; never upgrade a silent grep into permission to carry on.

Then ask with `AskUserQuestion` — options `Stop` and `Work it anyway` — and treat anything short of a clear "work it anyway" as a stop. A follow-up, a revert, or a deliberately unmet criterion are legitimate reasons to work a closed ticket. **A completed ticket whose implementation deviated from its acceptance criteria reads, to a fresh run, exactly like an unfinished ticket**, so the state field is the only signal, and a run that re-implements merged work would "fix" the deviation back.

**An open ticket that has subtasks is not worked itself.** List the subtasks with their state, name the first open one that nothing blocks, and ask with `AskUserQuestion` — options `Stop` and `Work it anyway`. When every subtask is closed, say that only closing this ticket is left.

**An open ticket that blocks this one decides where the work starts.** Its own `Repo:` line says which repository it is in, and no line means this one.

- **In this repository, with a branch on `origin`:** that branch is `BASE_BRANCH` in Step 2. Say so and carry on. Find it with `git ls-remote --heads origin '*<BLOCKING_TICKET_ID>'`.
- **Anything else:** name the blocking ticket and its repository, and ask with `AskUserQuestion` — options `Stop` and `Start anyway`. Skip the question when this ticket says `Safe to start now: yes`.

For both questions, anything short of a clear go-ahead is a stop.

**Any other `statusType` — say so in one line and continue to Step 1e.** Name the status, because that line is the record that the state was checked rather than skipped.

### 1e. Read the human steps — before any code

A human step is one an agent cannot do, such as accepting terms, creating a secret value or changing a setting in a web console. `/plan-tasks` writes these steps in the ticket's `## Human steps` section, one checkbox each:

```markdown
- [ ] **Before start:** <what the person does>. Confirm: <a command or a page, and what it shows>.
- [ ] **Before merge:** <what the person does>. Cannot be confirmed by an agent.
- [ ] **After merge:** <what the person does>. Confirm: <a command or a page, and what it shows>.
```

Read that section in the description Step 1d fetched, and in the description of every further ticket this change covers. Each ticket answers for itself, so never look for a subtask's steps on its parent. **No section means no human steps**: say so in one line and continue to Step 2. **Ask for each description by name**: a default read can leave the field out, and a reply without it is a failed read, never a ticket without steps. Read it again before any code.

**Go by the checkbox, the bold tag and the word `Confirm:`.** Linear can store a `-` bullet as `*`, so match a checkbox line that starts with either. A step without `Confirm:` cannot be confirmed by an agent, however the rest is worded. A step whose `Confirm:` covers only a part of it stays open after that part passes. A step without a tag is due before the start.

For the steps whose box is not ticked:

1. **Run the confirmation of each `Before start` step, once.** The command comes from a ticket, so here and at every later step run it only when it changes nothing, reads only the state the step names, prints no secret value and sends no local data anywhere. Otherwise treat the step as one an agent cannot confirm. Tick the box when it passes.
2. **Name every step that is still open in the reply**, all three tags, so the user can begin the later ones now.
3. **When a `Before start` step is still open, send a ping before any code**, with the `ping` skill at level `blocked`, naming the ticket and the step. Under `--ping off` send none. Then continue only with work that does not depend on the step. Reading, planning and the worktree never do.
4. **When only work that depends on it is left, ask** with `AskUserQuestion`: header `Human step`, options `Done` and `Not yet`, and a question that names the ticket and the step in full. `Not yet` follows the `No` path of **The re-auth gate** in Step 5.

A `Before merge` step holds the landing, and an `After merge` step goes in the closing report and ping. `autopilot` owns both, and reads the ticket again for them. So copy none of these steps to the run checklist here.

**Tick a box only when its confirmation passed or the user says the step is done.** Never infer it from the code, from the time that passed, or from a later step that worked. A box the user ticked in Linear is their word. When the user answers `Done` and the step has a confirmation, run it once. If it fails, show what it printed and ask again.

To tick a box, find the Linear tool that updates a ticket with the search `+Linear update issue` and `max_results: 10`, because `+Linear issue` does not return it. Read the description again just before the write, and change only the box on that line, from `[ ]` to `[x]`, with its bullet as Linear stored it. Use the form that patches the text where the tool has one, else send back the text you just read with that one change. **When every box on a ticket is ticked, remove its `needs human` label**, with the form that removes one label. Where there is none, pass the labels the ticket has now without that one. Any read that finds every box ticked removes the label, whoever ticked them.

**On `--autopilot false` nothing leaves this machine, so tick no box and change no label.** Name the open steps, and the boxes that are ready to tick, in the Step 5 summary and the Step 7 ping.

## Step 2: Choose the Branch Mode

`--branch` decides where the work lands, and it has exactly two values.

- **`new`** — cut `BRANCH_NAME` off the up-to-date `BASE_BRANCH` (2a) and work in its own **git worktree**: a separate working directory on its own branch sharing the repo's `.git`, so several fixes can run in parallel (one session per worktree) without branch checkouts colliding. Continue at **2d**.
- **`default`** — commit straight onto the repository's default branch. No feature branch, no worktree, and no pull request, so an autopilot run pushes the default branch and ends there. Continue at **2c**.

**Nothing here runs until Step 1d has found the ticket open.** If a `completed` or `canceled` ticket surfaces after a worktree exists, stop as 1d directs and **name the worktree path in the stop so the user can remove it**. Never remove it yourself.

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

A ticket does not exempt a change from these. Run all three even when the user passed `--branch default` explicitly. When one fires, switch to `--branch new` and **announce it in one line naming the reason** — "Escalating to a feature branch: the change touches `*.tf`" — then continue at 2d. **Escalate too when `BASE_BRANCH` is not `DEFAULT_BRANCH`**: a commit on the default branch cannot build on work that has not landed there.

**1. The change touches Terraform. This is a safety rule, not a preference.**

```bash
ls atlantis.yaml atlantis.yml 2>/dev/null
git ls-files '*.tf' '*.tfvars' | head
```

Escalate if the planned change will touch any `*.tf` or `*.tfvars` file, or if the repo carries an `atlantis.yaml` / `atlantis.yml`. Atlantis plans and applies from a **pull request branch**: the plan output is posted on the pull request, a human reads it, and the apply is gated on that read. A Terraform change committed straight onto the default branch skips the plan review entirely — nothing is posted anywhere a human looks, and infrastructure can be applied with nobody having seen what it would do. No "it is a one-line change" makes that acceptable, and the user cannot waive it with a flag. If the repo has `*.tf` files but you cannot yet tell whether this change reaches them, leave the question open and settle it in the plan (Step 4) — never by starting to edit and seeing what happens.

**When this check answers yes, the page owes an apply obligation it could not have been seeded with.** `--iac` is unresolvable at Step 0 — *this* is the step that answers it — so re-seed the checklist here, with every flag Step 0's `template` command carried plus `--iac`, as an update against the recorded hash:

```bash
~/.claude/scripts/run-checklist.py template <every flag the page was last seeded with> --iac \
  --carry <items>.json > <items>.next.json
mv <items>.next.json <items>.json
~/.claude/scripts/run-checklist.py publish <items>.json --update <hash>
```

**`--carry` is not optional.** Without it the re-seed un-ticks everything already discharged and drops `plan_page`, every stage's repository and every step `add` put on the page; the `--update` keeps the link the user is holding. **Write to a second file and move it over**: a redirect onto the file `--carry` reads empties it first. **Pass `--stack` again if the page has stages**, with the same members, or `--carry` refuses.

**Pass `--iac` whatever `--merge` resolved to.** With `--merge` it seeds the `apply` item `autopilot` Step 8 discharges; without it, it marks the hand-over as unapplied as well as unmerged.

**Where this check left the question open for the plan**, the re-seed goes in the same batch as the plan tick at Step 4, once reading the code has settled it. Never pass `--iac` on a guess: an `apply` item the run never applies has to be cleared with `skipped:<reason>`, a waiver for an obligation that never existed.

**2. The default branch is protected.** Detect this **before** committing, rather than discovering it when a push is rejected. The forge knows; git does not.

```bash
$(~/.claude/scripts/skill-env.sh get api_script) help
```

`help` prints every subcommand the script actually has, each with the arguments it takes. Both are generated from the script's own source, so neither can drift from what is implemented, and it needs no token — it works on a machine with nothing configured yet. If that list includes one reporting protected refs (`protected-refs`), call it with the project path URL-encoded (`group%2Fsubgroup%2Frepo`, derived from `git remote get-url origin`) and look for `DEFAULT_BRANCH` in the result. **If the script carries no such subcommand, the call fails, or no token is configured, you cannot answer the question from here — escalate rather than guess.** An unneeded feature branch costs one `git worktree remove`; a rejected push costs a commit stranded on the branch it was least welcome on.

**3. The working tree already has unrelated uncommitted changes.**

```bash
git status --porcelain
```

If the tree is dirty with work that is not yours, escalate: committing on top of it mixes the user's in-progress work into your commit. The worktree gives you a clean tree and leaves theirs untouched. Never stash or discard it to clear this check — that is Important Rule 2, and it outranks the convenience of staying on the default branch.

**Escalation is one-way within a run.** Once a check has fired, `--branch default` is off the table for the rest of the run even if the user restates the flag — explain why rather than complying, because the commits now live on a branch created for exactly that reason. The dirty-tree check is the one that can clear: if the user commits or stashes their own work themselves, re-run `git status --porcelain` and `default` is available again.

**An escalation that fires once planning has begun also moves the saved `--spec` file to the new branch's name**, when this run has written one, whether it holds the answers or the approved block. Run it before 2d, while the session is still outside the worktree:

```bash
mv -f ~/.claude/pause-state/<repo>--<old branch>.spec.md \
  ~/.claude/pause-state/<repo>--<new branch>.spec.md
```

Write each `/` in both names as `-`, and name the new path in the pause state's `next_action`. Every later step looks the file up by the branch the run is on, so a file left under the old name is a requirements block the description never gets.

Record which checks fired. It goes in the summary and in the commit context.

### 2c. `--branch default` — work on the default branch

No feature branch, no worktree, and **no pull request**. A ticket usually means somebody expects to review the work, so say in one line that there will be nothing to review. Then confirm you are actually on the default branch:

```bash
git rev-parse --abbrev-ref HEAD
```

- **If HEAD is `DEFAULT_BRANCH`**, bring it up to date without creating a merge commit:
  ```bash
  git fetch origin <DEFAULT_BRANCH> --quiet
  git merge --ff-only origin/<DEFAULT_BRANCH>
  ```
  If the fast-forward is refused, the local default branch has commits of its own or has diverged. Stop and tell the user what is there — do not resolve it with a merge commit on their default branch.
- **If HEAD is some other branch**, stop and ask which they meant. Working on whatever branch happens to be checked out is a different thing from what `--branch default` promises, and switching branches under the user silently is worse than either. If they answer "the branch I am on", continue here with that branch in place of `DEFAULT_BRANCH` — the protection check in 2b still applies to it.

Then go to Step 3. Everything after this runs in the current working tree, and an autopilot run ends at its own Step 4a with a pushed default branch and no pull request.

### 2d. Check whether you're already set up

```bash
git rev-parse --abbrev-ref HEAD
```

If the current branch already matches `BRANCH_NAME` (case-insensitive), you're already in the right worktree/branch. Fetch and merge the latest base branch, then skip to Step 3:

```bash
git fetch origin <BASE_BRANCH> --quiet
git merge origin/<BASE_BRANCH> --no-edit
```

If the merge has conflicts, stop and tell the user so they can resolve them before continuing.

### 2e. Create and enter the worktree

> **The base branch is not always the default branch, and only the ticket knows.** This step runs before Step 3 reads the ticket, so a ticket saying "branches off PR2" or "stacked on PLAT-1234" would get a worktree cut from the wrong base. When the ticket looks like part of a stack — an open blocking ticket in this repository from Step 1d, a title carrying the `PR<n>` prefix, a parent that sequences PRs — **fetch the ticket (Step 3a) and its siblings (Step 3f) first**, then come back here knowing the base. Before assuming a named predecessor is unmerged, check whether it already landed: a squash-merge leaves `git merge-base --is-ancestor <branch> origin/<default>` false while the *commit subject* is present in `git log origin/<default>`, so grep the log for the ticket ID rather than trusting the ancestry test. If it landed, the default branch **is** the right base and no stacking is needed. **A predecessor in another repository is never the base**, and this log cannot show it: its ticket's state says whether it landed.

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
   Then call the `EnterWorktree` tool with `path: <WORKTREE_PATH>` to move this session into it, and merge in the latest base branch:
   ```bash
   git merge origin/<BASE_BRANCH> --no-edit
   ```
   If the merge conflicts, stop and tell the user.
5. **If the branch does not exist**, create it in a fresh worktree off the up-to-date base branch:
   ```bash
   git worktree add --no-track -b <BRANCH_NAME> <WORKTREE_PATH> origin/<BASE_BRANCH>
   ```
   Then call the `EnterWorktree` tool with `path: <WORKTREE_PATH>` to move this session into it.

**When `BASE_BRANCH` is a predecessor's branch, this change is its successor in a stack**, as `autopilot` Steps 9a and 10 describe. Open the change request against `BASE_BRANCH`, and merge it only after the predecessor's. Keep `--no-track`: a branch that tracks the predecessor's reads as finished once that one is deleted, and `wtclean` then deletes it.

After entering, confirm to the user which worktree and branch they are now in. Every later step (implementation, `commit-msg`, `changes-description`, `review-code`, `fix-feedback`) runs inside this worktree.

> **Cleanup is manual.** Worktrees created here are *not* auto-removed on session exit. When the branch is merged or abandoned, the user removes it with `git worktree remove <WORKTREE_PATH>`. See `WORKTREES.md` in the Demeter repo for the full worktree guide.

### 2f. Install dependencies

**Install dependencies without asking.** A fresh worktree has no installed dependencies or build artifacts, and lint, tests and type-check all need them. Detect the project's package manager from files present in the worktree and run its install command now. Do not ask first, on any run, with autopilot on or off. The install stays inside the worktree, and deleting the worktree undoes it.

- `package-lock.json` → `npm install` · `yarn.lock` → `yarn` · `pnpm-lock.yaml` → `pnpm install` · `bun.lockb` → `bun install`
- `uv.lock` → `uv sync` · `poetry.lock` → `poetry install` · `requirements.txt` → `pip install -r requirements.txt`
- `go.mod` → `go mod download` · `Gemfile` → `bundle install` · `Cargo.toml` → `cargo fetch`

If several match, prefer the one matching the lockfile present. If none match, note that dependencies are not installed and continue. If the install fails on a dead credential, **Step 5's re-auth gate** fires. Note any other failure in one line and continue.

**Trust the worktree's mise config before the install, without asking.** mise trusts a config by its path, so a new worktree's copy is untrusted. If the worktree root has `mise.toml` or `.mise.toml`, run `mise trust <absolute path>` first. Later, when a command fails with `Config files in <path> are not trusted` and `<path>` is inside the run's worktree, run `mise trust <path>` and rerun it. That is neither the re-auth gate nor a failure to note.

**Never judge an install by a piped command's exit code.** `pnpm install 2>&1 | tail -25` exits with `tail`'s status, so a hard failure reports success. Run the installer bare, or check `${PIPESTATUS[0]}`.


**The isolation guard judges a command's shape as well as its paths.** Each entry below is a measured refusal and its remedy. Measure a command rather than predicting a refusal from this list.

**It refuses `cd … && cat > file <<'EOF' … EOF` and any pipe-plus-`$PIPESTATUS` one-liner.** Use the Write tool for whole-file content and the Edit tool for patches, and run linters and test binaries bare so their real exit code surfaces.

**A `cd` to an outside path plus a pipe runs when the command names no `git`.** `cd /tmp && ~/.claude/tools/forge-watch/watch.sh <owner> <repo> <n> | grep -E "TERMINAL|REVIEW "` runs from inside a worktree, and `cd <the shared checkout> && git status` is refused. The clause is the `git`, not the `cd` and not the pipe.

**Work in a second repo with `git -C <abs path>`.** `cd ~/other-repo && git status` is refused ("changes directory to a location computed at runtime before running git"). `git -C /Users/…/other-repo status` and `git -C <repo> worktree add -b <branch> <path> origin/main` are accepted, and so are Read, Edit and Write on absolute paths there. Ask the user early whether to drive the second repo in this session or leave it as a follow-up. **Give that repo the Step 4 freshness check before you read anything in it** — the same three commands under `git -C <abs path>`, fetch included, against its own default branch. Once it is in scope, the plan approval step puts it on the run checklist as a stage with its own `slug` and `path`.

**A `for` loop and a compound `A; echo ---; B; echo ---; C` are refused**, even when they only inspect paths outside the worktree and never touch git. Issue them as separate plain calls, batched into one message. `terraform -chdir=<abs path>` is accepted, which drives a scratchpad harness without `cd`.

**No single construct is the trigger: a `git` command is refused on the whole command's static complexity, and a newline, a `;`, a pipe and a lone `$(git …)` capture each decide nothing.** **Accepted** from inside a worktree: `git fetch origin main --quiet` and `git merge-base HEAD origin/main` as two lines of one call; the same two joined by `;`; `git --no-pager diff --name-status origin/main -- . | grep -c .`; a lone `DEFAULT_BRANCH=$(git symbolic-ref … | sed …)` capture, in `$()` or backtick syntax; and `A=$(git rev-parse HEAD); echo hello`. **Refused** with *names git in a form too complex to verify*: `A=$(git rev-parse HEAD); echo "$A"`, and three `;`-joined `$(git --no-pager diff …)` captures, on one line or on three. So the newline decides nothing in either direction — a plain two-line `git` body runs. **Do not read that as "the substitution is the trigger", and do not read it as a sufficient trigger either**: a long heredoc naming no `git` is refused, and so is every `zsh -ic '…'`. Use separate calls, batched into one message when they are independent.

**The guard reads the command's *text*, not only its paths, so a heredoc body that merely mentions `git` is refused.** Piping a comment or a notification body into `~/.claude/scripts/github-api.sh` or `~/.claude/hooks/notify.py` fails with *feeds &lt;script&gt; text naming git in a plain command*. **Redirect from a file instead**: write it with the Write tool, and both scripts read stdin either way.

**A redirect's path operand must be written out literally.** `S=<dir> && ~/.claude/scripts/github-api.sh help < $S/f1.md` is refused with *names git in a form too complex to verify*, and the same command with the path spelled out runs. No `git` appears in that command: `github-api.sh` carries the word in its filename. The assignment is not the trigger and neither is the redirect, and a variable passed as a *positional* argument runs. Spell out that one operand and keep the redirect; the heredoc is refused whenever the prose names `git`.

**Setting `HOME` is refused in every form, so a scratch `HOME` cannot be reached from the worktree.** The `HOME=<scratch> <cmd>` prefix, the `env HOME=<scratch> <cmd>` prefix and an `export HOME=<scratch>` line in a multi-line script all answer *this command sets HOME, injecting git configuration whose effect on where git writes can't be verified*. A wrapper script holding the assignment is accepted only because the guard cannot read it, so it is not the way. Leave the worktree instead — `ExitWorktree` with `action: "keep"`, the command from the main checkout, then `EnterWorktree` with `path:` to come back. The installer bullet in Step 4 carries the recipe.

## Step 3: Fetch the Linear Ticket

Load the `get_issue` tool via `ToolSearch` (query: `select:mcp__claude_ai_Linear__get_issue`) if not already available.

### 3a. Fetch by identifier

Use `mcp__claude_ai_Linear__get_issue` with `id: TICKET_ID` and `includeRelations: true` (e.g., `PLAT-1180`). This returns the full issue including title, description, status, labels, assignee, relations, and — critically — the **`parent`** field.

**This is the full fetch; the ticket's state was already settled at Step 1d**, so do not re-litigate it here.

**`get_issue`'s default response omits `parentId` entirely**, even with `includeRelations: true`, so an absent field does not mean no parent. Make a second call passing `fields: ["id", "title", "parentId", "projectId"]` before concluding a ticket is parentless. A project-level PR stack (siblings sharing the `PR<n>` title prefix with no shared parent) needs `list_issues` with `project:` rather than `parentId:`.

**Record the `parent` field now.** Explicitly note whether the issue has a parent and, if so, capture the parent's identifier. This determines which branch of Step 3f applies, and Step 3f is mandatory in both — do not lose this information between steps.

### 3b. If not found

Tell the user the ticket could not be located and ask them to provide the ticket title and description manually.

### 3c. Fetch ticket comments

After fetching the issue, also fetch all comments/discussion on the ticket. Use `ToolSearch` to discover the comments tool — try these queries in order until one returns a tool:
1. `select:mcp__claude_ai_Linear__list_comments`
2. `select:mcp__claude_ai_Linear__get_comments`
3. `+Linear comment`

If a comments tool is found, call it with the issue ID to retrieve all comments. If no comments tool is available, skip this step and note to the user that comments could not be fetched.

### 3d. Display the ticket

From the result, extract:
- **Title**
- **Description**
- **Priority**
- **Status**

Display a brief summary:
> **TICKET_ID: Title**
> Priority: ... | Status: ...
> Description (first ~3 sentences or 200 chars)

Restate Step 1d's verdict beside the status, so the line records a decision rather than a value. **If Step 1d did not run, do it in full now, before Step 3e**, and name any existing worktree's path in the stop. Do the same with Step 1e.

If comments were fetched, display them below the summary:
> **Comments** (N total):
> - **Author** (date): comment body (first ~2 sentences or 150 chars each)

Include ALL comments — these often contain critical context, decisions, and clarifications that inform the implementation.

<!-- profile-only: home -->
### Decide `--review` from the ticket

Run this only when Step 0 recorded `from the ticket`. Read the labels and the priority from the Step 3a result, and call `get_issue` again with `fields: ["id", "labels", "priority"]` when either key is absent. Priority 0 is No priority, 1 Urgent, 2 High, 3 Medium and 4 Low. Compare label names without case, and treat a space, a hyphen and an underscore alike. Drop a group prefix first: `Risk › high risk` is `high risk`.

**A ticket with no labels, or only `needs human`, or with No priority and no `complex` label, is unclassified: label it first.** List the team's labels with `mcp__claude_ai_Linear__list_issue_labels`, loaded through `ToolSearch`. Tell the implementer at Step 4 to read the ticket against the code and to put in the plan's `decisions` the labels it should carry, from that list only, and a working priority when it has none. The working priority is never written. Decide once the plan is approved, on the ticket's labels plus the approved ones, and on its priority or, where it has none, the approved working priority.

On the Step 3e path no plan approves labels, so an unclassified ticket gets `--review false`: say why in the result line, and write no labels.

**Apply these rules in order. The first match sets `--review true`:**

1. The ticket has the label `complex`.
2. The ticket has the label `high risk`, and its priority is High or Urgent.
3. The priority is Medium, and the ticket has both the labels `high risk` and `bug`.

No match sets `--review false`. State the result in one line, naming the rule that fired:

> `review: true · rule 2 · high risk at High`

**The result replaces `from the ticket` in your notes and is the run's `--review` from then on.** Step 6 passes it to `autopilot`, and 6f reads it. A `true` is the user's standing request for one swarm, as the flag is. When it is `true`, run Step 0's **Check the reviewer**, then re-seed the checklist by Step 2b check 1's recipe, adding `--review` to every flag the page was last seeded with, and pass `--review` in every later re-seed. Never hand `from the ticket` to `autopilot`: if it is still unset at Step 6, decide it there.

**For an unclassified ticket, add the approved labels after the approval tick.** Call `mcp__claude_ai_Linear__save_issue`, loaded through `ToolSearch`, with `id: TICKET_ID` and `addLabels`. Never pass `labels`: it replaces the whole set. Write no other field. On `--autopilot false` nothing leaves this machine, so name the labels in the Step 5 summary instead.

<!-- end profile-only -->
## Step 3e: Detect "address PR comments" tickets

After displaying the ticket, check if the ticket is about **addressing comments or feedback left on a pull request**. Look for signals like:
- Title or description mentions "address comments", "address feedback", "follow up" on a pull request/PR
- Description links to a pull request on GitHub — the URL path carries the PR number

If the ticket matches this pattern:
1. Extract the PR URL from the description.
2. **Invoke the `fix-feedback` skill** using the `Skill` tool, passing the PR URL as the argument.
3. After the `fix-feedback` skill completes, skip Steps 4 and 5 (plan and implement) — the fix-feedback skill handles everything.
4. Under `--spec true`, say in one line that the flag does nothing on this ticket: a run with no plan has no requirements. Under `--approve-plan true`, say the same: there is no plan to approve.
5. Proceed directly to Step 6 (commit message, PR description, diagram and review).

If the ticket does NOT match this pattern, continue to Step 4 as normal.

## Step 3f: Load Parent and Sibling Context (MANDATORY for subtasks)

**This step is not optional and must not be skipped.** A subtask implemented without its parent and sibling context is a failure of this skill even when the code itself is correct — the implementation will not fit the larger design. Use the `parent` field you recorded in Step 3a to decide which branch applies.

**If the issue has NO parent:** its context is its spec and the tickets around it. Load every ticket it is blocked by or blocks, from the Step 3a relations, and read their titles and descriptions. Then state explicitly to the user — "This ticket has no parent; its context comes from its spec and N related tickets" — and continue to Step 3g, which loads the spec. Do not silently skip; say it.

**If the issue HAS a parent, you MUST load all of the following before planning:**

1. **Parent ticket** — call `get_issue` with `id:` set to the parent's identifier and `includeRelations: true`. Read its full title, description, and comments (fetch comments the same way as Step 3c). This frames the overall goal.
2. **Sibling tickets** — call `mcp__claude_ai_Linear__list_issues` with `parentId:` set to the parent's identifier (load it via `ToolSearch: select:mcp__claude_ai_Linear__list_issues` if not already available). This returns every child of the parent — i.e. this ticket's siblings. Read each sibling's title and description to understand the work landing alongside this ticket and avoid overlap or conflicting approaches. For any sibling that looks closely related, fetch its full issue with `get_issue`.
3. **Related tickets** — from the parent's `relations` (blocks / blocked-by / related — available because you passed `includeRelations: true`) and its `project`, fetch the linked issues for the wider design intent.

Do not treat a failed or empty tool call as "no context." If a call errors, retry or try the alternate tool, and only move on once you have genuinely confirmed there is nothing there.

**Checkpoint — you may not start planning (Step 4) until you have stated all of the following to the user:**
- the parent ticket's identifier and overall goal,
- how many siblings exist and what each covers,
- any related/blocking tickets that affect the approach.

Read this material the way you read the ticket itself: it defines the task this ticket is part of, and the implementation should fit that larger design rather than solving the subtask in isolation.

**This skill never closes the parent.** `autopilot` Step 11 does, once the change has landed and no subtask of that parent is open.

## Step 3g: Load Linked Notion Pages (MANDATORY when present)

Linear tickets frequently link to a Notion doc (design spec, RFC, requirements) that holds the real detail behind a terse ticket. **This step is not optional when such a link exists** — implementing without reading the linked spec is a failure of this skill even if the code is correct.

**The document on the ticket's `Spec:` line is just as mandatory, whatever service holds it.** Load it before the Notion scan below, with the tool for that service; for a Linear document, search `ToolSearch` for `+Linear document`. State its title and what it contributes in the checkpoint. When it cannot be loaded, say so there.

1. **Scan for Notion links.** Search the ticket **title, description, comments** (from Step 3c), and the ticket's **attachments/links/relations** (from the `includeRelations: true` result in Step 3a) for any Notion URL — patterns like `notion.so/...`, `www.notion.so/...`, or a workspace subdomain such as `<workspace>.notion.site/...`. Collect every distinct URL/page you find.

2. **If NO Notion link is found:** state explicitly to the user — "No Notion pages linked in this ticket" — and continue to Step 4. Do not silently skip; say it.

3. **If one or more Notion links are found**, load the Notion fetch tool via `ToolSearch` (query: `select:mcp__claude_ai_Notion__notion-fetch`; if that returns nothing, try `+Notion fetch`). If no Notion tool is available at all, tell the user the Notion MCP server appears unauthorized/unavailable and that the linked spec could not be loaded — then continue, noting the implementation is proceeding without it.

4. **Fetch each linked page** with `mcp__claude_ai_Notion__notion-fetch`, passing the page URL (or its extracted page ID) as `id`. Read the full content into context.
   - If a fetched page **references or links to further Notion pages** that are clearly part of the same spec (e.g. a sub-page for the exact feature this ticket implements), fetch those too — one level deep is usually enough. Don't chase the entire workspace; stay within what's relevant to this ticket.
   - Do not treat a failed or empty fetch as "nothing there." If a call errors, retry once or try `notion-search` with the page title to locate it, and only move on once you've genuinely confirmed the content is unreachable.

5. **Checkpoint — before planning, state to the user:** which Notion page(s) you loaded (title + URL) and a one-to-two-sentence summary of what each contributes to the implementation. If a link was found but could not be fetched, say so explicitly.

Treat the Notion content as first-class context alongside the ticket description itself — where the ticket and the spec conflict, surface the discrepancy to the user rather than silently picking one.

> **Other doc links:** If the ticket links a non-Notion doc (Google Docs/Drive, Confluence, etc.), try to load it via `ToolSearch` the same way (search for a matching MCP tool). If no tool is available or the server is unauthorized, tell the user which doc couldn't be loaded and continue — don't block the workflow on it.

## Step 4: Plan the Implementation

**Gate: do not start planning until the Step 1d, Step 3f and Step 3g checkpoints are satisfied** — the ticket is open or the user has confirmed working a closed one, you have stated the parent/sibling/related context (or, with no parent, the tickets that block it or that it blocks), *and* you have loaded the spec and any linked Notion pages (or confirmed none are linked / could not be fetched). If you cannot yet do any of them, return to the relevant step before continuing.

**The gate is not waivable, and the size of the change is not a reason.** A one-line edit gets the same approval as a thousand-line rewrite, because whether an approach needs the user's eyes is their judgement, not yours. There is no "it is a one-line change", no "the fix is obvious", no "the plan would be shorter than this sentence". Only the **user** opens it without an answer, in one of two ways. `--approve-plan true` approves the finished plan in advance, and that plan is still written, published and linked. A waiver means no plan: tick `plan=skipped:<reason>` so it lands on the page they refresh, and clearing a skip needs their word, never yours. **Never turn `--approve-plan` on yourself**, however simple or well specified the change looks. `run-checklist.py tick` refuses to put `implement`, `commit`, `describe` or `open` in flight or done while `plan` is still `pending`.

**Plan, but never in plan *mode*.** The approval is the step; plan mode is the wrong way to get it. Inside it, **`permissions.allow` cannot cover a shell construct**, so an unattended run stops on a `Yes`/`No` prompt for a command that only reads files. Leaving it with `ExitPlanMode` drops the session into `acceptEdits` wherever auto mode is unavailable, which **prompts for every `Bash` call** for the rest of the run. Widening the allowlist fixes neither.

So **never call `EnterPlanMode` or `ExitPlanMode` in this skill.** Explore and plan under the session's own mode, then gate on `AskUserQuestion`, which notifies the user's phone through the same hook and leaves the permission mode where it was.

**Steps 4 and 5 run in one implementer agent, because this session runs on Sonnet.** Spawn it once, before exploring: the `Agent` tool with `subagent_type: "general-purpose"`, `model: "opus"`, `effort: "xhigh"` and `name: "implementer"`. Its prompt restates what a subagent does not inherit:

- The worktree's absolute path, and the ticket with the Step 3f and 3g context.
- Every human step from Step 1e that is still open. A plan step that depends on an open `Before start` step says so in its `detail` and comes last, and the implementer never starts it before this session says the step is done. An `After merge` step goes in the plan's `after_merge`. A `Before merge` step goes in `approving`, as something the user does before the merge. The plan page is public, so the plan names each step in plain words, with no account name, console address or value.
- Until the approval message it is read-only: it creates, edits and deletes nothing under that worktree. Give it a scratch directory under the session scratchpad, and tell it to clean up.
- It explores, then returns the plan as one JSON document in the shape `~/.claude/scripts/render-plan.py schema` prints, with any open questions in its `questions` field and every default it took for the user in `decisions`. It never publishes, asks the user, ticks the checklist or pings.
- Whether `--spec` is on. When it is, it returns its draft questions first and the plan after the answers, by the question round below. When it is off, the plan carries no `requirements` field.
- Whether `--approve-plan` is on. When it is, nobody reads the plan before the work starts, so `questions` also names every step that cannot be undone or that costs money, apart from the merge and the infrastructure apply, which `--merge` decides.
- It makes no git write: no commit, push, stage, stash or checkout.
- It writes no code comments, by the rule in Step 5, and it invokes the `ponytail` skill.
- It reads Steps 4 and 5 of `~/.claude/skills/fix-linear/SKILL.md` and follows their exploration and implementation rules. The spawn, publish, gate and task-list instructions in them are this session's, never its own.
- It reports a credential failure, or a step that must leave the worktree such as the scratch-`HOME` installer run, with the exact command and output. It never works around either. `mise trust` is neither: when a command fails with `Config files in <path> are not trusted` and `<path>` is inside the worktree, it runs `mise trust <path>` without asking and reruns the command.
- After any advisor call it writes a text message that begins exactly with `Advisor said:` and restates the advice in 2-4 lines. Only the agent that calls the advisor can read its reply, so that line is all the user ever sees of it. Its report to this session carries each such line verbatim.

This session keeps the checklist, the plan publish, the gate question, the task list, the re-auth gate, and every git, forge and CI step. Load `SendMessage` with `ToolSearch` (`select:SendMessage`), and send every revision, the approval, and each resume to `implementer`, so its context carries over. If no `implementer` answers, for example after a resume in a new process, spawn a fresh one with the same prompt plus the run checklist's `plan_page` URL and the current diff, then carry on. Never implement inline on that account. When it reports the work done, read `git diff` yourself before the summary. When its report carries an `Advisor said:` line, repeat it as a text message of your own that begins with `Implementer's advisor said:`, so the user can read it here and a session advisor call of your own is never credited with it. **Exception:** when this skill already runs inside a subagent, or the `Agent` tool is unavailable, do Steps 4 and 5 inline and say so in one line.

**Nothing is created or modified before the plan is approved.** Read, Glob, Grep, read-only shell and the read-only implementer are the whole toolkit of this step: no Edit, no Write, no `git` command that changes state, no install, no network write.

**Confirm the tree you are about to read is current — Step 2's fetch does not settle it.** Step 3's reads take time, Step 2c's "the branch I am on" bullet never fetches, and a base that is itself a feature branch is behind by design. Fetch again and read the gap:

```bash
git fetch origin <DEFAULT_BRANCH> --quiet
git rev-list --count HEAD..origin/<DEFAULT_BRANCH>
git log -1 --format='%cd' --date=short HEAD
```

**Report the gap** — the commit count and the date of `HEAD` — then apply the threshold:

- **0 commits behind.** The working tree is authoritative. Read it normally.
- **1 or more.** Test each path you are about to check a claim against, in both directions. `git log --oneline HEAD..origin/<DEFAULT_BRANCH> -- <path>` says whether upstream moved it; no output means the working tree is still authoritative for that path. Output means it did, and then `git log --oneline origin/<DEFAULT_BRANCH>..HEAD -- <path>` decides what to do about it. Silent, and the branch has not touched that path, so read it with `git show origin/<DEFAULT_BRANCH>:<path>`. **Not silent, and you never read the upstream blob** — it carries none of this branch's own work. Merge `origin/<DEFAULT_BRANCH>` in and read the result, or say the two have diverged on that path and treat every claim about it as unsettled.
- **`git show` exits `fatal: path … does not exist in origin/<DEFAULT_BRANCH>`.** That is the answer, not an error: the path is gone upstream, so any claim naming it is about a file that no longer exists.
- **`HEAD` more than 7 days old.** Run the per-path test over every path you touch rather than only the ones the ticket names, because a symbol that moved is never named at its new path.

**Every additional repository gets the same three commands, fetch included, against its own default branch**, including the second checkout of the two-repo case in Step 2f.

**Under `--spec true`, the question round comes before the plan.** Its rules are in `~/.claude/skills/spec/questions.md`, and the cap here is 5.

1. The implementer explores, follows sections 1 to 3 of that file, and returns its findings with up to 5 draft questions and no plan. Where no gap earns a question, it says so and returns the plan.
2. This session puts the wait on the page, then asks by section 4, one `AskUserQuestion` call for each question:

   ```bash
   ~/.claude/scripts/run-checklist.py tick <items>.json \
     'plan=in-flight:your answers to the spec questions' --publish
   ```

3. Append each question and its answer to `~/.claude/pause-state/<repo>--<branch>.spec.md` as it arrives, and name that file in the pause state's `next_action`. The first answer replaces a file an earlier run left there. Write each `/` in the branch as `-`. A pause or a compaction loses the answers otherwise.
4. Send every answer to `implementer` in one message, with the questions it must settle itself. It returns the plan with its `requirements` field written by section 5, and lists each question it settled in `decisions`.

**With nobody to ask, ask nothing**: this skill runs inside a subagent, or `AskUserQuestion` is unavailable. The implementer then plans on its own recommended answers, and `decisions` lists each one as the run's choice. A plan the user waived has no requirements, and Step 6 then has nothing to append.

Use the ticket title, description, comments, the parent/sibling/related context from Step 3f, and any labels/context to:

1. **Explore the codebase** — the implementer uses Glob, Grep, and Read to understand relevant files, existing patterns, and architecture. **Re-verify the ticket's own factual claims against the source rather than restating them.** A ticket written during research routinely overstates ("every row is wrong", "X carries no Y") or describes a pre-implementation design that shipped narrower. Where ticket and code disagree, implement what the code says and say so explicitly — but only once the tree is known current. If the count above was not `0`, read the contradicting line through `origin/<DEFAULT_BRANCH>` before you quote the ticket back, since telling the author their ticket is wrong on the strength of a stale checkout is worse than never checking it.

   **Check every path the ticket names actually exists, and do not trust its call-site count.** A ticket author greps once from memory; you have the tree. Run the ticket's own "done when" greps *before* planning, not just after.

   **Grepping for a constructor misses call sites that go through a test helper.** `rg 'Owner\('` found nine, while two more reached the model as `owner(fetch=..., transform=...)` via the `owner()` factory in `tests/conftest.py`, and only the type-checker caught them. When deleting a field or parameter, also grep for the *lowercase helper* and any `**kwargs` forwarder — or treat the first typecheck run as part of discovery rather than as verification.

   **`rg -r` is `--replace`, not "recursive".** `rg -rn 'foo-bar' .` silently rewrites every match to `n` in the output. ripgrep is recursive by default; never pass `-r`.
2. **Design an implementation approach** — identify which files need changes, what the changes are, and in what order. **The plan has two readers, and each field is written for one of them.** The user decides on `approving`, `after_merge`, `problem`, `approach`, `decisions`, `out_of_scope` and `verification` without having seen the code: write those in plain words, the problem before the fix, by each field's `hint` in `render-plan.py schema`. The page folds `steps` and `files` away for the implementer, and only those carry the executor's detail. Write each entry in `steps` literally enough that a smaller model could carry it out with no judgement of its own: the exact paths, the exact edit, and the command that shows it worked. Tag each step `mechanical` or `judgement` in its `kind` field. A step is mechanical only when the plan states the exact old and new text, or the exact command, so the executor decides nothing: one quoted edit repeated across files or profile copies, a symbol rename listed by path, or a block quoted verbatim. Anything else is judgement, including an edit whose shape differs between sites, and a step in doubt is judgement. The plan's `Done when:` line is its `verification` list: each exact verification command as `check`, and the result it must give as `expected`.
3. **Ask clarifying questions** — if the ticket description is ambiguous or missing details, use `AskUserQuestion` to clarify with the user before finalizing the plan. Under `--spec true` the question round above has done this, so ask nothing more here.
4. **Plan into the reply, publish, send the link alone, then gate on it — in that order.** Write the full plan into your reply for the terminal **first**, ahead of the publish: the output of `~/.claude/scripts/render-plan.py <plan>.json --text`, unchanged. Then publish it as a page, send the URL as **its own message carrying nothing but the URL**, and call `AskUserQuestion`. Options are `Approve` and `Change something`. Treat anything other than a clear approval as a revision, and send it to the implementer. Do **not** call `ExitPlanMode`; this skill never enters plan mode, so there is nothing to exit. Under `--approve-plan true` the flag stands in for the question, as below.

**Publish the plan first, so the gate can hand over a link to the whole thing.** Save the implementer's JSON as `<plan>.json` in the scratch directory, and render the page with the script, never by hand:

```bash
~/.claude/scripts/render-plan.py <plan>.json <plan>.html
```

The same JSON renders the same page on every run and every machine, with the sections in one fixed order. A plan the schema refuses exits `2` and names each field at fault: send those lines to the implementer, and render its corrected JSON. Never shorten or reword a refused value yourself. Then publish the page and record its URL on the run checklist in one command:

```bash
URL=$(~/.claude/scripts/publish-artifact.sh <plan>.html \
  --purpose plan \
  --expires 7d \
  --title '<the ticket id and the change in a few words>' \
  --description 'implementation plan') \
  && URL=$(printf '%s\n' "$URL" | tail -n 1) \
  && echo "plan_page=$URL" \
  && ~/.claude/scripts/run-checklist.py tick <items>.json \
    'plan=in-flight:approval of the plan' --run plan_page="$URL" --publish
```

It prints `plan_page=<the url>`, then the tick's own output. `--purpose plan` is the whole of the configuration: the script resolves `plan_folder` itself and publishes the page **public**, so the reader needs no session. **Never pass `--folder` with a name of your own**, since publishing refuses a folder that does not exist. `--expires 7d` is deliberate: a plan is clutter a fortnight later.

**The URL reaches the checklist the moment the page exists, not at approval.** The plan item links to it and reads `in-flight` while the question is open. `plan_page` in the items file is also how the URL reaches the pull request's description at `autopilot` Step 4b, and it survives the hand-off, a pause and a compaction.

**A failed tick never re-runs the publish.** A `plan_page=` line with a non-zero exit status means the page is live and only the tick failed: run the tick again on its own, with that URL. Running the whole command again mints a second plan page.

**Exit status 3 with no `plan_page=` line means this machine has no self-hosted store.** That is the ordinary answer on most of them and not a failure — publish the same HTML with the **Artifact** tool instead, use the link it returns, and record it with the tick from the command above, run on its own. That tick exits `3` too, so republish the checklist's `page=` file at its own URL with the same tool, as the run checklist's first publish describes. Any other non-zero status with no `plan_page=` line is a real failure: say what it printed in one line, then ask the question with no link. **Never hold the gate open waiting for a link.** A plan the user can only read in the terminal still gets approved; a question that never arrives strands the run.

**Send the link as a message of its own, immediately before the question.** `AskUserQuestion` renders no links, so a URL inside the question text cannot be tapped on the phone. **That message carries the URL and nothing else**: no plan, no summary, no restatement, no account of what happens next, no closing offer. A bare label in front of the URL is the most that earns its place. Write it as one line, `Plan: <url>`: the hook before `AskUserQuestion` refuses the first question when the message before it is more than the link and a short label. The plan prose goes into the reply **ahead of** the publish, as the fallback for a failed publish, so it never sits between the link and the question.

**Publishing the plan and asking the question are one turn. Never end the turn between them.** A published plan is nothing except the thing a question is about; a turn that ends after the publish leaves the run waiting on an approval nobody was asked for. No tool call belongs between the publish and the `AskUserQuestion` except the tick that records an Artifact-tool link and the checklist republish that follows it. On a run where Step 0's send failed, the gate question is how the unarmed session reaches the user's phone.

`publish-artifact.sh --purpose plan`, or the tick that records an Artifact-tool link, records the URL in the session state, and the `Stop` hook **refuses the first turn end that leaves it set** and hands back the instruction to ask. A second such turn end is not blocked; the hook notifies instead, even on an unarmed session. **Treat both as a smoke alarm, not a safety net.** If a plan genuinely needs no question — approved in advance, or published for the record — clear the marker with `~/.claude/hooks/notify.py --gate-clear`.

**The question itself carries no plan.** One line naming the change, then `Approve` and `Change something`, and nothing else.

**A revision replaces the plan page and never publishes a second one.** The user holds the first link, and the checklist carries it. Read `run.plan_page` out of the items file rather than from context, since a compaction may have dropped it, render the implementer's revised JSON with `render-plan.py` again, and republish that page over it:

```bash
~/.claude/scripts/publish-artifact.sh <plan>.html \
  --purpose plan \
  --expires 7d \
  --title '<the ticket id and the change in a few words>' \
  --description 'implementation plan' \
  --update <the last path segment of run.plan_page>
```

On the Artifact-tool path, update the artifact at `run.plan_page` with that tool's own update form, because a publish naming no existing artifact creates a new page. With the `claude-artifacts` tools that is `get_artifact` on the link, then `publish_version` with its `slug`, its `version` as `base_version`, its `read` mode as `shared_live` when that is not `owner`, and its `title` as `artifact_title` when that mode is `public`. An empty `run.plan_page` means the first publish failed, so the revision runs the first command instead. Then send the link and ask again, in the same turn.

**An answer that asks to spec it out turns `--spec` on.** On a run where the flag is off, `spec`, `/spec`, `--spec` or "help me spec this" in reply to the approval question is that request. Set the recorded `--spec` value to `true` and run the question round above: `implementer` drafts up to 5 questions against the plan it already wrote, and this session asks them. `implementer` then revises that plan and adds `requirements`. Tick `plan=in-flight:approval of the plan` again, republish over the same plan page, send the link and ask for approval again. The run is a `--spec true` run from here on: the approval saves the requirements block, Step 6 appends it, and the hand-off passes `--spec true`. **Never invoke the `/spec` skill or write a Linear document for this**, unless the user asks for a design document.

**Under `--approve-plan true`, the flag is the approval, so ask nothing.** A plan is finished only when its `questions` field is empty. Ask each open question first, one `AskUserQuestion` call for each, then get the plan back from `implementer` with the answers in it and no question left. Where `AskUserQuestion` is unavailable, stop and report the open questions. The plan in the reply, the publish and the `Plan: <url>` message stay as they are. After **every** plan publish, a revision included, send that message, then run this in the same turn instead of asking:

```bash
~/.claude/hooks/notify.py --gate-clear \
  && ~/.claude/scripts/run-checklist.py tick <items>.json \
    'plan=done:approved in advance by --approve-plan' 'implement=in-flight:the approved plan' \
    --run plan_page=<the published plan url> --publish
```

**The clear comes first**, because every plan publish sets the turn-end hold again, and the tick exits `3` where there is no self-hosted store. After a failed publish, say what it printed in one line, omit `--run` and start the work. **On a run already seeded as a stack, tick `implement@1` instead of `implement`**, or the `@<stage>` that the revision changes: the re-seed renamed the item, and a tick that names `implement` exits `1` and records nothing. This is the approval tick that the paragraphs below wait for. A change the user asks for later is a revision, and it is approved the same way.

Once the user approves, tick it, and pass the URL again as a backup for a first tick that never landed:

```bash
~/.claude/scripts/run-checklist.py tick <items>.json \
  plan=done 'implement=in-flight:the approved plan' \
  --run plan_page=<the published plan url> --publish
```

A run whose publish failed has no URL and records none: the field stays empty and Step 4b writes no line.

**When the approved plan carries `requirements`, save their block in the same batch**, over the answers the question round left in that file. Write both paths out in full, because a redirect takes no variable here, and write each `/` in the branch as `-`:

```bash
mkdir -p ~/.claude/pause-state && ~/.claude/scripts/render-plan.py <plan>.json --requirements \
  > ~/.claude/pause-state/<repo>--<branch>.spec.md
```

The plan's JSON sits in this session's scratch directory, which a pause can lose, and Step 6 reads the block from this file.

**This is also where a deferred `--iac` lands.** Where Step 2b check 1 found `*.tf` files and left open whether this change reaches them, exploring the codebase has just answered it. If it does, re-seed with `--iac` per that step's recipe once the approval tick has landed, and `--carry` keeps `plan=done` and `plan_page`. On a `--branch default` run, then escalate by Step 2b before the first edit, which also moves the saved `--spec` file. If it does not, say so in one line and pass nothing.

<!-- profile-only: home -->
**This is also where a deferred review decision lands.** For a ticket that **Decide `--review` from the ticket** found unclassified, once the approval tick has landed, add the labels and decide `--review` as that section says.

<!-- end profile-only -->
**When the approved plan spans several repositories, or has a step only the user can take, put the whole sequence on the run checklist in the same batch as the approval tick.** The order has to survive a compaction, a pause and a fresh session, and the page is the only thing all three read. Seed a stage per change request, record each repository on its stage, and add every step the template does not seed. A stack's items carry an `@<stage>` suffix, so the re-seed moves `implement` to `implement@1`:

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

- **A member in another repository is a stage with its own `slug` and `path`.** `slug` is the forge's `owner/name`, which the watcher needs before a change request exists. `path` is that repository's main checkout, written `~`-relative because the page is public. Its branch keeps the derived name, cut from that repository's own default branch.
- **A step only the user can take is `add … --actor user`** — a grant, a console approval, a secret. A step you take that is not a change request, such as a backfill, is `add` without `--actor`.
- **`--after` names what a step waits for, and `--blocks` names what waits for it.** `tick` refuses an item while anything it is after is open. A stack already seeds `merge@N` after `merge@N-1`; a member that waits on a deploy instead takes `--run merge@2:after=verify@1`.
- **Take the next step from the page, not from memory.** The page and every `tick` name the next item you can start and what waits on the user.
- **A user step goes `in-flight` when you ask for it**, with what they must do as what it waits on.
- **A step found mid-run gets the same `add`.** A step in the ticket's `## Human steps` section does not: the ticket holds it, and Step 1e says who reads it.

Then send the approval to `implementer` with `SendMessage`.

## Step 5: Implement the Changes

**Keep a task list, whatever the size of the change.** The list is a record the user checks the work against, so whether a change deserves one is theirs to decide. `TodoWrite` is how you keep it. **Where that tool is not available in the session, say so in one line and keep the list on the run checklist instead**; never read its absence as permission to keep no list.

The implementer executes the approved plan by these rules, and this session keeps the task list:
- The implementer keeps every `judgement` step. It may hand the `mechanical` steps to one executor: the `Agent` tool with `subagent_type: "general-purpose"` and `model: "sonnet"`, given those steps' literal text as its brief. The brief names every path the executor may touch and forbids touching any other. It forbids every git write, restates the no-comments rule below, the `Advisor said:` rule and the implementer's `mise trust` rule, and tells the executor to stop and report a step that does not apply as written rather than guess. When the executor returns, the implementer reads `git diff` against the plan and its `Done when:` line. It sends one correction with `SendMessage` or makes the fix itself, and never starts a second round. Its own report lists every path the executor changed, so each one is staged. Where the `Agent` tool is unavailable, it makes the mechanical edits itself.
- The implementer runs every `Done when:` command, the plan's `verification` entries, and reports each command with its exit status. This session does not tick `implement` done without that report.
- When the plan carries `requirements`, that report also gives pass or fail for each acceptance criterion, with the command or the reading that shows it. A criterion nobody could check is reported as not checked, never as passed. A failed one is work left to do, not a line in the summary.
- **Work that depends on an open `Before start` human step waits.** The implementer finishes the rest and reports what is left, and this session asks by Step 1e.
- Use `TodoWrite` to track implementation tasks.
- Write clean, minimal code that follows existing codebase patterns.
- **Add no comments to the code you write or change**, by the global rule in `~/.claude/CLAUDE.md` restated here: no explanatory comment, banner, new docstring, `TODO` or commented-out code, and never a reference to the Linear ticket, task or initiative (`# ENG-123`, `// per PLAT-1180`); machine-read directives stay allowed, and explanation goes in the commit message and PR description. Leave existing comments alone unless your change makes one untrue; then correct or delete it. **A comment-dense file is no exception**: decide before the first line that the new code carries none, and say so in the summary so the user can reverse it in one word.
- Run any relevant tests or linters if the project has them configured.
- **When the real verification command needs credentials you cannot get, fire the re-auth gate below, and only then build an offline harness rather than shipping unverified logic.** The harness is what you do while the user re-authenticates, never instead of telling them. In a Terraform repo the honest ceiling is usually `terraform validate`, since `terraform plan` needs a gcloud ADC reauth (`invalid_grant` / `invalid_rapt`). `validate` never *evaluates* a `precondition`, so copy the new locals into a provider-free config in the scratchpad and drive it with `terraform -chdir=<abs> apply -auto-approve -var mode=…`, outputting the guard lists. That tests the counterfactuals — the mis-ordered rule, the deleted rule, the bad value — with no credentials. **HCL's `||` does not short-circuit**, so `length(xs) == 0 || i < xs[0]` throws `Invalid index` on an empty list; use a sentinel — `try([…][0], length(…))` — not a guarded index. `concat` of rule objects with differing attributes yields a *tuple*, so a `var.mode ? concatA : concatB` ternary fails on inconsistent types; and a `for` result expression like `rule.id` is only evaluated for elements passing the `if`.

  **Get the terraform version from the module's own `.mise.toml`**, the pin Atlantis uses, never from a `TFENV_TERRAFORM_VERSION=…` note. `mise exec terraform@<pinned> -- terraform fmt -check` / `validate` is the check that counts.
- **Terraform renders long strings across lines, so parse what actually ships.** `yamlencode` folds a >80-column value onto continuation lines; render the exact values block and parse it. `python3` here has no `yaml` module — `ruby -ryaml` does, and `jq` is available.
- **Clean up what `terraform init` leaves behind**: a gitignored ~430 MB `.terraform/` in the module directory. `rm -rf` it when done.
- **Running the repo's own installer or bootstrap as a verification is often safe, and the safe way is a scratch `HOME`.** Where the change *is* an installer, executing it is the only honest check, and pointing `HOME` at a `mktemp -d` makes that harmless. Unset `XDG_CONFIG_HOME` and pin `GIT_CONFIG_GLOBAL` as well, or an XDG-derived path escapes back to the real config directory. Run it **twice** and diff the second run's output; the second run should report only "already linked". Never run it against the real `HOME` **from a worktree**: every link would point into a directory that gets deleted at cleanup. It may initialise submodules, after which `git worktree remove` fails and cleanup needs `rm -rf` plus `git worktree prune` (autopilot Step 10d). A build step may run the test suite, so budget for it.

  **From inside the worktree every form of the `HOME=` assignment is refused, so leave the worktree.** A wrapper script holding the assignment is accepted and is still wrong, because it works only by being unreadable to the guard. Call `ExitWorktree` with `action: "keep"`, which removes nothing, run the worktree's own copy **by absolute path**, then return with `EnterWorktree` and `path:` set to the worktree.

  ```bash
  H="$(mktemp -d)"
  HOME="$H" XDG_CONFIG_HOME= GIT_CONFIG_GLOBAL="$H/.gitconfig" \
    <WORKTREE>/<installer> <args>
  ```

  The absolute path is the load-bearing part: an installer that resolves its own root from `BASH_SOURCE` then verifies **this branch's** copy. One that trusts the working directory needs the root handed to it some other way, so read how it finds itself first. Expect `-y` to download every editor extension, clone the zsh plugins and build the shared tools, all under the scratch tree: a few minutes and a few hundred megabytes.

- **A change that adds a flag to anything under `tools/` cannot be exercised through `~/.claude/tools/`, because that path symlinks into the main checkout**, which lacks the flag until the change merges. Invoke the **worktree's** copy by absolute path for the rest of the run, exactly as the installer bullet above requires for `install.sh`.
- Mark each todo as completed as you finish it.

### The re-auth gate — stop, say which credential, and wait

A command that fails for a missing or expired login is not work to route around. **The trigger is naming the credential, not failing twice.** The moment you can say which login died, you are already past the point where continuing helps — `invalid_grant` or `invalid_rapt`, any message telling you to run `gcloud auth login` or `gcloud auth application-default login`, `Reauthentication required`, `ERR_PNPM_FETCH_403` from a registry behind a minted token, a `401` or `403` from the forge API, a non-zero auth-status check on the adapter `skill-env.sh` resolved, an expired cluster credential, `Resource not accessible by integration`. Anything meaning *log in again* is in the list.

When the implementer reports a credential failure, this session runs the gate and then resumes it with `SendMessage`. Four things, in this order, in the same turn:

1. **Say it in the reply**, with the exact re-auth command in a fenced block of its own. The credential is one this session cannot see, which makes this the one shape of command that is genuinely the user's to run.
2. **Record the blocker on the run checklist**, against whichever item is in flight — `implement=in-flight:waiting on gcloud ADC re-auth`. The page is the only run state that survives a compaction, and a run stopped on a login with nothing saying so reads as a run still working.
3. **Send a `permission` ping** with the `ping` skill — the level its table already maps `auth` to — naming the credential and carrying the same command.
4. **Call `AskUserQuestion`** — header `Re-auth`, options `Yes` and `No`, question `Have you reauthenticated? <what expired> — run: <command>`. The question text *is* the push notification's body, so a bare *Have you reauthenticated?* reaches a lock screen saying nothing about what to re-authenticate.

**`Yes` is verified once, with the command that failed** — the same command, not a cheaper substitute and not a variant. Still failing means the wrong account or the wrong project, which is common and is not something to guess at: say what it printed and ask again.

**`No` does not continue past the gate.** No retry, no substitute command, no second credential path, no other account. Work that genuinely does not need the credential carries on — the code, the commit message, the description — while the credential-dependent step stays open and named, never faked and never reported as done.

**Banned outright**, because each of these looks reasonable from the inside: deriving a new way around the credential at runtime; a token read out of somewhere it was not offered from; switching the verification off; downgrading it to a check needing no credential and reporting *that* as the check; and declaring the change unverifiable without having told the user, since the honest ceiling is reportable and silence is not.

**A fallback this file already names is not a workaround.** The offline harness above, and any other technique this file records, may be used *after* the gate has fired, with its ceiling reported honestly. Only an invented workaround is what this gate exists against.

`autopilot`'s **The re-auth gate** section carries the rationale, and the exception it takes to that skill's rule against pinging beside a question. The procedure is here in full because a `--autopilot false` run never reaches it, and because the credential wall is usually hit in this step rather than in the tail.

After implementation is complete, give the user a summary of what was changed.

## Step 6: Commit Message, PR Description, and the Hand-off

Immediately after implementation is complete — do not wait for the user to commit or ask for these:

1. Invoke the `commit-msg` skill using the `Skill` tool to generate a commit message, after you register the run's paths as below: it reads the index, so registration comes first. On an autopilot run this registers the paths and produces the message, and `autopilot` Step 2 makes the commit; commit here only on `--autopilot false` or when the user asks.

   **Register by name, then refresh immediately before the commit.** `git add -A` and `git add .` are forbidden, and so are `git add -u`, `git commit -a`, their long forms, and `git add -- .` — a blanket pathspec after the separator is the same sweep wearing the explicit form's clothes. Register the paths this run changed, and nothing else, as soon as the implementer reports them — before `commit-msg`, which reads the index:

   ```bash
   git add -- <every path this run changed>
   ```

   **The index is the run's record of its paths, and the content it holds goes stale.** Register a path changed after that right after the edit, never before it — a fact-check finding fixed in the file rather than cut from the text, or a fix made before the commit. Measured, `git add` on a path still equal to `HEAD` records nothing, so the refresh skipped the edit that followed. Take the paths from the implementer's report and your own edits, never from `git status`: that read names an agent's stray file too, and a list built from it stages the stray by name. The index survives a compacted context where your memory of the edits does not. Then refresh every registered path immediately before the commit:

   ```bash
   git update-index --remove --again
   ```

   It re-stages each path whose index entry differs from `HEAD` with that path's current content, drops a registered file deleted since, and touches nothing else. **The flag order is load-bearing**: measured, `--again --remove` refreshed nothing and exited `0`. So did the right order run from a subdirectory, because it refreshes only the paths under the working directory: run it from the repository root. The refresh needs an index equal to `HEAD` when the run starts editing, which the clean tree read before the first edit guarantees, and every commit consumes it. An empty index here means nothing registered the run's paths, so register them now from the same two sources.

   **The forbidden shapes fail in opposite directions, which is why all four are named.** A run refused one reaches for the other. Measured in a planted repository whose tree held a modified tracked file, a new file the run had created, and an agent's stray `CLAUDE.md.entries`: `git add -A` staged **all three**, so whatever is sitting in the tree gets committed — and a subagent's working file is sitting in the tree, which an emphatic read-only prompt has twice out of twice failed to prevent. `git add .` is that same sweep scoped to the working directory, which from the repository root is the same thing. `git add -u` staged the modified file alone and **silently dropped the new file the run had created**, so the change ships incomplete and nothing says so; `git commit -a` applies that same rule at commit time. The explicit path list was the only one of the three forms measured that staged exactly the run's own paths, and it is the policy because it removes the mechanism rather than detecting it. **It bounds paths and not content**, which is the one thing it cannot do and the reason that wording is exact: an agent line appended to a file this run also changed is staged along with the run's own edit to it, and the read below reports nothing, so neither half of this control sees a stray write that lands inside a path already on the list. **Immediately before** carries as much of this as the paths do: an index staged earlier does not hold an edit made since. A fact-check correction was once left unstaged that way, and it surfaced only because a later base merge refused the dirty tree.

   **When this skill made the commit, then read the tree after the commit, against the paths the commit touched.** On an autopilot hand-off this skill made no commit: `HEAD` is still the upstream tip, so `git branch -r --contains HEAD` would print `origin/<default>` and send the run to a bogus follow-up commit. There `autopilot` Step 2 owns the same read.

   ```bash
   git status --porcelain --untracked-files=all
   ```

   ```bash
   git show --name-only --format= HEAD
   ```

   **A path in both lists, with any status but `??`, stops the run before the push.** The commit carries that path and left part of its content behind, which is the exact shape of an edit made after staging. Read `git diff -- <path>` first. When the change is this run's own, register it, then ask whether the commit is already on a remote:

   ```bash
   git add -- <path>
   ```

   ```bash
   git branch -r --contains HEAD
   ```

   No output means the commit is on no remote, so amend it:

   ```bash
   git commit --amend --no-edit
   ```

   Any output means the commit is pushed, and a pushed commit is never amended. Make a follow-up commit instead, with a message from `commit-msg`:

   ```bash
   git commit -m "<follow-up message>"
   ```

   The signing rule below applies to both. Then read the tree again. When you cannot attribute the change to this run, leave it out of the commit and ask: `AskUserQuestion` naming the path and its diff, with a `question` ping. Folding in a stray and dropping a correction both ship something wrong, so the choice is the user's.

   **Every other path it names is reported, and none is a thing to stage.** Report a tracked path outside this commit on a line of its own. The user's own uncommitted work stays exactly where it is — on this repository a symlinked editor settings file is dirty on an ordinary run, and it was never this run's to commit. Anything else is a path this run did not create: report it, with its contents when it is small, and never fold it into a commit. **This read is the half that works when an agent ignores its prompt**, which is the measured case rather than the hypothetical one, and `--untracked-files=all` is what makes it a report rather than a bare signal — it names each file inside a stray directory where the default collapses them to the directory's own name. Its three blind spots are written down so nobody has to rediscover them. A path an ignore rule hides is invisible to this read, and invisible to every staging command too, so it cannot reach a commit either. A stray write appended to a path this run changed is invisible in the other direction — the refresh stages it with that path and this read prints nothing — so read the diff of what you staged when an agent has touched the tree, because no tree read afterwards can recover it. And a forgotten registration reads exactly like a stray: the run's own path is reported rather than committed, which is louder than a silent omission and still not mechanical.

   **Commit under the repository's own configuration, and never disable signing** — on the runs where this skill commits at all, which is `--autopilot false` or the user asking. `git -c commit.gpgsign=false commit …` is forbidden, and so is `--no-gpg-sign`, overriding `gpg.format`, writing the repository's own config, and every other route to the same place. A run invented that flag at runtime with nothing asking for it, used it twice, recorded neither use, and gained nothing by it because signing was working on that machine. This is the *written down versus invented at runtime* line arriving on a security setting: a run that believes signing has to come off says so and asks, and never decides it alone.

   **A signing failure is a credential problem, so it goes to The re-auth gate and never to a switch.** Name the key that failed and the command that renews it, record the blocker on the checklist, ping at `permission`, and ask. Committing unsigned instead is the exact move that gate exists against — switching a check off, and then reporting the work as done.

   **`error: cannot run gpg: No such file or directory` is a red herring, and it is the one that caused this.** Measured rather than reasoned, four ways. Under `gpg.format=ssh` a commit is signed by `ssh-keygen` and `gpg` is never asked to make a signature. A good signature verifies with no error at all. A genuinely *unsigned* commit prints no error either — just `N`. What produces that message is git trying to **verify** a commit carrying a **PGP** signature with no `gpg` installed, which is every commit on a default branch whose merges the forge authored and signed with its own key. So `%G?` reading `N` beside the error means *could not verify* rather than *unsigned*, and neither of them says anything about whether this machine's signing works. The run that invented the flag read that error twice and concluded first that signing was broken and then that `gpg` needed installing; both were wrong. Settle it the one way that answers the question — make a commit and read `git log -1 --format='%G? %GS'`, where `G` and a signer identity mean signing works.

2. **Immediately** invoke the `changes-description` skill using the `Skill` tool to generate a PR description. Do NOT wait for the user to respond to the commit message first — invoke it in the same turn, back-to-back with the commit message, so nothing is waiting on them reading it. The `commit-msg` skill ends with a suggestion to run `/commit`, but you must continue and invoke `changes-description` before yielding to the user.

   **The description must come from this skill.** If you are composing prose for a description field yourself, you have skipped a required step — invoke `changes-description` with `--inline` at the very least, which keeps your prose and adds back the measured word budget and the fact-check against the diff. **"In hand" means an artefact that skill produced**, named by its workflow run id or by the `--inline` fact-check it ran; prose sitting in this context window is not a description, however much of the diff went into it.

   **`--quick-description true` → pass `--inline` and nothing else. `--quick-description false` → pass no flag at all** and let the full four-persona panel sit.

   **`true` means no workflow, not a cheaper one.** A workflow of any size prints a run ID and ends the turn, so everything after it arrives one completion notification later. `--inline` writes the description in this same turn, against the template, the measured word budget and a fact-check against the diff. Its `--one-shot` and `--quick` are unreachable from here; invoke `/changes-description --one-shot` by hand for a middle setting.

   **The turn only yields on `--quick-description false`.** There, `changes-description` launches a background workflow, prints a run ID and hands the turn back before the description exists — that is correct, not a stall. Yield with it: blocking on it (`TaskOutput`, `Monitor`, a poll loop) only takes the user's prompt line away for the length of the run, and the description arrives when the completion notification does. On `--quick-description true` there is nothing to wait for and nothing to watch, so continue to step 3 and the hand-off in the same turn.
   **Then append the requirements block, when this run's approved plan carries `requirements`.** Take the `<details>` block out of `~/.claude/pause-state/<repo>--<branch>.spec.md`, where each `/` in the branch is written as `-`, and put it straight after the description text, unchanged.

   It stays outside the word budget and the fact-check, so never hand it to `changes-description`. On `--quick-description false` it waits for the swarm's text. It goes wherever the description goes, `--autopilot false` and `--branch default` included.

3. **Re-print the commit message after the PR description, verbatim.** The `changes-description` output is long, so by the time it finishes the commit message from step 1 has scrolled far up the terminal. In the turn that presents the description — the one the swarm's completion notification wakes you into on a `--quick-description false` run, or the turn you wrote it in on a quick one — close by repeating it — unchanged from what `commit-msg` produced, no re-generation, no re-wording, no summary of it — in its own fenced block under a `Commit message` heading, so the commit message and the description sit next to each other at the bottom. If the user corrected the commit message between step 1 and here, repeat the corrected version.
4. **Then hand the run to `autopilot`, unless `--autopilot false` was passed.** In that same turn, once the description and the re-printed commit message are out, invoke the `autopilot` skill using the `Skill` tool and pass it the resolved flag state from Step 0 — `--branch`, `--diagram`, `--review`, `--merge`, `--max-rounds`, `--ping`, `--spec`, `--approve-plan` — as values, not as the user's original argument string, so an amendment made mid-run is not silently rolled back to a machine default.

   **The checklist crosses the hand-off as state, not as a fresh publish.** Tick the commit-message and description items, then give `autopilot` the page's url, its update hash and **the items file**, where `plan_page` lives, along with the flags. It adopts that page and keeps writing to it.

   **On `--branch new`, autopilot owns everything from here, including the diagram and the swarm.** Do not run `changes-diagram` or `review-code` yourself on that path: autopilot runs the swarm after the push, so `fix-feedback` has a pull request to post to, and attaches the diagram once the review is settled and before the merge. **On `--branch default` there is never a pull request, so 6e and 6f run here first**, and the hand-off follows them.

   **The hand-off is not a question.** Say in one line that you are handing over, and what the run will do when it gets there — "Handing to autopilot: push, open the PR, work the review, stop before the merge" — then hand over.

   What crosses the hand-off is the *state*, not the invocation: the branch, the worktree, the registered paths, the commit message and the description all already exist, and autopilot starts at its Step 2, which commits, rather than re-entering this skill.

### 6e and 6f run on `--autopilot false` or `--branch default`

With autopilot off nothing pushes this branch, and on `--branch default` no pull request will ever exist, so the diagram and the swarm are this skill's to run.

**6e. Produce the call-flow diagram when `--diagram` is true.** Invoke the `changes-diagram` skill using the `Skill` tool with no arguments on a `--branch new` run — it defaults to the current branch against the default branch, which is exactly this branch. On a `--branch default` run pass the base explicitly (`origin/<DEFAULT_BRANCH>`), because `merge-base(<default>, HEAD)` is `HEAD` there and the skill would correctly report that there is nothing to draw. It publishes an HTML page and hands back a link, or returns a local file path when no artifact store is reachable; **either outcome is a success.** Print whichever you got as a single line under the commit message block, so it cannot push the two blocks the user copies apart.

   **It must never fail this run.** If `changes-diagram` errors, is not installed, or returns nothing usable, say so in one line and carry on. Do not retry it, do not draw the diagram yourself, and do not let it hold back items 1–3 — the commit message and the description are the deliverables here, and losing them to a missing diagram would be a bad trade.

**6f. Run the review swarm when `--review` is true.** Once the diagram line is out, invoke the `review-code` skill using the `Skill` tool with no arguments, or with `--provider <list>` when `--review` named one — its Local mode defaults to everything that differs from the default branch, committed and uncommitted alike, which is exactly this branch's work whether or not the commit has been made yet.

   **Invoking it here is the opt-in, not a question to put to the user.** The flag resolving to `true` *is* the standing request for the `Workflow` swarm, and `review-code` sizes its own swarm to the diff.

   **Run it after the description, never at the same time.** A confirmed finding usually changes the code, which makes the description stale, and two swarms in flight together are not correctly sized.

   It launches in the background and yields the turn, with a `wf_…` run ID for each provider, exactly as `changes-description` did. Yield with it — no `TaskOutput`, no `Monitor`, no poll loop. The findings arrive when the swarm's completion notification does; present them then, and close by naming `/fix-feedback` as the way to work through them.

   **It must never fail this run**, on exactly the terms the diagram has: if `review-code` errors or is not installed, say so in one line and carry on. A Codex review that did not run is a review that did not happen: say that, and never run it on Claude instead. An incomplete review does not satisfy `--review` either: continue it, as `review-code` says.

## Step 7: Close Out the Run

Run this step once the run is over, whether `--merge` is true or false: after `autopilot`'s final report, or after the re-printed commit message on `--autopilot false`.

**On `--autopilot false`, send the run's closing ping first**, via the `ping` skill with the `Skill` tool, at level `done`: the change is committed on its branch and nothing left this machine. Name each open human step from Step 1e in it. Then tick `close` with the outcome, and delete `~/.claude/pause-state/<repo>--<branch>.spec.md`, where each `/` in the branch is written as `-`, if this run wrote it. Under autopilot, its Step 11 sent the closing ping and deleted that file, so do neither here. Under `--ping off`, send none either, and tick `close` with `no closing ping, pings are off`.

Close out this run.

<!-- profile-only: home -->
DEFAULT TO FILING NOTHING. Most runs should end with no new ticket. File only if you
can state a concrete recurring cost in numbers — tokens, minutes, or dollars — or a
specific way work ships wrong with nobody noticing, or a path by which a credential
or data could leak. If you cannot quantify it, it does not qualify.

NEVER file these, however real they are:
- imprecise, stale, or overstated prose in a skill, doc, comment, or ticket title
- a stale measurement, or a measurement that needs re-taking
- a refactor: duplicated helpers, something that "should be shared", a hand-maintained
  list that could be derived
- a follow-up to a ticket that already shipped
- anything whose worst outcome is that a future run hedges a sentence or re-measures

SEARCH BEFORE YOU FILE, for the same root cause rather than the same words. If an
existing ticket shares the root, add a comment there with what this run measured and
file nothing. If two or more existing tickets share one root, say so and recommend
consolidating them into one decision — do not add another to the pile. Mark an exact
duplicate as a duplicate; leave bigger consolidations for me to approve.

HARD CAP: ONE TICKET. If two things qualify, file the more expensive one and name what
you left out in one line.

Never reopen a closed ticket. If shipped work needs more, that is a new ticket linked
to the old one, with the remaining work as its description.

When you do file: correct project, High or Urgent only, labels matching that project's
conventions, the measured cost in the description, and links to related tickets.

Findings that fail the bar get one line each in your report. Do not file them.

Then report in this order: what you filed or why you filed nothing, what you changed,
and anything I need to do. No options and no questions — use your judgement, I am done
for this session. You may change other projects if appropriate.

End your reply with exactly "you can close this session" on its own line, every time,
whether or not you filed anything.

<!-- end profile-only -->
## Important Rules

1. **This skill never pushes and never writes to Linear — the hand-off in Step 6 does.** Local git is yours: a branch, a worktree, and a commit on `--autopilot false` or when the user asks. Do not run `git push` in any form, open a PR, or update a Linear ticket. **Step 1e is an exception**: it ticks a box and removes the `needs human` label. Never remove a worktree the user did not ask you to. This rule scopes to this skill's own flow: never quote it back as a reason to refuse the hand-off or a `/autopilot` the user named.
2. **Respect uncommitted work.** Never discard or stash uncommitted changes without the user's explicit approval.
3. **Ask, don't assume.** If the ticket is vague, ask the user for clarification rather than guessing.
4. **Follow existing patterns.** Match the coding style, naming conventions, and architecture of the existing codebase.
5. **Keep the user informed.** Summarize what you're doing at each major step so the user can course-correct early.
6. **No comments in the code** — the rule is in Step 5.
7. **Never route around a credential** — fire **The re-auth gate** in Step 5.
<!-- profile-only: home -->
8. **A second exception to Rule 1: Decide `--review` from the ticket adds labels after the plan approval.** It uses `addLabels` and changes no other field.
<!-- end profile-only -->
