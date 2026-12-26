## Step 3: Fetch the Linear Ticket

### 3a. Fetch by identifier

Use `mcp__claude_ai_Linear__get_issue` with `id: TICKET_ID` and `includeRelations: true`. It returns the full issue, with its relations and the **`parent`** field. Step 1d already settled the ticket's state, so do not re-litigate it here.

**`get_issue`'s default response omits `parentId` entirely**, even with `includeRelations: true`. Make a second call passing `fields: ["id", "title", "parentId", "projectId"]` before concluding a ticket is parentless. A project-level MR stack (siblings sharing the `MR<n>` title prefix with no shared parent) needs `list_issues` with `project:` rather than `parentId:`.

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

## Step 3e: Detect "address MR comments" tickets

Check if the ticket is about **addressing comments or feedback left on a merge request**: its title or description mentions "address comments", "address feedback" or "follow up" on a merge request/MR, or its description links to a merge request on GitLab.

If the ticket matches this pattern:
1. Extract the MR URL from the description.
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

## Next

Open `~/.claude/skills/fix-linear/plan.md` for Step 4. On the Step 3e path, open `~/.claude/skills/fix-linear/deliver.md` for Step 6.
