---
name: docs-humanize
description: Rewrite an AI-generated or bloated document so a human can actually read it — a Notion page, a markdown file, a Linear ticket, or a set of tickets. Use when the user says a doc is a wall of text, reads like AI slop, is full of jargon, needs tightening, needs to be made readable/scannable/useful, or when a generated spec, ticket, RFC, status update or runbook needs to be turned into something a person can act on. Five adversarial personas debate the shape, a composing editor writes it, and an auditor proves nothing real was lost and nothing new was invented.
---

# Humanize — Make an AI-Written Doc Readable by a Human

Take a document that was generated rather than written — a Notion page, a markdown file, a Linear ticket, or a set of them — and turn it into something a person reads once and acts on. Five readers with incompatible demands fight over it: an archivist who will not let a real fact disappear or a fake one appear, a skimmer who wants two thirds of it gone, a newcomer who cannot define half the nouns, a hawk who can smell generated prose, and a doer who has to start work on Monday from whatever survives. A structural editor owns the shape, a composing editor writes against it, and an auditor proves every load-bearing fact made it through and nothing was invented.

Unlike `changes-description`, this skill has no diff: the source is both the ground truth and the thing on trial. So the swarm first builds a **fact ledger**, a numbered inventory of everything load-bearing in the source, and measures everything downstream against it. The auditor then reports *ledger item 14 is gone*, and the run either restores it or says so out loud.

The history behind its rules is in Demeter's `docs/rationale/swarm-skills.md`; read it before changing a rule here.

**Parameter:** `$ARGUMENTS` — a target, plus optional flags.

| Argument | Effect |
|---|---|
| A Notion URL | `notion.so/…`, `notion.com/…`, `*.notion.site/…` — fetched via the Notion MCP. |
| A Linear issue key | `PLAT-1180`. Several, space-separated, are processed as a set. |
| A Linear document URL | Fetched via the Linear MCP. |
| A file path | Any `.md`, `.mdx`, `.txt`, or plain text file in the checkout. |
| Any other URL | Fetched via `WebFetch`. |
| *(none)* | Look for a document pasted or produced earlier in this conversation; if there is none, ask what to humanize and stop. |
| `--children` | With a Linear parent key, include every child issue in the set. |
| `--as <kind>` | Force the shape preset: `ticket`, `design`, `status`, `runbook`, `reference`, `decision`. Otherwise the panel picks. |
| `--rounds N` | Cap the judging at N rounds (default `2`, max `3`). |
| `--quick` | One judging round plus a single repair pass. The repair is not re-judged, so the run reports non-unanimous. |
| `--no-write` | Print the result and skip the write-back offer entirely. |

Parse the flags out of `$ARGUMENTS` **first**; whatever remains is the target (or targets). A flag fed to the Notion fetcher as a page id produces a confusing failure three steps later.

This skill uses the **Workflow** tool. Invoking it is an explicit opt-in to multi-agent orchestration — proceed without asking for further permission. One document is one run: 21 agents at the default two rounds, 16 under `--quick`, 27 at `--rounds 3` — each plus one more if the audit finds something to repair. A set of N documents is N runs, launched one after another, plus a consistency pass you do yourself.

## Who reads this

Write for someone who **did not write this document, was not in the meeting, and has about ninety seconds before they decide whether to keep reading.** They should finish knowing what this document is for, what is actually true, what is still unknown, and what they are supposed to do next.

Faithful, short, comprehensible and human-written trade against each other, and a single rewriting pass quietly sells three of them to buy the fourth. The most common sale is faithfulness, and it is undetectable because the original is now gone. Two failure modes matter most:

- **Invention.** A rewrite that adds a plausible rationale, a round number, a confident claim where the source hedged, or a next step nobody agreed to, is worse than the wall of text it replaced: it is wrong and readable, so it gets believed and forwarded.
- **False certainty.** If the source does not say who owns something, the output does not guess — it says nobody is named. The swarm treats a missing Unknowns section as a defect whenever the ledger recorded an open question.

## Step 1: Resolve the Target and Build the Packet

