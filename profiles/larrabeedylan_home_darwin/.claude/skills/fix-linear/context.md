## Step 3: Fetch the Linear Ticket

### 3a. Fetch by identifier

Read `TICKET_ID` with the tool that Step 1d found, and select by name `title`, `description`, `status`, `statusType`, `priority`, `labels`, `url`, `parentIssue`, `project`, `projectInitiatives`, `relations`, `attachments`, `pullRequests` and `comments`. Step 1d already settled the ticket's state, so do not re-litigate it here.

**A default read leaves out `parentIssue`, `relations` and `comments`.** `parentIssue: null` means that the ticket has no parent. A reply without the field is a failed read, so ask for it by name before concluding a ticket is parentless. For a project-level PR stack (siblings sharing the `PR<n>` title prefix with no shared parent), list the issues of the ticket's `project` instead, with the tool that `+Linear list issues` finds.

**Record now whether the issue has a parent, and its identifier.** Step 3f is mandatory either way.

### 3b. If not found

Tell the user the ticket could not be located and ask them to provide the ticket title and description manually.

### 3c. Fetch ticket comments

The comments are the ticket's `comments` field, each with its `replies`. No tool lists them apart. When the Step 3a reply has no `comments`, read the ticket again for that field alone. If that fails too, tell the user that comments could not be fetched.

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

Run this only when Step 0 recorded `from the ticket`. Read the labels and the priority from the Step 3a result, or read the ticket again for `labels` and `priority` when either key is absent. `priority` is a name: No priority, Urgent, High, Medium or Low. Compare label names without case, treat a space, a hyphen and an underscore alike, and drop a group prefix first: `Risk › high risk` is `high risk`.

**A ticket with no labels, or with none outside `needs human` and the groups `Initiative` and `Phase`, or with No priority and no `complex` label, is unclassified: label it first.** Read the group before you drop the prefix. List the team's labels, every page of them, with the tool that `+Linear list issue labels` finds. Tell the implementer at Step 4 to put in the plan's `decisions` the labels the ticket should carry, from that list only and read against the code, and a working priority when it has none, which is never written to the ticket. Decide once the plan is approved, on the ticket's labels plus the approved ones, and on its priority or the approved working one.

On the Step 3e path no plan approves labels, so an unclassified ticket gets `--review false`: say why in the result line, and write no labels.

**Apply these rules in order. The first match sets `--review true`:**

1. The ticket has the label `complex`.
2. The ticket has the label `high risk`, and its priority is High or Urgent.
3. The priority is Medium, and the ticket has both the labels `high risk` and `bug`.

No match sets `--review false`. State the result in one line with the rule that fired:

> `review: true · rule 2 · high risk at High`

**The result replaces `from the ticket` in your notes and is the run's `--review` from then on.** When it is `true`, the user's standing request for one swarm, run Step 0's **Check the reviewer**, then re-seed the checklist by Step 2b check 1's recipe, adding `--review` to every flag the page was last seeded with, and pass it in every later re-seed. Never hand `from the ticket` to `autopilot`: if it is still unset at Step 6, decide it there.

**For an unclassified ticket, add the approved labels after the approval tick.** Find the update tool with the search `+Linear update issue` and `max_results: 10`. Pass the ticket's UUID, which is the `id` in every read, and `labels` in the form that adds. Never use a form that replaces the whole set, and write no other field. On `--autopilot false` nothing leaves this machine, so name the labels in the Step 5 summary instead.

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

1. **Parent ticket** — read it as in Step 3a, with its `subIssues` too. Read its full title, description, and comments.
2. **Sibling tickets** — they are the parent's `subIssues`. Select the `identifier`, `title`, `description` and `statusType` of each, and read every page. Read each sibling's title and description to avoid overlap or conflicting approaches. For any sibling that looks closely related, read the full ticket as in Step 3a.
3. **Related tickets** — from the parent's `relations` (blocks / blocked-by / related) and its `project`, fetch the linked issues.

Do not treat a failed or empty tool call as "no context." Retry it or try the alternate tool, and only move on once you have genuinely confirmed there is nothing there.

**Checkpoint — you may not start planning (Step 4) until you have stated all of the following to the user**, because the implementation should fit that larger design:
- the parent ticket's identifier and overall goal,
- how many siblings exist and what each covers,
- any related/blocking tickets that affect the approach.

**This skill never closes the parent.** Step 11 in `~/.claude/skills/autopilot/close.md` does.

