---
name: reflect-week
description: Write the weekly engineering snippet from GitLab, Linear and Slack, and save the report that reflect-self and reflect-peer read. Use when the user asks for the weekly snippet or a summary of their week, or runs /reflect-week, optionally with a start date.
---

# Weekly Engineering Snippet Generator

Generate a weekly engineering snippet for the user by pulling data from GitLab, Linear, and a manually-curated context file.

## Step 0: Determine Time Range

The snippet covers the past 7 days. **Immediately** use the Bash tool to calculate dates — do not ask the user for dates:
- If the user provided an argument ($ARGUMENTS), use that as the start date
- Otherwise, use today minus 7 days as the start date
- End date is always today
- **IMPORTANT:** Use `YYYY-MM-DD` format (not full ISO 8601 with time component) for date filters.

**IMPORTANT:** Run each `date` command as its own Bash tool call — do NOT wrap them in `echo` statements, as `echo` triggers an unnecessary user permission prompt. Just run the bare `date` command directly.

<!-- profile-only: work_darwin -->
**IMPORTANT (macOS):** this machine uses BSD `date`, which has no `-d` flag — `date -u -d "7 days ago"` fails. Use `-v-7d` instead.

```
date -u +%Y-%m-%d
date -u -v-7d +%Y-%m-%d
```
<!-- end profile-only -->

**Check the range against the previous report, and cover gaps explicitly.** `ls` the
`reflect-self/context/` directory (Step 1 does this anyway) and compare the newest report's
end date with the start date you are about to use. A user-supplied start date frequently does
**not** abut it. Two cases, both of which belong in the report's header rather than being
silently absorbed:
- **A gap** (prior report ends 08-28, this run starts 09-01): days 08-29→08-31 are covered by
  no report at all. Check whether anything completed in the seam, and name what fell in the gap so it can
  be back-filled.
- **A longer-than-7-day range** (09-01→09-15 is 14 days): say so at the top of the report and
  in the chat response. The snippet's 4-bullet-per-domain cap is calibrated for one week, so a
  fortnight forces real consolidation — don't silently present two weeks as one.

## Step 1: Read Slack/Discussion Context

Read the file `~/.claude/skills/reflect-week/slack-context.md` using the Read tool. This file contains Slack threads, discussions, and other context that the user has pasted before running this command.

- If the file is empty or only has the template header, that's fine — skip Slack context and proceed with GitLab + Linear data only.
- **ALWAYS check whether the content is stale before using it.** The user does not always refresh this file between runs, and a leftover paste from a prior week will silently pollute the report with work that already got credited. Two checks: (a) do the in-thread dates ("Jul 22nd", "07/23", "Yesterday at 2:44 PM") fall inside this week's range? (b) `ls ~/.claude/skills/reflect-self/context/` — if the most recent report's date range matches the threads' dates, this content was already consumed. If stale: do **not** attribute it to this week, state the caveat at the top of the detailed report and in the chat response, and proceed with GitLab + Linear only.
- **Staleness is usually partial, not total.** The common case is a file that carries this week's threads *plus* the tail of one long-running thread whose opening was already credited. Grep the most recent report for a distinguishing token from each thread (an MR number, a person's name, a ticket ID) rather than judging the file as a whole — then credit only the messages that postdate the prior report and say so explicitly in the caveat.
- If it has content, parse the pasted threads for: incident responses, architecture decisions, cross-team coordination, deployment discussions, problem resolutions, or any other notable work items.
- **Thread boundaries:** The pasted content contains multiple Slack threads concatenated together. Delineate thread boundaries by looking for recurring phrases like "Reply…Also send to" which appear at the end of each copied thread. Use the channel name in each marker ("Also send to <channel>") to identify the domain/team context for each thread.

## Step 2: Gather GitLab Merge Request Data

Use the helper script at `~/.claude/scripts/gitlab-api.sh`. This script reads `GITLAB_PERSONAL_ACCESS_TOKEN` from its export line in `~/.secrets` through `forge-token.py`, so the token never appears in prompts.

```bash
# Get the current user: username, id and name
~/.claude/scripts/gitlab-api.sh current-user

# Get merged MRs (pass username and start date)
~/.claude/scripts/gitlab-api.sh merged-mrs <username> <start_date>

# Get open MRs (pass username)
~/.claude/scripts/gitlab-api.sh open-mrs <username>
```