**Subagents cannot see this conversation.** They get exactly what the workflow prompt carries. Everything the swarm needs goes into `args` here.

### 1a. Fetch the source

Load tools via `ToolSearch` as needed — the resolution ladder is the same one `plan-tasks` uses:

1. **Notion URL** → `select:mcp__claude_ai_Notion__notion-fetch`, passing the URL as `id`. If the fetch fails, retry once, then try `notion-search` on the page title. Also fetch comments with `notion-get-comments` — late corrections live in comments and contradict the body more often than not, and a comment that contradicts the body is a **conflict for the ledger**, never something to silently resolve.
2. **Linear issue key** → search `+Linear retrieve entities`, and read the ticket with `title`, `description`, `comments`, `relations`, `creator`, `updatedAt` and `url` selected by name, because a default read leaves the text out. With `--children`, select `subIssues` too, read every page of it, and read each child the same way.
3. **Linear document** → the same tool, with `title`, `body`, `comments`, `creator`, `updatedAt` and `url`.
4. **File path** → `Read` it. Record whether it is tracked in git (`git ls-files --error-unmatch <path>`), because that decides whether a write-back is recoverable.
5. **Other URL** → `select:WebFetch`.

If the MCP server for the target is unauthorized, **say so plainly and stop.** This skill has nothing to work from without the source, and a run against a half-fetched page produces a confident rewrite of the part that loaded.

> **Never launch with a stand-in `source`.** The script rejects an empty string and a few obvious placeholder shapes, but `"source": "the doc content goes here"` will sail through and burn a 21-agent run rewriting that sentence. Paste the real text into `args` first, before you write any of the digest around it.

Record for the packet: the exact title, the URL, the author if the tool reports one, whether the current user is that author, and the last-edited timestamp. The author matters at write-back time — overwriting someone else's page is a different act from tidying your own draft.

**Size check.** Over roughly 8000 words, do not run the whole document. Tell the user which sections you propose to take, and run them one at a time — a swarm handed 20,000 words produces a summary, which is a different deliverable and not what was asked for.

### 1b. Write the `purpose` digest

This is the part only you can do, and it is what keeps the rewrite from being a prettier version of the same confusion. Two or three plain-prose paragraphs:

- **What this document is for, and who acts on it.** A design doc read by two reviewers, a ticket picked up by one engineer, a status update skimmed by a manager, a runbook opened at 3am. The shape follows from this and from nothing else.
- **What the user said about it** — what they think is wrong with it, which parts they care about, anything they have already decided is out of scope.
- **Anything you know that the document does not say**: the real decision behind a vague paragraph, the person who actually owns a thing, the ticket this belongs to. Mark each one explicitly as *external context, not in the source* — the archivist needs to distinguish a fact you supplied from a fact the swarm hallucinated, and it cannot do that if they arrive in the same prose.
- **What you are unsure about.** A stated gap makes the auditor suspicious in the right place. An unstated gap gets confidently filled.

If the conversation is thin, say so rather than padding. Never invent rationale to make the packet look complete — the swarm will polish an invention into something indistinguishable from a fact.

### 1c. Build the glossary (sets only)

When the target is several documents, read all of them first and extract a shared glossary: every internal noun, acronym, service name, and status word, each with the one plain-language gloss that will be used in **every** document of the set. Pass it into every run as `glossary`. Without it, ticket one says "resource set", ticket four says "grant bundle", and the reader concludes they are different things.

## Step 2: Run the Swarm

Call the **Workflow** tool with `scriptPath` set to this skill's `workflow.js`. The tool does not expand `~`, so resolve the absolute path first:

```bash
echo "$HOME/.claude/skills/docs-humanize/workflow.js"
```

Pass `args` as a **real JSON object, never a JSON-encoded string**:

```json
{ "source": "<the full source text, verbatim>",
  "sourceMeta": { "kind": "notion|linear|markdown|url", "title": "…", "url": "…", "author": "…", "isOwn": true, "edited": "…" },
  "purpose": "<the Step 1b digest>",
  "glossary": "<the Step 1c glossary, or empty>",
  "preset": "<ticket|design|status|runbook|reference|decision, or empty to let the panel choose>",
  "rounds": 2,
  "repoRoot": "<REPO_ROOT, or omit when this session is not in a repository>" }
```

