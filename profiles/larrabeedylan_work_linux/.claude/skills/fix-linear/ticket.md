## Step 1: Identify the User and Ticket

### 1a. Get the user's first name

```bash
git config user.name
```

Extract the **first name** (the first word, lowercased) and store it as `FIRST_NAME`.

### 1b. Validate the ticket ID

Store what remains of the invocation's arguments once the flags are stripped, trimmed and uppercased, as `TICKET_ID`. If it does not match a pattern like `TEAM-123`, warn the user and stop.

### 1c. Compute the branch name

The target branch name is `FIRST_NAME/TICKET_ID`, such as `dylan/ENG-123`. Store this as `BRANCH_NAME`.

The identifier must survive into the branch name literally: the forge integration matches it there, or in the merge request title, to link the merge request to the ticket. A link that never forms leaves the ticket in its pre-review state after the merge, with nothing reporting it.

**The branch name carries exactly one identifier, so it links this ticket and no other.** It structurally cannot carry a second, and widening it is not the answer. For several tickets, **`autopilot` Step 4b owns what those further tickets are owed, and its Step 11 owns checking they got it**, in `~/.claude/skills/autopilot/open.md` and `~/.claude/skills/autopilot/close.md`.

### 1d. Confirm the ticket is still work to do — before the worktree exists

A completed or canceled ticket is not a change to implement, so settle this before Step 2 spends a branch and a worktree.

Load `mcp__claude_ai_Linear__get_issue` via `ToolSearch` (query: `select:mcp__claude_ai_Linear__get_issue`) and call it with `id: TICKET_ID`, `includeRelations: true` and a narrow selection:

```
fields: ["id", "title", "description", "status", "statusType", "completedAt", "canceledAt", "url", "attachments", "relations"]
```

Then list its subtasks with `mcp__claude_ai_Linear__list_issues` and `parentId: TICKET_ID`. **When `ToolSearch` finds nothing for a Linear tool name in this skill, the connector has renamed it**: search by keyword, such as `+Linear issue`, and follow the schema of the tool whose description matches the job.

**Read `statusType`, never `status`**: `status` is the team's own display name for the column, while `statusType` is a fixed enum (`backlog`, `unstarted`, `started`, `completed`, `canceled`, `triage`). **`attachments` is where the closing merge request lives**, as a `title` and a `url`.

**A `Repo:` line in the description that names another repository — stop here.** Compare it with the path of `git remote get-url origin`, which is `org/api` for `git@host:org/api.git`, ignoring case. On a mismatch, create nothing: name the ticket's repository and its checkout, usually a folder beside this one's main checkout, and print `/fix-linear <TICKET_ID>` to run in a session started there. Do not carry on in that folder yourself: a session can only enter a worktree of the repository it started in.

**`statusType` of `completed` or `canceled` — do not proceed to Step 2.**

Verify the claim from the repository. A squash merge leaves `git merge-base --is-ancestor` false, so grep the log for the identifier, with `DEFAULT_BRANCH` from Step 2a:

```bash
git fetch origin <DEFAULT_BRANCH> --quiet
git log origin/<DEFAULT_BRANCH> --oneline --grep='<TICKET_ID>'
```

Then report, in one short block:

- the status and `statusType`, and the `completedAt` or `canceledAt` date,
- every attachment's title and url — the merge request that closed it,
- the landed commit where the grep confirms one, or a plain statement that none could be confirmed.

**An unconfirmed merge is not evidence of an open ticket.** The work can land with no identifier in its subject, ship from another repository, or be canceled. Let the state field stand; never upgrade a silent grep into permission to carry on.

Then ask with `AskUserQuestion` — options `Stop` and `Work it anyway`. **A completed ticket whose implementation deviated from its acceptance criteria reads exactly like an unfinished one**, and a second run would "fix" the deviation back.

**An open ticket that has subtasks is not worked itself.** List the subtasks with their state, name the first open one that nothing blocks, and ask with `AskUserQuestion` — options `Stop` and `Work it anyway`. When every subtask is closed, say that only closing this ticket is left.

**An open ticket that blocks this one decides where the work starts.** Its own `Repo:` line says which repository it is in, and no line means this one.

- **In this repository, with a branch on `origin`:** that branch is `BASE_BRANCH` in Step 2. Say so and carry on. Find it with `git ls-remote --heads origin '*<BLOCKING_TICKET_ID>'`.
- **Anything else:** name the blocking ticket and its repository, and ask with `AskUserQuestion` — options `Stop` and `Start anyway`. Skip the question when this ticket says `Safe to start now: yes`.

For all three questions, anything short of a clear go-ahead is a stop.

**Any other `statusType` — say so in one line that names the status, and continue to Step 1e.**

**Before Step 1e, move the ticket to In Progress, so that no other session picks it.** Do this when the ticket is work to do and its `statusType` is `triage`, `backlog` or `unstarted`. Read the states of the ticket's team and set the one whose type is `started`, with the lowest position where there are several. Never go by a state's name. Find the update tool with the search `+Linear update issue` and `max_results: 10`, and change no other field.

- **Leave a `started` ticket as it is**, and never move a completed or canceled one back, not even on `Work it anyway`.
- **On `--autopilot false`, move nothing.**
- **A move that fails never stops the run.** Say so in one line and continue.

## Next

When the ticket is work to do, open `~/.claude/skills/fix-linear/human-steps.md` for Step 1e.