For each MR, note the title, target project/repo name, and status.

**`merged-mrs` does NOT filter by merge date.** It returns MRs updated since the start date, so the list will include MRs merged weeks or even years earlier. Always filter client-side on the `merged_at` field and discard anything before the start date.

**Descriptions from `merged-mrs`/`open-mrs` are truncated to ~200 chars.** For the detailed report (Step 4), fetch full descriptions with `mr-info` for the MRs that matter.

```bash
# Full MR description — NOTE: project path must be URL-encoded (%2F for every slash).
# Passing a raw path (group/subgroup/project) returns empty and throws a
# JSONDecodeError traceback, which is easy to misread as "the MR doesn't exist".
~/.claude/scripts/gitlab-api.sh mr-info group%2Fsubgroup%2Fproject 123

# Review threads — same URL-encoding requirement. Use this to find peers for Step 4.5:
# reviewer usernames are the strongest signal available when Slack context is missing.
~/.claude/scripts/gitlab-api.sh mr-discussions group%2Fsubgroup%2Fproject 123
```

**An MR named in Slack may have been closed, not merged.** `open-mrs` lists only open MRs and
`merged-mrs` only merged ones, so an abandoned MR appears in neither and it is easy to report a
superseded approach as work-in-flight. Run `mr-info` on any MR number that came from Slack rather
than from the two list commands, and check its `state`.

`mr-info` returns `state` but **not** `merged_at` (it comes back null) and not `draft`. Use it for state and the full description; take merge dates from `merged-mrs` and draft status from `open-mrs`.

The shell is **zsh**, which does not word-split unquoted parameters — `for spec in "proj iid"; do set -- $spec` silently leaves the second positional empty and every call fails with `parameter null or not set`. Write the pairs to a file and `while read -r proj iid` instead.

`mr-discussions` prints one JSON object per thread on its own line — it is NOT a single JSON array, so `json.load()` on the whole stream fails. Parse line-by-line, or just `grep -o '"author": "[^"]*"' | sort | uniq -c` to get a participant tally quickly. Filter out the bots when identifying human peers. A bot's username or name stands for an organization or a tool, not a person, and often ends in `-bot`, `-releaser` or `-linear`. Never drop an account on the ending alone.

IMPORTANT: Never use curl with API tokens directly. Always use the helper script.

## Step 3: Gather Linear Ticket Data

Load the Linear tools via `ToolSearch` (query: `+Linear list issues`) if not already available. Its own schema wins over any field name written here. Use the `mcp__claude_ai_Linear__*` remote tools (NOT a local `mcp__linear__*` server).

### 3a. Completed Tickets
List all issues, with this filter, to find those assigned to the user that were completed in the date range:

```
{"assignee": {"$is": "current"}, "completedAt": {"$within": ["<start date>", "<the day after the end date>"]}}
```

**`$within` leaves its second date out**, so pass the day after the end date. It filters on the completion, so a ticket that was only touched in the range does not come back.

Select `identifier`, `title`, `description`, `url`, `priority`, `status` and `completedAt` by name, because a default read leaves out the description, the URL and the completion date. `identifier` is the ticket ID, such as `TEAM-123`, and `id` is a UUID. A page holds at most 50 issues, so read on while `hasMore` is true.

For each completed ticket, note the identifier (e.g., TEAM-123), title, and description. Use the description to write more precise and informative snippet bullets.

### 3b. In-Progress Tickets
List all issues again, with the same fields and this filter:

```
{"assignee": {"$is": "current"}, "statusType": {"$is": "started"}}
```

**Filter on `statusType`, never on a status name.** The user's active tickets sit in "In Review" or "Approved" more often than in "In Progress", and all three are of the type `started`. A query for one name leaves the others out, and their MRs then look untracked.

For each in-progress ticket, note the identifier, title, description, and current status.

## Step 3.5: Fetch Quarterly OKRs from Notion

Load the Notion tools via `ToolSearch` (query: `+notion search`) if not already available. Search Notion for the OKRs of the user's own teams for the current quarter:

1. Get the user's Linear teams. Load `GetCurrentUser` (query: `+Linear get current user`) and `RetrieveEntities` (query: `+Linear retrieve entities`) via `ToolSearch`. Pass the id that `GetCurrentUser` returns to `RetrieveEntities` as type `User`, and select `teams` by name.
2. For each of those teams, use `mcp__claude_ai_Notion__notion-search` to search for pages matching "OKR" or "Objectives" for the current quarter (e.g., "Q1 2026 OKRs", "2026 Q1").
3. Read the matching page(s) using `mcp__claude_ai_Notion__notion-fetch` to extract the individual key results assigned to the user.
4. Cache the OKRs in memory for use in Steps 4 and 5.

**Quarter calculation:** Q1 = Jan–Mar, Q2 = Apr–Jun, Q3 = Jul–Sep, Q4 = Oct–Dec. Derive from the current date.

**Verify the quarter before using the page.** Several OKR pages for one team exist with identical titles, one per quarter, and `notion-search` ranks the wrong quarter first even when the query names the right one. After `notion-fetch`, check the `<ancestor-path>` in the response — it shows `<parent-page ... title="2026 Q3"/>`. If the parent is the wrong quarter, fetch a different result.

**These OKRs are objective/bullet lists, not per-person KRs.** Map the user's work to the objective bullets that fit (e.g. an MR that removes old access rights → the security objective's bullet on access). Don't expect a KR with the user's name on it.

**If no OKRs are found:** Note it briefly and continue — OKR mapping is optional enrichment, not a blocker.

## Step 4: Persist Detailed Weekly Report

Before summarizing into the concise snippet, write a detailed weekly report to `~/.claude/skills/reflect-self/context/`. This report is **not** for Slack — it's a rich record for later performance review analysis.

### File naming

Write the report to `~/.claude/skills/reflect-self/context/{START_DATE}_to_{END_DATE}.md` (e.g., `2026-02-13_to_2026-02-20.md`).

### Report contents

The report should be comprehensive and preserve detail that gets lost in the snippet. Include **all** of the following sections:

```markdown
# Weekly Report: {START_DATE} to {END_DATE}

## Merged MRs
For each merged MR, include:
- Title, repo, MR number, and full web_url
- Description summary (copy the first paragraph of the MR description if available)
- Associated Linear ticket(s) if any

## Open/In-Progress MRs
For each open MR, include:
- Title, repo, MR number, web_url, draft status
- Associated Linear ticket(s) if any

## Completed Linear Tickets
For each completed ticket assigned to the user:
- Identifier, title, URL, priority
- Description (copy the full ticket description)

## In-Progress Linear Tickets
For each in-progress/in-review ticket assigned to the user:
- Identifier, title, URL, status, priority
- Description (copy the full ticket description)

## Slack Context & Collaboration
Summarize each Slack thread from the slack-context.md file:
- Channel/domain
- What was discussed
- The user's specific contributions and decisions
- Other people involved
- Outcomes or next steps

Focus on capturing: incident responses, architecture decisions,
cross-team collaboration, problem-solving, mentoring, and process improvements.

## Key Themes
List 3-5 high-level themes or projects that dominated the week
(e.g., "Database migration", "Build observability", "Access control").

## OKR Progress
For each quarterly OKR/key result fetched from Notion in Step 3.5:
- State the OKR/key result
- List specific accomplishments from this week that contribute to it
  (link to MRs, tickets, or Slack threads as evidence)
- If nothing this week maps to a given OKR, omit it

Only include OKRs where this week's work made meaningful progress.

## Evidence Highlights
Flag specific items from the week that are strong evidence for
performance review narratives. Look for:
- **Impact:** Measurable improvements (reliability, cost, speed, unblocking others)
- **Scope / complexity:** Large or technically challenging work
- **Leadership:** Driving decisions, coordinating across teams, mentoring
- **Ownership:** Incident response, on-call heroics, proactive fixes
- **Collaboration:** Cross-team work, enabling other engineers

For each highlight, write 1-2 sentences explaining *why* it matters,
not just *what* happened. Include links to the source (MR, ticket, Slack thread).
Only include genuinely noteworthy items — not every merged MR is evidence.
If nothing stands out this week, write "No standout evidence items this week."
```