`rounds` is `2` by default, **`1` under `--quick`**, or the number given to `--rounds` (the script clamps it to 1–3 regardless). `--quick` is nothing but that value: if you leave `rounds` at 2, the swarm runs a full two-round debate and the user is told it was quick.

A JSON-encoded string makes every `args.x` lookup `undefined`; the script hard-throws rather than letting five personas argue about nothing.

**`repoRoot` is the absolute path of the checkout these agents stand in, and it lets their write prohibition name a tree.** Read it in a call of its own and write the literal into `args`:

```bash
git rev-parse --show-toplevel
```

Print it; never capture it into a shell variable, which the worktree isolation guard refuses. Outside a repository the command fails, which is ordinary here: **omit the key**. The prohibition still arrives and still binds — an agent given no root may write nowhere rather than anywhere.

**Never point `scriptPath` at a Workflow snapshot, and never pass `resumeFromRunId` yourself.** A snapshot replays the script as it was when it was taken, silently discarding any fix made since. `/workflow-resume` is the one sanctioned route back into a dead run: it pairs `resumeFromRunId` with this live `workflow.js`.

## Step 2b: Surface the Run ID for `wfwatch`

In the turn that launches the workflow, print the real `runId` from the tool result, verbatim, with the command that watches it:

```
✍️  docs-humanize launched on "<title>" — run ID: wf_ab12cd34
    Watch it live in another terminal:  wfwatch wf_ab12cd34
    One-shot snapshot instead:          wfwatch wf_ab12cd34 --once
```

Then end your turn. Do not wait, poll, sleep, `Monitor`, `TaskOutput` or `ScheduleWakeup`; answer other prompts normally. The completion notification is the only thing that resumes this skill, at Step 3.

## Step 3: Present the Result

**Output `doc` inside a single markdown code block** (triple backticks, no language tag) so the user can copy raw markdown. Nothing else goes inside that block.

Above it, print the **spine** on its own line. It is the fastest way to catch a run that went wrong: if the spine is not what the document is about, nothing below it will be either, and re-running beats editing.

Under the code block, print at most six lines of run record, and only what is true:

```
spine: the migration is blocked on one undecided retention number, and nobody owns deciding it
generated/padded source · 1,840 → 610 words (0.33×, band 460–920) · design preset · 2 rounds · unanimous · 5 of 5 judges
  r1 · doer blocked "the team will coordinate rollout" · hawk blocked "seamless"
  audit · 2 invented claims cut · 1 hedge restored · 0 facts missing
  open questions carried through: 3
  cut from the source: F7 (restated intro), F12 (benefit with no fact)
```

Rules for that record: it is a log, not a defense. Do not justify the text and do not offer to lengthen it. **Every line must come from a field the workflow returned** — never reconstruct how an objection was resolved, which the workflow does not report; inferring it from the final text fabricates a provenance log, the exact failure the audit phase exists to prevent.

Then, specifically:

