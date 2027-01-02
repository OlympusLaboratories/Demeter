## Step 1: Identify the User and Ticket

### 1a. Get the user's first name

```bash
git config user.name || id -un
```

Extract the **first name** (the first word, lowercased) and store it as `FIRST_NAME`. Outside a repository git can have no name, and the account name stands in for it. **Never build a branch name with an empty first name.**

### 1b. Validate the ticket ID

Store what remains of the invocation's arguments once the flags are stripped, trimmed and uppercased, as `TICKET_ID`. If it does not match a pattern like `TEAM-123`, warn the user and stop.

### 1c. Compute the branch name

The target branch name is `FIRST_NAME/TICKET_ID`, such as `dylan/ENG-123`. Store this as `BRANCH_NAME`.

The identifier must survive into the branch name literally: the forge integration matches it there, or in the merge request title, to link the merge request to the ticket. A link that never forms leaves the ticket in its pre-review state after the merge, with nothing reporting it.

**The branch name carries exactly one identifier, so it links this ticket and no other.** It structurally cannot carry a second, and widening it is not the answer. For several tickets, **`autopilot` Step 4b owns what those further tickets are owed, and its Step 11 owns checking they got it**, in `~/.claude/skills/autopilot/open.md` and `~/.claude/skills/autopilot/close.md`.

### 1d. Confirm the ticket is still work to do — before the worktree exists

A completed or canceled ticket is not a change to implement, so settle this before Step 2 spends a branch and a worktree.

**Step 0 already read the ticket this way**, so use that read here.

**Find every Linear tool by keyword, never by a remembered name**, because the connector has renamed its tools before. Put the verb in the `ToolSearch` query: a noun alone, such as `+Linear issue`, returns only tools that create and change. `+Linear retrieve entities` finds the one that reads a ticket or a document. Its own schema wins over any field name in this skill.

Read `TICKET_ID` with it, and select the fields by name in `selectByType`, because a default read leaves most of them out:

```
{"Issue": {"title": true, "description": true, "status": true, "statusType": true, "completedAt": true, "canceledAt": true,
  "url": true, "team": true, "attachments": true, "pullRequests": true,
  "relations": {"select": {"relationType": true, "direction": true, "issue": {"select": {"identifier": true, "title": true, "statusType": true}}}},
  "subIssues": {"select": {"identifier": true, "title": true, "statusType": true}}}}
```

**`subIssues` holds the ticket's subtasks, and it comes in pages**: while `hasMore` is true, read the next page with an `offset`. A field that is missing from the reply is a failed read, never an empty one.

**Read `statusType`, never `status`**: `status` is the team's own display name for the column, while `statusType` is a fixed enum (`backlog`, `unstarted`, `started`, `completed`, `canceled`, `duplicate`, `triage`). **The closing merge request is in `pullRequests` or in `attachments`**, as a `title` and a `url`, so read both.

**`statusType` of `completed`, `canceled` or `duplicate` — do not proceed to Step 2.**

Verify the claim from the repository that the `Repo:` line names, or from the one that the shell stands in when there is no such line. **When the shell does not stand in it, skip both commands** and say that no landed commit could be confirmed. A squash merge leaves `git merge-base --is-ancestor` false, so grep the log for the identifier, with `DEFAULT_BRANCH` from Step 2a:

```bash
git fetch origin <DEFAULT_BRANCH> --quiet
git log origin/<DEFAULT_BRANCH> --oneline --grep='<TICKET_ID>'
```

Then report, in one short block:

- the status and `statusType`, and the `completedAt` or `canceledAt` date,
- the title and url of each entry in `pullRequests` and `attachments` — the merge request that closed it,
- the landed commit where the grep confirms one, or a plain statement that none could be confirmed.

**An unconfirmed merge is not evidence of an open ticket.** The work can land with no identifier in its subject, ship from another repository, or be canceled. Let the state field stand; never upgrade a silent grep into permission to carry on.

Then ask with `AskUserQuestion` — options `Stop` and `Work it anyway`. **A completed ticket whose implementation deviated from its acceptance criteria reads exactly like an unfinished one**, and a second run would "fix" the deviation back.

**An open ticket that has subtasks is not worked itself.** List the subtasks with their state, name the first open one that nothing blocks, and ask with `AskUserQuestion` — options `Stop` and `Work it anyway`. When every subtask is closed, say that only closing this ticket is left.

**An open ticket that blocks this one decides where the work starts.** Its own `Repo:` line says which repository it is in, and no line means this one.

- **In this repository, with a branch on `origin`:** that branch is `BASE_BRANCH` in Step 2. Say so and carry on. Find it with `git ls-remote --heads origin '*<BLOCKING_TICKET_ID>'`. Run that only while the shell stands in this repository. In any other folder, and outside every repository, do this check after Step 2 has settled the repository, or take the blocker as *Anything else* when Step 2 finds that no file changes.
- **Anything else:** name the blocking ticket and its repository, and ask with `AskUserQuestion` — options `Stop` and `Start anyway`. Skip the question when this ticket says `Safe to start now: yes`.

For all three questions, anything short of a clear go-ahead is a stop.

**Any other `statusType` — say so in one line that names the status, and continue to Step 1e.**

**Before Step 1e, move the ticket to In Progress, so that no other session picks it.** Do this when the ticket is work to do and its `statusType` is `triage`, `backlog` or `unstarted`. Read the states of the ticket's team and set the one whose type is `started`, with the lowest position where there are several. Never go by a state's name. Write down the state that the ticket had, beside the ten flag values, because a stop in Step 2 puts it back. Find the update tool with the search `+Linear update issue` and `max_results: 10`, and change no other field.

- **Leave a `started` ticket as it is**, and never move a completed or canceled one back, not even on `Work it anyway`.
- **On `--autopilot false`, move nothing.**
- **A move that fails never stops the run.** Say so in one line and continue.

## Next

When the ticket is work to do, open `~/.claude/skills/fix-linear/human-steps.md` for Step 1e.