### Guidelines
- **Be thorough, not concise.** This is the opposite of the snippet — preserve context and nuance.
- **Attribute collaboration.** Note who the user worked with and what the user's specific role was (led, contributed, reviewed, debugged, coordinated).
- **Capture impact signals.** Note things like: unblocking others, incident response speed, cross-team work, infrastructure improvements, cost savings, reliability gains.
- **Include raw data.** It's fine to include MR descriptions, ticket details, and Slack quotes. A future agent will distill this.
- **Map to OKRs where natural.** Don't force connections — only link work to an OKR when there's a clear, direct relationship.
- **Be selective with evidence.** The Evidence Highlights section is for standout items only. Routine work should stay in the main sections above.
- **Never skip this step.** Even if the snippet is simple, always write the report.

## Step 4.5: Persist Per-Peer Collaboration Profiles

After writing the user's self-report, generate a collaboration profile for each peer the user interacted with this week. These profiles feed the `reflect-peer` skill at review time.

### Identifying peers

Scan the data gathered in Steps 1–3 for people the user collaborated with:
- **Slack threads:** Other participants in threads from `slack-context.md` (by name)
- **MR reviews:** People who reviewed the user's MRs, or whose MRs the user reviewed
- **Linear tickets:** Co-assignees or commenters on shared tickets

Collect a deduplicated list of peer names (first name, lowercase). Exclude the user, whose name `current-user` prints in Step 2, and bots/service accounts.

### File naming

For each peer, write a profile to `~/.claude/skills/reflect-peer/context/{peer_name}/{START_DATE}_to_{END_DATE}.md`. Create the `{peer_name}/` subdirectory if it doesn't exist.

### Profile contents

Each peer profile should capture the user's interactions with that specific person this week:

```markdown
# {Peer Name}: {START_DATE} to {END_DATE}

## Peer's Contributions (from the user's perspective)
What this peer worked on this week, as visible from Slack discussions,
MR activity, and Linear tickets. Capture:
- Projects/features they drove or contributed to
- Problems they identified or solved
- Technical decisions they made or influenced
- Impact of their work (unblocked others, shipped features, fixed outages, etc.)

This is the user's perspective — only include what the user observed firsthand
through shared channels, reviews, or direct collaboration.

## Shared Slack Threads
For each thread where both the user and this peer participated:
- Channel/domain
- Topic summary
- What each person contributed
- How they collaborated (e.g., the user debugged while peer deployed, peer raised issue and the user fixed it)

## MR Interactions
- MRs where this peer reviewed the user's code (or vice versa)
- Include MR title, repo, number, web_url
- Note the nature of the review (approval, feedback, back-and-forth)

## Shared Linear Tickets
- Tickets both are involved in
- Include identifier, title, URL
- Note how work was divided or coordinated

## Collaboration Summary
2-3 sentences summarizing the working relationship this week:
what they worked on together, how they complemented each other,
and any notable dynamics (mentoring, joint debugging, coordination).
```

### Guidelines
- **Only include peers with meaningful interaction.** A drive-by emoji reaction doesn't count. Look for substantive collaboration: discussion, review, joint problem-solving, coordination.
- **Be specific about the user's role.** The point is to capture what the user contributed to the relationship, not just that they were in the same thread.
- **Skip if no peers found.** If the week's data has no clear peer interactions, skip this step entirely.
- **When Slack context is missing or stale, MR review threads are the fallback peer source.** Run `mr-discussions` (Step 2) over the week's significant MRs and use the non-bot authors. Distinguish a substantive review (an inline question that changed the code) from a bare `lgtm` — write both up if they occurred, but say plainly which is which and note that a bare approval is thin evidence about a working relationship.
- **The fallback often returns nothing at all, and that absence is itself a finding.** Don't quietly move on: merged MRs with no human reviewer are a bus-factor and review-coverage risk worth stating in Evidence Highlights, and they mean every peer profile that week rests on Slack alone. Say so in the profiles rather than implying an MR-review relationship that didn't happen.
- **Do not upgrade an assigned review into an observed one.** When Slack shows someone being *asked* to review (e.g. one colleague asking the user to support another on an MR), that is a commitment, not evidence the review occurred — check the MR's discussions and its state. If the MR is still open with no comments, write the commitment and the missing follow-through plainly, and flag it as something to confirm off-channel before it is cited as mentoring evidence.
- **Keep it factual.** These profiles are raw evidence — save editorializing for the `reflect-peer` skill at review time.