## Step 3g: Load Linked Notion Pages (MANDATORY when present)

**This step is not optional when the ticket links a Notion doc** — implementing without reading the linked spec is a failure of this skill even if the code is correct.

**The document on the ticket's `Spec:` line is just as mandatory, whatever service holds it.** Load it first, with the tool for that service (for a Linear one, the tool of Step 3a, with `body` selected by name), and name it in the checkpoint below as you would a Notion page.

1. **Scan for Notion links.** Search the ticket **title, description, comments**, and its **attachments/links/relations** for any Notion URL: `notion.so/...`, `www.notion.so/...`, or a workspace subdomain such as `<workspace>.notion.site/...`. Collect every distinct page.

2. **If NO Notion link is found:** state explicitly to the user — "No Notion pages linked in this ticket" — and continue to Step 3h.

3. **If one or more Notion links are found**, load the Notion fetch tool via `ToolSearch` (query: `select:mcp__claude_ai_Notion__notion-fetch`; if that returns nothing, try `+Notion fetch`). If no Notion tool is available at all, tell the user that the linked spec could not be loaded, and continue without it.

4. **Fetch each linked page** with `mcp__claude_ai_Notion__notion-fetch`, passing the page URL (or its extracted page ID) as `id`.
   - If a fetched page **links to further Notion pages** that are clearly part of the same spec, fetch those too, one level deep.
   - Do not treat a failed or empty fetch as "nothing there." Retry once or try `notion-search` with the page title, and only move on once the content is confirmed unreachable.

5. **Checkpoint — before planning, state to the user:** which Notion page(s) you loaded (title + URL), what each contributes, and any link that could not be fetched.

Where the ticket and the spec conflict, surface the discrepancy to the user rather than silently picking one.

> **Other doc links:** If the ticket links a non-Notion doc (Google Docs/Drive, Confluence, etc.), try to load it via `ToolSearch` the same way. If you cannot, tell the user which doc couldn't be loaded and continue.

## Step 3h: Load the Initiative and Its Specs (MANDATORY when the ticket has one)

An initiative holds the larger goal, and often specs that the ticket does not link. **This step only reads from Linear.**

1. **Find the initiative.** Read the ticket's description, labels and `projectInitiatives`, and look in this order:
   - the `Initiative:` line in the description, which carries the initiative's URL,
   - the label `Initiative › <name>`,
   - `projectInitiatives`, only when the ticket has neither of the first two.

   **An empty `projectInitiatives` does not mean that there is no initiative**, because a project is often linked to none. When the ticket has none of the three, look for the same three on its parent. When the line and the label name different initiatives, or the project has several, say so and read each one.

2. **Ask for every field by name.** A default read leaves out `description` and `projectInitiatives` on a ticket, `url`, `content`, `documents` and `links` on an initiative, and `body` on a document. A field that is missing from the reply is a failed read, never an empty one. Load the tools with the `ToolSearch` query `+Linear retrieve entities`, because `+Linear initiative` finds none that reads one. They were `RetrieveEntities`, which accepts a URL as the ID, and `SearchEntities` when this was written.

   A label gives only a name. Search the initiatives for it, and take the one whose whole name matches, ignoring case and punctuation. The search also returns near matches, and a near match is not the initiative. It leaves out archived initiatives unless asked, so ask for them before you give up. **A named initiative that you cannot find is reported as not found, never as no initiative.**

3. **Read the initiative's `content`, and the title, `headings` and `trashed` of each of its documents.** Then read in full:
   - the overview of the whole initiative, where there is one,
   - each document whose title or headings cover this ticket's part of the work, such as its phase, component or repository. Requirements and Decision headings mark a spec,
   - each spec that `content` or `links` points to in another service, loaded as in Step 3g.

   Skip a document that is `trashed`, that Step 3g loaded, or that covers another part of the initiative.

4. **If there is NO initiative:** state explicitly to the user — "This ticket belongs to no initiative" — and continue to Step 4. Never pick one because its topic is similar. A failed read is not "no initiative": retry it once, then say what could not be read.

5. **Checkpoint — before planning, state to the user:** the initiative's name, URL and status, what named it, which documents you read and what each contributes, which you skipped, and what could not be read. Step 3g's rule on a conflict between the ticket and the spec holds for these documents too.

## Next

Open `~/.claude/skills/fix-linear/plan.md` for Step 4. On the Step 3e path, open `~/.claude/skills/fix-linear/deliver.md` for Step 6.