- **`audited` false** → print `fidelity audit did not complete — this rewrite is unverified against the source` on its own line and report no counts. This is the one result that should stop a write-back: say plainly that you would not paste it anywhere yet.
- **`invented` non-empty** → say how many claims traced to nothing and were cut, leaving out any still listed in `recheck.outstanding`. This is the most useful number in the run, and a repeat offender means the purpose digest was thin.
- **`missing` non-empty** → name the facts the rewrite lost and the auditor restored, leaving out any still listed in `recheck.outstanding`.
- **`recheck.clean` false** → the repair pass was not verified clean. An independent checker re-read each repair and allowed one more pass. Print `recheck.outstanding` verbatim under `audit items still open:`, and say plainly that you would not paste the text anywhere yet.
- **`unanimous` false** → say so and list `outstanding`.
- **`repaired` true** → note that the last round's objections were applied but never re-judged.
- **`judgesReported` under 5** → print `N of 5 judges reported` and never print "unanimous".
- **`breaches` non-empty** → print them verbatim. The document is outside its measured limits and the honest move is to offer another pass or to say the source may be two documents. When `unanimous` is false and `outstanding` is empty, the breaches are the reason — say so, rather than printing a non-unanimous verdict with nothing behind it.
- **`observations` non-empty** → print them as observations, never as defects. Nothing in that list is a thing to fix: the usual entry is a document that came in under the band floor, which on a padded source is the skill working. It is there so a human can glance at the ledger, and the one response it must never produce is adding words.
- **`shapeRefereed` false** → say plainly that the structural editor died and the document was built on one persona's outline with no tie-breaks applied. That is the result most worth re-running, because a lopsided shape is invisible in a well-written document.
- **`openQuestions` non-empty** → list them under the record even though they are in the document. They are what the reader most needs to see, and they are what a generated source most reliably hides.

If the workflow returns no usable `doc`, say the run failed and do not hand-write a replacement — a hand rewrite with no ledger behind it is exactly the thing this skill exists to prevent. Offer to re-run instead.

## Step 4: The Write-Back Gate

**Nothing is written anywhere until the user says yes in chat.** Under `--no-write`, skip this step entirely.

First, **save the original.** Write the fetched source verbatim to the session scratchpad and name the path in chat. Linear and Notion keep their own history and a tracked file has git, but an untracked markdown file has nothing, and you are about to replace it.

Then offer, naming the exact target:

- **Notion** — two options, and say which you recommend. `notion-create-suggested-edit` leaves the author a reviewable diff and is the right default when `sourceMeta.isOwn` is false or the page has other collaborators. `notion-update-page` overwrites the body and is right for the user's own draft. Never pick overwrite silently on a page the user does not own.
- **Linear** — search `+Linear update issue` with `max_results: 10`, and send only the new `description`. For a document, search `+Linear update document` the same way, and replace only its text. The title is **not** rewritten unless the user asks: a renamed ticket breaks every link anyone has pasted into Slack. For a set, write each ticket separately and report each result; one failure does not abort the rest, and you say which ones landed.
- **File** — `Write` the file. If it is untracked, say so when you ask: there is no undo but the scratchpad copy.

Ask once, for all targets, and take a single yes. After writing, confirm what changed where, with URLs.

## Step 5: Sets — the Consistency Pass

After all the runs in a set finish, before offering any write-back:

1. **Terminology** — check every document against the glossary. One noun, one gloss, everywhere. A term that drifted is a defect in the documents that drifted, not a reason to update the glossary.
2. **Shape** — tickets in a set should share a preset. One ticket with acceptance criteria and three without is worse than all four lacking them, because the reader concludes the three are unscoped.
3. **Overlap and gaps** — two tickets claiming the same work, or a dependency named in one and invisible in the others, is a finding about the *plan* and not about the writing. Surface it; do not fix it silently.
4. **Open questions** — collect them across the whole set into one list and print it. A question appearing in three tickets is usually one decision nobody has made, and that is the single most valuable thing this skill produces on a set.

## Important Rules

1. **Uncertainty is content.** The open questions are the most valuable thing in most generated documents, because they are what the generator smoothed over. They survive every pass.
2. **Format is not up for debate.** The house rules bind every persona, including the thorough one who wants a background section.
3. **Match the tool to the document.** A four-line ticket does not need a 21-agent swarm. For something trivial, say so and offer to tighten it directly, or run `--quick`.
4. **Report honestly.** A non-unanimous result, a failed audit, or a residual breach is a real signal about the document — usually that it is two documents — not a formatting problem to smooth over.
5. **The limits are arithmetic, not taste.** They are measured in code and handed to the agents precisely because "make it concise" is satisfied by six 40-word sentences.
6. **Shape is settled before prose.** The panel decides what the document is and what order it goes in; the composing editor decides how it reads and may not change what it claims.
7. **A human voice outranks polish.** Where someone actually wrote something, this skill edits. It only writes free-hand over prose that a machine produced.