## Step 5: Synthesize the Snippet

Compile all gathered data into the following bullet-point format. Be concise — each bullet should be ONE short sentence. Omit empty sections.

**Grouping by domain:** When Slack context is available, group bullets under domain/team subheadings derived from the Slack channel names (e.g., "Build/CI", "Databases", "Observability"). Items that don't clearly belong to a domain can go under a general heading. Within each domain group, list progress items first, then next items.

**Bullet limit:** Each domain group within a section (Progress, Next) must have **no more than 4 bullet points**. If there are more than 4 items for a domain, consolidate related items into single bullets and/or select the 4 most impactful items.

### Output Format

**Do NOT write an HTML file.** Instead, print the final snippet directly in the chat as markdown. The markdown hyperlinks are copyable from the chat UI and paste into Slack with formatting intact.

**IMPORTANT: Use Unicode bullet characters (`•`) instead of markdown dash bullets (`-`).** Markdown bullets are randomly stripped when copy-pasting from the chat UI into Slack. Literal `•` characters survive the paste reliably. Do NOT use a `---` horizontal rule between Progress and Next sections — it is not preserved when pasting into Slack. Instead, use the same Hangul filler (`ㅤ`) separator used between domain groups.

**Domain headings:** Use blockquoted (`>`) domain headings with _italic_ text (not bold) to visually separate groups. Adjacent blockquotes merge when pasted into Slack, so **insert a line containing only the Hangul filler character `ㅤ` (U+3164)** between the last bullet of one domain group and the next blockquoted heading. A normal blank line is not enough — Slack collapses it. The Hangul filler is invisible but acts as a non-empty line that breaks blockquote merging.

Example structure (as markdown in chat):

```
**Progress:**

> _Database Migration_
• [description] ([repo !number](MR_WEB_URL))
• TICKET-ID: [ticket title]

ㅤ

> _Build/CI_
• ...

ㅤ

**Next:**

> _Database Migration_
• [description] ([repo !number](MR_WEB_URL)) - [status]
• TICKET-ID: [ticket title] - [status]

**Blockers:**
• [Only include if actual blockers identified]
```

**Linear ticket links:** make each ticket ID a markdown hyperlink to its Linear URL.

**MR links:** Use shorthand format `repo !number` as the display text (e.g. `my-repo !123`), hyperlinked via markdown to the full `web_url` from the GitLab API response.

## Important Rules

1. **Matter-of-fact tone. No embellishment.** The snippet is a status report the user posts
   about their own work, so anything that reads as self-promotion reads badly. State what
   shipped and what it does; do not characterize its value. Cut evaluative framing
   ("surfaced", "closed three long-standing gaps", "completing the series"),
   severity adjectives, and counts used as achievement ("10-MR series", "three fixes").
   Write "split `validate` into two checks", not "fixed a subtle bug where `validate`
   conflated two questions". The detailed report (Step 4) is where impact and significance
   belong — keep that analysis out of the snippet entirely.
2. **Deduplicate.** If an MR and a ticket refer to the same work, combine into a single bullet.
3. **Prioritize.** List the most impactful items first within each section.
4. **Be precise and verifiable.** Every claim must be directly traceable to an MR, ticket, or Slack message. Do not paraphrase loosely, guess at details (e.g. service names from truncated descriptions), or editorialize. If an MR description was truncated and you cannot confirm specifics, state only what you know. Prefer linking to the source over describing it. An engineer should be able to scrutinize every bullet and verify it.
5. **Skip empty sections.** If there are no blockers, omit the Blockers section entirely.
6. **Handle errors gracefully.** If a service is unreachable, note it briefly (e.g., "(Linear data unavailable)") and continue with available data.
7. **NEVER modify external state.** Never update MRs or modify tickets.
8. **Always persist the detailed report.** The performance-context report (Step 4) must be written before the snippet is displayed. If writing the file fails, warn the user but still produce the snippet.
