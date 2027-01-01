# agent-watch — Design

A VS Code extension that opens an editor tab showing, live, what every Claude Code
session in the current workspace is doing — including the subagents each one spawns,
whether through the `Agent` tool or a `Workflow` swarm.

Status: **M1–M4 built**, plus a polish pass: progressive expansion, viewport refit on
scope change, default-open prose, and honest thinking markers.

---

## 1. Goal

Replace and surpass `wfwatch` (the shell function in each profile's
`.zshrc.local` / `.bashrc`, which tails a workflow `journal.jsonl` and prints
`started` / `result` lines with a 200-character result preview).

What agent-watch adds over it:

- **Every agent, not just workflow agents.** `wfwatch` only reads
  `subagents/workflows/<runId>/journal.jsonl`, so `Agent`-tool subagents are invisible
  to it. Those have transcripts on disk too.
- **What the agent is doing, not just that it started.** Each tool call, its arguments,
  its result, the agent's own prose output — not a truncated final payload.
- **The whole workspace at once.** Multiple worktrees, each with its own live sessions,
  in one view.
- **An editor tab**, not a terminal that must be left running in a split.

### Non-goals for the MVP

- **Chain-of-thought text.** It is not recoverable — see §3. The design treats this as
  settled, not as a thing to work around later.
- Launching, steering, or stopping agents. Read-only observation.
- Detecting which repos a session *edited*. Sessions are filed by the directory they
  started in, so a session in repo A that edits repo B stays under A. Attributing by
  edited path would mean scanning every `tool_use` argument — a different, far more
  expensive feature. Out of scope.
- Remote / SSH sessions. Local files only: `~/.claude/projects`, and `~/.claude/review-runs`
  for Codex reviews.

---

## 2. The data on disk

All of it is append-only JSONL under `~/.claude/projects/<slug>/`, where `<slug>` is the
session's working directory with `/` and `.` replaced by `-`
(`/Users/dylanlarrabee/Demeter` → `-Users-dylanlarrabee-Demeter`).

```
~/.claude/projects/<slug>/
  <session-uuid>.jsonl                                  main session transcript
  <session-uuid>/
    workflows/
      wf_<runId>.json                                   run manifest — phases, per-agent label + state
      scripts/<name>-wf_<runId>.js                      script snapshot
    subagents/
      agent-<id>.jsonl                                  Agent-tool subagent transcript
      agent-<id>.meta.json                              { agentType, description, toolUseId, spawnDepth }
      workflows/<runId>/
        journal.jsonl                                   { type: started|result, agentId, key, result }
        agent-<id>.jsonl                                workflow subagent transcript
        agent-<id>.meta.json                            { agentType: "workflow-subagent", spawnDepth }
```

Verified on this machine: 157 session transcripts in the `gridmatic-dev` slug alone,
155 workflow journals across all projects, 29 non-workflow subagent transcripts.

Footprint, measured per-file with `stat` (not `du` on directories — that follows the 74
worktree symlinks and double-counts wildly):

| Scope | Files | Size |
|---|---|---|
| All of `~/.claude/projects` | 11,776 | **1,056 MB** |
| └ under `subagents/` | 11,145 (95%) | **786 MB (74%)** |
| └ session roots | 631 | 270 MB |

### Transcript line shape

Every line is one complete message. Lines carry `sessionId`, `timestamp`, `type`
(`user` / `assistant` / `attachment` / `queue-operation`), and — on real message lines —
`cwd`, `gitBranch`, and `version`. `message.content` is an array of blocks:
`text`, `thinking`, `tool_use`, `tool_result`.

An `assistant` line also names what produced it: `message.model` (`claude-fable-5-2`) on
every version, and a top-level `effort` (`high`, `medium`) beside `message` from Claude
Code 2.1.276 on. An API-error line carries the placeholder model `<synthetic>` and no
effort, and a `claude-haiku-4-5` line carries a model and no effort key at all.

### The advisor tool

The advisor is a server tool, not a subagent, so it has no transcript or meta file. An
`assistant` line carries a `server_tool_use` block named `advisor`, and a later line of the
same message carries an `advisor_tool_result` whose `content.type` is `advisor_result`
(plaintext `text`), `advisor_redacted_result` (`encrypted_content`) or
`advisor_tool_result_error` (`error_code`). Tokens are the `advisor_message` entries in
`message.usage.iterations`, matched by order to the calls in that message. `buildAdvisorNode`
in `src/advisor.ts` turns these into one `advisor` child per consulting node. Three traps:

- **One message is split over several lines, and each repeats the full usage.** Summing per
  line multiplies the totals, so usage is read once per `message.id`.
- **`api-request-blob` lines echo the same blocks.** Only `assistant` lines are read, and
  calls are deduplicated by their `srvtoolu_` id.
- **A call can be dropped without running.** When the same message also asks for a client
  `tool_use`, the turn stops for that tool, the advisor never runs, and the call gets no
  result and no `advisor_message` usage. Its line is written while the client tool still
  runs, so it looks pending until the tool result lands. A call is therefore left out when
  its message holds a client `tool_use`, or when a later message or user line exists. It is
  pending only in the transcript's last message, with no user line after it and no client
  `tool_use` in that message.

`advisorModel` sits on every assistant line once the tool is available, so it is only a
fallback for the pill, never a sign that a call happened. The child is left out of the
first-children auto-expand in `store.ts`, so a finished agent stays collapsed after a
consultation. Every advisor seen on this machine returned encrypted advice. No real
transcript here has caught a call in flight, so `running` is covered by tests only.

A restatement is the `description` of a later `Bash` call that starts `Advisor said:` and
whose command is exactly `true`. The
rules ask for that form, because the API summarizes a long text note before a tool call and
stores a tool input word for word. The entry shows the whole description, and it wins over a
text line on either side of it.

A line that starts `Advisor said:` in a later text block counts too, because agents
write it inside a paragraph or a final report as often as at the start of a block. A line
starts after a newline only, never after `\r`, U+2028 or U+2029, which a JavaScript `m` flag
would accept and Python's `re.M` would not, so the pattern is
`(?<![^\n])[^\w\n]*Advisor said:` with no multi-line flag. The last such line in a block
wins, and the entry shows its paragraph, or the next paragraph too when the label stands
alone on its line above a list. Most agents go from the advice straight to a tool call
with no visible text, so an unrestated call falls back to the summarized `thinking` block
that directly follows its result in the same message. `hooks/advisor-restate.py` in each
profile uses the same pattern, pinned by `tests/check-advisor-restate.py`.

### Parent → child linkage

This is the part that makes a tree view cheap. A subagent's `.meta.json` carries the
`toolUseId` of the `Agent` call that spawned it, and that value is exactly the
`tool_use.id` in the parent transcript:

```json
{"agentType":"Explore","description":"Explore iam reconcile + policy drift",
 "toolUseId":"toolu_01JE8zeWtFZeKxUiW9kZ7KWG","spawnDepth":1}
```

So the parent/child edge is a join on a stable id, not a heuristic over timestamps.
`spawnDepth` gives nesting depth directly, so agents that spawn agents render correctly
without the extension tracking recursion itself.

Workflow subagents have no `toolUseId` (they are launched by the harness, not by a
tool call in the parent transcript); their grouping is the `<runId>` directory, and
`journal.jsonl` supplies launch and completion events keyed by `agentId`.

### The run manifest is the real structure

`<session>/workflows/wf_<runId>.json` carries a `workflowProgress` array with one row per
agent, and it is **written during the run**, not only at the end — a killed run's manifest
shows its Draft phase `done` and its Cross-examine phase mid-flight:

```json
{"type":"workflow_agent","agentId":"a950f4e4902132002","label":"review:correctness",
 "phaseIndex":1,"phaseTitle":"Review","state":"done","model":"claude-opus-5",
 "lastToolName":"StructuredOutput"}
```

All 57 manifests on this machine carry it, and `agentId` joins 96/96 against the agent
files of the largest run. This supersedes every heuristic: labels come from `label`
instead of prompt-sniffing, status from `state` (`done` / `error` / `progress` / `start`)
instead of inference, and the run's own `logs[0]` is a ready-made summary line
("review-code: 6 lenses, 30 candidate findings, 0 out-of-scope, 15 confirmed"). The
journal remains the fallback when a manifest is absent.

### A Codex review

`review-code` on Codex is a background command, not a Workflow, so Claude Code writes no
manifest, journal or transcript for it. Its runner, `run-codex.js`, writes its own:

```
~/.claude/review-runs/<run>/
  run.json                                              the run manifest above, plus sessionId and pid
  agent-<id>/events.jsonl                               the prompt, then every event `codex exec --json` prints
  journal.jsonl                                         for `wfwatch` and a resume, not read here
```

`run.json` has the manifest's own fields, so `parseManifest` reads it unchanged. Each row
also carries `effort`. `src/codex.ts` finds the runs of the last `recentDays`, turns each
event stream into transcript lines, and hands the run to `buildWorkflowNode` like any other
workflow. The rules it follows:

- **`sessionId` decides the parent.** It is `CLAUDE_CODE_SESSION_ID` from the runner's
  environment, which names the session's transcript. A run without one is left out.
- **A `running` run whose `pid` is gone is `failed`.** A `SIGKILL` or a restart gives the
  runner no chance to say so. So is one whose `run.json` was last written before the machine
  started, because another process can have the number after a restart. A number used again
  without a restart still reads as running until that process ends. A time limit would close
  that gap and open a worse one: a laptop that slept through it would show a live run as failed.
- **A reviewer that has ended waits for nothing.** Its open command gets the result
  `No result: the reviewer ended before this did.`
- **A review counts as activity of its session**, so the chip of a repo you are not looking at
  lights up. The time is the newest of `run.json` and the event files of the reviewers still
  running. The runs are read once per refresh, for the chips and the graph together.
- **The rows name the agents, never the folder listing.** A review that continues does so in the
  same folder. A reviewer that had finished keeps its folder and gets a `done` row that names it.
  One that was cut off runs again in a new folder, and its old folder stays there without a row.
- **A review that continues moves to the session that continued it**, because `run.json` is
  written again. One continued from a shell with no session stays where it was.
- **The model comes from the row.** Codex prints no model of its own, except when it changes
  it: an item of type `error` that reads `model rerouted: <old> -> <new> (<reason>)`.
- **No event has a time.** The last one gets the file's write time, which is what dates
  `waiting on shell · 4m`.
- **`turn.failed` repeats the `error` event before it**, so only the `error` is shown. A
  `tool_call` named `exec` only wraps the commands inside it, so it is left out.

### Liveness

Files are appended as work happens, not flushed at the end. Measured while researching
this document: the active session transcript grew 317,133 → 330,499 bytes over a handful
of tool calls, with an mtime 12 seconds old. Granularity is one complete message — not
token-by-token, but well under the latency that matters for watching a swarm.

---

## 3. Thinking text is not available

Every thinking block on disk is:

```json
{"type":"thinking","thinking":"","signature":"CAISjwUK5wIIEhgCKkDzXKRCnVeLSDFYC706t0ayO/Cqe..."}
```

A grep across all 1.1 GB of `~/.claude/projects` for any `"thinking"` value of 20+
characters returns **zero** matches — main sessions, `Agent` subagents, and workflow
subagents alike. No hook event carries it either: `PreToolUse` / `PostToolUse` payloads
are tool input and output only.

### Why it is empty

Not because Claude Code strips it on write — because the API returned it empty. Thinking
blocks have a `display` setting, and `"omitted"` is the **default** on Opus 5 (and Fable 5,
Mythos 5, Opus 4.8, Opus 4.7, Sonnet 5). Under `"omitted"` the `thinking` field arrives as
an empty string. Thinking still happens and is still billed; only visibility changes.

`display: "summarized"` returns a readable **summary** of the reasoning. The **raw** chain
of thought is never exposed on any model under any setting.

### Summaries are obtainable, and verified working

Claude Code 2.1.250 accepts a hidden flag — `--thinking-display <summarized|omitted>` —
absent from `--help` but present in the parser. In interactive mode the binary already
resolves to `"summarized"` when an internal feature gate is on; that gate is off on this
account, which is why transcripts are empty. The flag bypasses it:

```js
function Jfn({explicitDisplay, isNonInteractive, outputFormat, verbose}) {
  if (explicitDisplay) return explicitDisplay;          // the flag wins outright
  if (!isNonInteractive) return Qht() ? "summarized" : undefined;
  ...
}
```

Measured A/B on the same prompt, same model, 2026-10-19:

| Run | CLI | `thinking` chars | `signature` chars |
|---|---|---|---|
| `--thinking-display summarized` | 2.1.250 | **3,675** | — |
| control (no flag) | 2.1.250 | 0 | 16,400 |
| `--thinking-display summarized` | **2.1.304** | **724** | — |
| `--thinking-display highlights` | **2.1.304** | 0 | present |

And the summary **persists to the transcript on disk**, which is what agent-watch reads —
confirmed by reading the written `.jsonl` back, not just the stream. The text is
substantive prose ("I'm working through all four cases systematically — True/False gods
crossed with 'ja' meaning yes or no…"), not a label.

**Use `summarized`.** 2.1.304 added a third choice, `highlights`, which leaves the
`thinking` field empty and emits no new block type — nothing reaches disk. The resolution
function is byte-for-byte equivalent across 2.1.250 and 2.1.304 (`if (explicitDisplay)
return explicitDisplay`), so the override itself is stable; the *set of values* is not.

Caveat: the flag is undocumented, hidden from `--help`, and its accepted values changed
between two releases three weeks apart. Treat it as an enhancement, never a dependency,
and re-probe `--thinking-display bogus` after any upgrade — the parser error lists the
currently valid choices.

### Version skew to be aware of

Two Claude Code binaries exist on this machine and update independently:

| Install | Path | Updates via |
|---|---|---|
| CLI | `/opt/homebrew/bin/claude` (2.1.304) | `brew upgrade --cask claude-code` |
| VS Code extension bundle | `~/.vscode/extensions/anthropic.claude-code-<ver>-darwin-arm64/resources/native-binary/claude` (2.1.250) | VS Code extension updates |

The extension's bundle is what an in-editor session actually runs, so a wrapper script
must point at the binary whose session you want to affect. agent-watch itself is
unaffected — it reads files, not binaries — but the two can write transcripts from
different versions into the same project directory.

### Format stability across the upgrade

Every identifier the design depends on is present in 2.1.304: `subagents`, `toolUseId`,
`spawnDepth`, `agentType`, `journal.jsonl`, `workflows`, `workflow-subagent`, `gitBranch`.
A transcript written by 2.1.304 carries `cwd`, `gitBranch`, `version`, and `sessionId` per
line exactly as 2.1.250 did. The data model in §2 is verified against the current release.

### Design consequence

The renderer must **print `thinking` text whenever the field is non-empty** and fall back
to the dimmed no-text marker only when it is empty. Both states are real and will coexist
in the same workspace — sessions launched with the flag carry summaries, sessions without
it do not — so this is a required branch, not insurance against a hypothetical.

A thinking block with no text renders as a **dimmed marker with a duration** — an honest
"it thought here for 4s" rather than a gap that reads like missing data.

### The signature is not a backdoor

Decoding one: a protobuf-ish frame, ~45% printable bytes, carrying plaintext metadata
(`claude-opus-5`, `thinking`, a block UUID, `prefix_before_block_v1`) around a
high-entropy payload. Its length varies with the thinking length (816–7,964 base64
characters across one session), so it plainly carries content-derived state — but there
is no client-side key, and its documented purpose is letting the API verify a thinking
block was not altered when you pass it back on a later turn. It is a replay credential,
not a transcript. Treat recovery as closed.

The only route to real streamed thinking is launching agents from the extension itself via
`claude -p --output-format stream-json --include-partial-messages`. That is a different
product — an orchestrator, not a viewer — and is explicitly out of scope. A viewer built on
files keeps working against agents launched that way later, so this door stays open.

---

## 4. Workspace and worktree scoping

The requirement: several tickets in flight in separate worktrees at once, all visible,
grouped separately.

Four facts from the current machine shape this:

1. **Worktrees live inside the main checkout**, at
   `<main>/.claude/worktrees/<user>/<TICKET>`.

2. **Their project dirs are already unified.** `link-worktree-session.py` (installer step
   7) makes each worktree's `~/.claude/projects/<slug>` a **directory symlink** to the main
   checkout's slug — 74 such symlinks exist here. So every session for a repo, from the main
   checkout or any worktree, lands in **one directory**. The extension resolves one path and
   sees everything. It should resolve symlinks and de-duplicate by inode, or it will show
   each session once per worktree alias.

3. **A session's `cwd` changes mid-session.** `EnterWorktree` moves a session from the
   main checkout into a worktree, so the first line's `cwd` is the main checkout and later
   lines carry the worktree path. Worktree identity is the session's **latest `cwd` inside a
   repo**, never its first. `cwd` also goes deeper than the worktree root
   (`.../PLAT-3138/apps/portal`), so matching is a **prefix match against known worktree
   roots**, not equality.

4. **The directory name is not reliable.** The dir named `…-worktrees-dylan-PLAT-3048`
   contains a session whose `cwd` is `…/worktrees/dylan/PLAT-3138`. Grouping must come
   from transcript `cwd`, never from the slug the file happens to sit under.

### Resolution

Discovery is **global, not workspace-scoped** — the user routinely runs sessions in other
repos and wants to see those swarms too. The workspace decides what is *selected*, not
what is *visible*.

```
scan ~/.claude/projects/*          → 25 real dirs (74 symlinked aliases skipped)
  newest .jsonl mtime per dir      → activity + liveness, stat only
newest cwd in a repo, per session  → which repo it is listed under
group by repo, working first, name → the repo switcher
workspace folder → git common dir  → which repo is preselected
within a repo: that same cwd       → worktree tabs
```

A full stat-only scan of all 25 project dirs measures at **1 ms**, so it can re-run on every
refresh. The expensive part is parsing transcripts, and that stays lazy — only the selected
repo's visible sessions are parsed whole. For the others, discovery reads only what it needs to
find the newest `cwd`.

Being global also removes a failure mode rather than adding one: with workspace-scoped
discovery, a session that had moved into a worktree via `EnterWorktree` could resolve to a
project dir the workspace never looked at. Scanning everything and grouping by transcript
`cwd` sidesteps that entirely.

Opening the main checkout or any worktree still lands on the same repo, since both resolve
through `git rev-parse --git-common-dir`. A workspace that is not a git repo but holds some
gets no preselection: the switcher opens on a repo with work in it.

### A session is filed under the repo it works in

The list above once grouped by `cwd` only *within* a repo. Which repo a session belonged to came
from its project dir, so from the folder it **started** in. That holds while sessions start in
their own repo. It broke for an editor window opened on `~`, where a session starts, goes into a
repo and makes a worktree there. Claude Code keeps the transcript in the project dir of `~`, and
only the `cwd` field moves. `discover()` found that `~` is no git repo and dropped the whole dir,
so none of its sessions showed in any window, and the chip of the repo each one worked in did not
count it.

`placeByRepo` in `placement.ts` now moves each session to the entry of its repo, and makes an
entry when the repo has none. The rules it depends on:

- **The place is the newest `cwd` that git can put in a repo, not simply the newest.** A session
  that leaves its worktree and works in its scratchpad records a `cwd` under `/private/tmp`. The
  plain latest `cwd` sent a live session back to `~`, where the this-window filter then hid it.
  A session that never entered a repo takes the folder it started in.
- **Discovery runs every 2s, so only new bytes are read.** `newestCwd` reads back from the end,
  64KB first and four times more each time, and stops at the first folder in a repo. The store
  keeps the answer, and afterwards reads only what was added. It continues from the last
  complete line, since a poll can land while a record is half written.
- **The search stops 4 MiB from the end.** One huge transcript outside git would otherwise be
  read and parsed whole. In the sessions of one week started in `~`, the newest repo folder was
  at most 347KB from the end, and the longest line was 1.2MB. A session that has written more
  than 4 MiB since it last worked in a repo is listed under its start folder when the tab opens,
  until it works in a repo again. An open tab keeps the place it has already seen.
- **Refresh searches every transcript again.** A folder can become a repo after the session
  entered it, and the lines that name it have been read by then. Refresh resets the read
  position and keeps the known place for a transcript that has none in its last 4 MiB. It costs
  about 0.9s instead of 0.5s; the 2s poll still reads only what was added.
- **Folder and branch come from one record.** A later record from a scratch folder says `HEAD`,
  and one from the next repo names a branch this repo never had. Taken with the older folder,
  the first kept finished work on screen and the second hid a live session.
- **Two repos can have one slug.** `foo-bar` and `foo_bar` both become `-foo-bar`, so an entry is
  matched by slug only while its own repo is unknown. The slug is also the key of the chip: the
  first repo by path keeps it, and the other takes its path as key. The order of arrival would
  swap the two chips whenever the other one worked last.
- **A removed worktree still names its repo.** Git cannot answer for a folder that is gone, so
  `repoOf` asks again for the part before `/.claude/worktrees/`. The session then reaches its
  repo and is judged there, as cleaned-up work.
- **A project dir whose start folder is gone does not speak for its repo.** Its path comes from
  its newest sessions, and one of those can have started in a worktree since removed. Its
  sessions are placed one by one, so a live one is not dropped with it.
- **`HEAD` is not a branch.** A session started outside git records `HEAD` until it enters a
  worktree. Read as a name, it is a branch git does not list, which means cleaned up.
- **A submodule belongs to the repo that holds it.** Its common dir is
  `<repo>/.git/modules/<name>`, so `repoRootFor` drops everything from `/.git` on. Its branches
  are its own: when the repo does not list a session's branch, `isCleanedUp` asks git again in
  the session's folder. That is one more command for each folder with such a session, every 15s
  at most. No repo here needed one when this was measured.

Listing `~` as one more chip was the smaller change and was rejected. A window on the repo itself
would still miss the session, sessions of different repos would share one `main` chip, and the
cleaned-up rules below cannot work on a folder git does not know.

### Work that has been cleaned up

Deleting a branch or removing a worktree is the clearest statement available that a piece
of work is finished, and it is one the transcripts do not get: they stay for
`cleanupPeriodDays` (30) afterwards. Measured on this machine, **25 of the 49** retained
gridmatic-dev sessions were on branches that no longer exist — half the list was closed
tickets. Two rules, both answered by git rather than by guessing at path names:

- the session's worktree must still appear in `git worktree list`;
- the session's `gitBranch` must still appear in `git branch`.

A folder is listed only when it is inside a git work tree, which is what removes
`/private/tmp` and the per-session `…/scratchpad` directories from the repo row — they are not
repos, so no name-matching on "tmp" is needed. The one exception is a folder this window has
open, matched exactly: a session that has just started in `~` has to show somewhere. Every
folder *inside* an open one would be too wide, since a notification helper keeps 1,243 sessions
in a folder under `~`.

A worktree made seconds ago is missing from the 15s cache, and looked removed. When a session
written within the live window looks removed, `loadSelected` drops that repo's cached lists and
asks git again, once for each session, folder and branch.

Finding this exposed a grouping bug underneath. `worktreeRootFor` matched the longest
*known* root first and only fell back to the worktree path pattern, but the main checkout
is a path prefix of every worktree under it, so a **removed** worktree's cwd matched the
main root and its sessions were filed under `main` — which is precisely why deleted tickets
showed up where it was least expected. The pattern is now tried first, so a worktree path
identifies its own root whether or not git still knows it.

Both rules only apply when git answered: an empty `worktree list` or `branch` result means
the question could not be asked, and nothing is hidden on the strength of a failed
subprocess. Nothing is deleted either — `agentWatch.hideDeletedWork` turns the filter off,
and the status line always reports the count it hid, so the UI never silently shrinks.

The cost had to be paid down before it shipped. `reload()` runs on **every 2s poll**, so
asking git per repo per tick would have meant ~35 process spawns every two seconds against
the 1 the panel used before. `GitFacts` memoizes the lists for 15s and the repo of each path
for 5 minutes, and is cleared by the explicit refresh. Filing by repo asks about more paths:
a first refresh of a window on `~` runs 47 git commands, against 18 before, and the next 11
refreshes run none.

---

## 5. UI

One editor webview tab, `Agent Watch`, opened by a command and restorable across reloads.

The main surface is a **node-and-edge graph**, not a collapsible outline. An edge means
*spawned by*, so the shape of a run is legible at a glance: which agent fanned out, how
wide, and how deep the nesting went.

```
  repo:  ▾ gridmatic-dev ●●●     (tlaloc-env ●  ·  Demeter  ·  5 more)
  tabs:    main ●     PLAT-3048 ●●     PLAT-2715     ftl-worker
  ─────────────────────────────────────────────────────────────────────

                                    ┌──────────────┐
                              ┌─────┤ review:bugs  │ ✓ 3 findings
                              │     └──────────────┘
   ┌───────────────┐    ┌─────┴────┐  ┌──────────────┐
   │ session       │────┤ wf_8a8d  ├──┤ review:perf  │ ✓ 0 findings
   │ 952ca67e   ● │    │ 11/16    │  └──────────────┘
   └───────────────┘    └─────┬────┘  ┌──────────────┐   ┌─────────────┐
                              └───────┤ verify:auth  ├───┤ Explore     │ ◐
                                      │ ◐ 0m18s      │   └─────────────┘
                                      └──────────────┘
```

- **The two scope rows are told apart by more than position.** Repo chips and branch chips
  started out identical pills on adjacent lines, which is legible only while neither row
  wraps — and both do, at any realistic panel width. Each row now carries a caption in a
  fixed left gutter (a two-column grid, so wrapped chips stay in their own block rather
  than flowing under the label), a hairline separates the rows, and repo chips are square
  and bold against the branch chips' pills. Checked by rendering the real stylesheet in
  headless Chrome at 380px, where each row wraps to three lines and still reads correctly.
- **Branch chips are sorted by name.** The order was newest session first, which moved a
  chip every time another branch wrote a line. `groupByWorktree` now sorts on the label,
  case-insensitively and with digits compared as numbers.
- **The branch a panel opens on is the first one with work in it.** `defaultGroup` used to
  return `main` whenever it had a session, and `active only` then drew an empty canvas while
  another branch was working. It now takes the first group, in chip order, whose chip carries
  a count, and falls back to `main`, then to the branch touched last.

  Changing the default alone would not have been enough. One `Store` serves every tab the
  window opens, so a `main` chosen while the repo was quiet outlived every poll and even a
  closed tab. `worktreePicked` records whether the branch was clicked. A clicked branch is
  never swapped. An unclicked one is swapped only when it has no work and another branch
  does, so the canvas does not leave a working branch because an earlier name woke up.
  `settleWorktree` applies that after each load and when `active only` changes.
  With `active only` off it is not swapped at all, since a quiet branch then shows
  finished work somebody may be reading. A new tab forgets the click; revealing an open one
  does not.

  `loadSelected` returns without writing when the selected repo changed during its awaits.
  Otherwise a poll in flight during a click gave the new repo the old one's default, and
  `main` exists in both. The panel posts that pass as still loading, because the queued one
  is what loads the new repo.
- **A window on a folder of repos follows the work, by the same rule.** `matchRepo` took the
  longest repo path inside the open folder as the window's own, which is right for a package
  inside a repo and arbitrary for `~`: it opened on the same quiet repo every time. It now names
  none for a folder outside git that holds listed repos. `settleRepo` is `settleWorktree` one
  level up: `repoPicked` records a click, a clicked repo is never swapped, and an unclicked one
  gives way only when it has no work and another repo does. Without that, a session you watch in
  `~` leaves the canvas blank when it enters a repo. Two more rules keep the view still. It does
  not move while a node's detail is open, because the modal closes when its node leaves the
  graph. And a session that a load found cleaned up, or not working, no longer counts on its
  repo's chip: a cleaned-up one until its folder or branch changes, the other until it writes
  again. A repo that is not loaded is counted by write times alone, and a finished review or
  workflow is a recent write. Without this, two repos whose last work had just ended would swap
  on every poll for a minute.
- **Clicking a branch chip only scopes the graph.** A click once also opened the branch's
  chat through the same `claude-vscode.editor.open` call as the `↗` button. That was removed. The command gives
  no way to tell whether a session's tab is already open, so a click could not reliably
  switch to an existing tab rather than act on a new one. The `↗` button on a session node
  stays the one explicit way to open a chat.

  The main checkout is one chip, keyed and labelled `main`. `groupByWorktree` takes the
  first root `git worktree list` reports, which is always the main checkout, as `mainRoot`.
  A session whose root is that path joins the same group as a session with no `cwd` or one
  outside every known root. The project's own path cannot stand in for it: that is the
  first `cwd` a transcript recorded, which can be a subdirectory or a sibling worktree. Before this the main checkout was
  keyed by its path and labelled with its branch, so a repo with both kinds of session
  showed two chips named `main`.
- **The tab carries its own icon.** `WebviewPanel.iconPath` takes a `{light, dark}` pair of
  file URIs; left unset you get the editor's generic webview glyph, which is what every
  other untitled panel shows. The mark is the thing the tool draws — one node branching to
  two — at a 16px viewBox, since that is the only size a tab ever renders it at. Tab icons
  are **not** recoloured the way codicons are, so the two variants carry their own colours
  (`#C5C5C5` / `#424242`) rather than `currentColor`. They live in `media/`, outside the
  `dist/` the `.gitignore` drops, and `vsce` picks them up with no `.vscodeignore` entry —
  verified in the packaged vsix rather than assumed.
- **Both chips count the same thing: a session with work in it.** They used to disagree
  twice over. A repo chip counted session transcripts newer than the live window, which
  misses the ordinary swarm shape entirely — the *agent* writes while the session that
  spawned it sits idle, so a repo with four agents running showed no dot at all. And a
  branch chip counted only `live`, so a session blocked on a tool lit neither. Now a
  worktree group counts each session `active only` would draw: one with something `live`
  **or** `running` in it that `hideIdleHours` does not hide. The idle test matters because a
  session killed inside a tool call reads as `running` for as long as it is loaded. And
  `scanProjects` folds the newest mtime
  under each session's `subagents/` into an `activityMs` the repo chip uses instead of the
  transcript's own. The selected repo skips the approximation and sums its real group
  counts, since its tree is already loaded. Those counts belong to `loadedRepo`, not to
  `selectedRepo`: the panel posts a state between a click and the load, and there the new
  repo would borrow the count of the one it replaces and jump to the front of the row.

  The walk is bounded to the newest `ACTIVITY_SAMPLE` (5) sessions per project — liveness
  is a question about recent sessions, and the alternative is restatting every agent
  transcript of every repo on a 2s poll. A full `scanProjects` over this machine measures
  **5.9 ms**.

  The approximation is honest about its limit: for a repo you are not on, `activityMs`
  sees a *writing* agent but cannot see a *blocked* one, because knowing that requires
  parsing the transcript. A blocked agent in an unselected repo therefore still shows no
  dot until you open it.
- **Working repos come first, and each half is sorted by name.** Working means the chip
  carries a count, so the order never disagrees with what the row shows. The row was sorted
  by last write, which moved a chip whenever another repo wrote, with the repo this window
  has open pinned first. The pin went too, because a quiet home repo would stand ahead of the working ones.
  The cost is the limit above: a chip changes half when an unselected repo writes nothing
  for the live window, or when opening a repo reveals a blocked agent.
- **The repo this window has open is marked with a dot.** The mark is a CSS pseudo-element rather than a left border, because the home repo is usually also
  the *selected* one and a border is invisible against the selected fill — caught by
  rendering both states rather than only the one being designed. The workspace lookup is
  memoized per path: it costs a `git rev-parse`, and a window's folder does not change.
- **Layout is a left-to-right layered tree.** Depth grows rightward, siblings stack
  vertically. This matters: a swarm is wide and shallow (16–27 siblings at depth 1), so
  breadth must land on the axis that scrolls naturally. Top-down would put 27 nodes
  side by side and force horizontal scrolling for the common case.
- **Layout comes from `d3-hierarchy`** (`tree()`), bundled via npm — a pure function from
  node tree to coordinates, with no DOM dependency, so it unit-tests directly. Rendering
  is hand-written SVG; no charting framework, no CDN (CSP would block it anyway).
- **Status is carried by the node itself** — border colour, a word and a drawn mark in the
  card's top-right corner, so it reads without clicking and without relying on colour alone:
  `live` is amber `WORKING` with an arc circling the mark every 1.3s, `running` is blue
  `WAITING` with the same arc at 2.6s, `done` is a green `DONE` disc with a check, and
  `error` is a red `FAILED` disc with an exclamation mark. The live card also takes an amber
  border and a faint amber fill. No visible node is ever `idle` — that status exists only on
  the synthetic forest root, which `layoutForest` filters out before rendering.

  Live was green until the redesign modelled on agenttrail, which uses amber for the one
  thing that is happening now. Green moved to `done`. The amber is `--vscode-charts-orange`
  with a `#d18616` fallback, the only literal colour in the stylesheet. The status words are
  drawn in a 55% mix of the status colour into `--vscode-foreground`, never in the raw chart
  colour. A chart colour is tuned for marks, and raw orange on Light Modern's widget
  background measures about 2.8:1. The mix lands near 4.9:1 there and near 7:1 on Dark
  Modern. The marks themselves use the raw colour, where 3:1 for non-text applies.
  An agent node's label is the `.meta.json` `description`, with `agentType` as its sublabel.
- **A node names the model and effort it runs on**, in the monospace kicker on its top row,
  after its kind (`AGENT · SONNET 5.5 · HIGH`). Both are read
  from the newest `assistant` line of the node's **own** transcript (`latestRuntime`), which
  is the only source present for every agent kind: the subagent `.meta.json` carries a
  `model` in 51 of 299 files and mixes aliases with ids, the parent's `Agent` tool input
  carries one in 130 of 441 spawns and never an effort, and an `api-request` line names the
  model of a side request rather than of the session. The effort is taken from the same line
  as the model and never from an earlier one, so a session that moved from a model that
  records an effort to one that does not shows the model alone instead of a stale effort.
  `<synthetic>` lines are skipped. A workflow agent with no transcript yet falls back to the
  manifest's `model`; a workflow or phase node has neither and its kicker names only its kind.

  The label is built by `modelLabel`: drop `claude-`, a trailing release date and a
  `[1m]`-style suffix, capitalise the family and join the version digits with a dot, and
  hand back any id that does not fit that shape unchanged rather than guess at it.

  The card is five rows: kicker with status word and mark, a 13px bold title, a meta line
  (sublabel and counts, or what it is waiting on), a 3px bar for the share of children that
  finished, and an action row with `SHOW CHILDREN · n` on the left and `↗` on the right.
  `tree().nodeSize` takes one size for the whole layout, so every node is 256×96, up from
  190×64, whether or not it has a bar or an action. The kicker's capacity is computed against
  the width of its own status word, so a long runtime is clipped before it reaches `WORKING`.
  `nodeChrome.test.ts` asserts that no two rows or controls overlap at the largest count.
- **A session node carries the title on its editor tab**, not its UUID. Claude Code writes
  the tab title into the transcript itself: `{"type":"ai-title","aiTitle":…}` for the one
  the model generates, `{"type":"custom-title","customTitle":…}` for one renamed by hand.
  Both are re-emitted throughout the run and **interleave** — a session renamed `PLAT-3138`
  still gets fresh `ai-title` lines after the rename — so last-line-wins would hand the
  model's guess back to someone who had already overruled it. The hand-set title therefore
  wins outright, and only within each kind does the newest line win. 505 of the 578 sessions
  touched in the last week carry one; the remainder (all but a handful being one session
  seen through 70 worktree symlinks) fall back to the first 8 characters of the UUID.
- **A session node opens its own chat.** `claude-vscode.editor.open` is undocumented past
  its title, but the extension calls it internally as
  `(sessionId, initialPrompt, viewColumn)` and its `createPanel` keys open panels by
  session id — so passing an id reveals that chat if its tab is still open and resumes it
  from the transcript if not. The prompt argument is passed as `undefined` deliberately:
  with one set, revealing an already-open session pops a "Your prompt was not applied"
  notice. Being a contributed command and not API, it is probed through
  `vscode.commands.getCommands(true)` first, since `executeCommand` on a missing id rejects
  with a raw `command 'x' not found`.

  The guard that matters is the folder the session **started in**. Claude Code resolves a
  resumed session's working directory from `workspaceFolders[0]`, not from the transcript, so
  resuming a session of another folder would attach it to whatever this window has open — and
  agent-watch deliberately shows every repo on the machine. It also looks for the transcript
  only in the project dir of the window's folder and in those of its git worktrees (read from
  the code of its extension 2.1.358). So the button opens a chat when the window has the start
  folder open, or a folder around it whose project dir holds the transcript, as with a linked
  worktree. Every other window is refused, with an offer to open the start folder. The latest
  `cwd` plays no part: judged by that too, a session that moved was sent from one window to the
  other and opened in neither. A sibling worktree is shown but refused, since resume attaches by
  folder. The open folders are read after the last `await`, because one can close while the
  command list loads. One accepted side effect: any column other than
  `ViewColumn.Active` makes the extension set its own preferred location to `panel`, and
  `Active` would open the chat on top of Agent Watch itself, so the preference is allowed
  to move — which is what asking for a tab means anyway.

  Geometry: the button sits at the right end of the action row, below the progress bar and
  clear of `SHOW CHILDREN · n` at a three-digit count. The title and meta rows therefore run
  the full card width whatever chrome a node carries, and only the kicker's capacity
  depends on anything, namely the width of its status word. Every one of those boxes is
  asserted clear of the others rather than assumed.
- **Click a node → modal** with that agent's full event stream: tool calls, arguments,
  results, text output, and thinking summary when present. The modal is where "a lot of
  information" lives, keeping the graph itself scannable — which is the whole point of
  choosing a graph over nested line items.
- **A row never occupies less than a third of the viewport.** Framing by fit alone caps at
  100%, which leaves one or two children as a couple of small boxes adrift on a large
  canvas — technically framed, practically still lost. The scale is therefore raised until
  the row covers at least `MIN_HEIGHT_FRACTION` (1/3) of the canvas height, bounded twice:
  never past `MAX_ZOOM` (4), the same ceiling the wheel stops at, and never so far that the
  box stops fitting *across*, which is what keeps a short wide tree from being magnified
  off both edges.

  A third bound exists because the first two were not enough: a row of one taken literally
  to a third of the viewport wants 5×, which is a single box filling the screen. The
  fraction is therefore computed against `max(row height, the height three nodes would
  take)`, so **three nodes is the most magnified anything ever gets** and shorter rows
  share that zoom rather than exceeding it. Since the cards grew to 96px a three-node row is
  320px tall, so the rule now magnifies only on a canvas taller than about 960px. On a
  1200×700 canvas every row of 1–3 lands at 1.0, at 14%, 31% and 48% of the 670px left below
  the floating toolbar. `fitToView` runs through the same function, so a lone session node
  opens at 1.0×, 96px tall on screen. The figures before were 1.04 for rows of 1–3 with
  64px nodes, a lone node then being 67px on screen, and 1.37 with 46px nodes before that.
  The magnification tests in `focus.test.ts` run on a 1000×1200 canvas for this reason.

  Every frame (`Fit`, expand and collapse framing, and the live card's fly-to) is computed
  against the canvas minus the band the floating toolbar and live card cover
  (`floatingInset` in `webview/main.ts`), so a fitted graph never starts under them.
- **Expanding a node frames what it just revealed**, rather than refitting the whole tree.
  Refitting was the obvious thing and the wrong one: the point of clicking expand is the
  children, and a refit answers by zooming *out* until they are too small to read. The new
  view is scaled from the children's bounding box and centred on the wider box that reaches
  back to the parent, so the edge into the row stays visible — but only while that wider box
  still fits across; past that the parent is dropped and the children are centred alone,
  since the children are what the click asked for. Floored at the same 0.55 as `Fit`. Past
  that floor the row is anchored at its **top** instead
  of centred, so a 96-child expansion starts at the first child and scrolls down rather
  than dropping you in the middle of a row with no way to tell which end you are at.
  Collapsing reframes the same way, on the row the toggled node now sits in — its siblings,
  or every session when it is a root — so the view lands on the level you just stepped back
  out to. Holding the raw transform instead would drift, since the tree reflows underneath
  a collapse.

  The one asymmetry is what happens when the row will not fit. An expansion anchors to the
  row's top, because the first child is where you start reading. A collapse anchors to the
  **node you clicked**: collapsing one agent inside a 90-sibling row would otherwise throw
  the view to the top of that row and lose your place entirely. So `frameBox` takes an
  optional `anchor` — the sub-box to keep centred when the row overflows — and only the
  collapse path passes one.
- **Panning must not select the labels it drags over.** A drag across the canvas is a
  native text selection as far as the browser is concerned, so nodes light up blue as you
  move. Two fixes, because either alone leaves a gap: `user-select: none` on `#canvas`
  stops the selection forming, and `preventDefault()` on the mousedown stops the drag
  *starting* one. Both are scoped to the canvas — the detail modal lives outside it and
  must stay selectable, since copying a tool's output is the point of opening it. Verified
  by reading `getComputedStyle` in headless Chrome rather than by eye: canvas and SVG text
  `none`, overlay and its `<pre>` `auto`.
- **The status text gets its own element; the controls are not in it.** `renderStatus`
  calls `replaceChildren()`, and it used to call it on the whole status *row* — which also
  holds `−`, the zoom percentage, `+` and `Fit`. So the first render deleted every control
  on the row, permanently and silently: the zoom buttons never worked and `Fit` was never
  reachable, which is why it got asked for as a new feature. Adding a control that
  `renderStatus` also *reads* turned that into a hard freeze — the second render threw
  `missing element`, the message handler died, and the panel sat on "Scanning…" forever.
  The text now lives in its own `#status-text` span and only that is replaced. The message
  handler also catches, writes the message into the status line and rethrows, so the next
  such bug is visible instead of looking like a hang. The zoom controls have since moved to
  a toolbar floating over the canvas's top left. The header pill (`#pulse`) sits beside
  `#status-text` rather than inside it, for the same reason. `panel.test.ts` asserts both.
- **`Fit` uses a lower floor than the expand-framing.** 0.55 is a readability floor for a
  row you just opened; applied to the whole graph it means `Fit` provably does not fit —
  a wide deep tree is pinned at 0.55 and clipped off the right edge, and pressing `Fit`
  again just re-clips it. `MIN_FIT_SCALE` is 0.15, so the graph lands on screen whenever
  0.15 can hold it, and clamps there rather than shrinking a 96-agent run to an illegible
  smear. The two floors are different numbers because they answer different questions.
- **`expand all` and `collapse all` are two buttons, not one toggle.** Opening 96 nodes and
  leaving the user to close them one action at a time would be worse than not having the
  button. One toggle did both, and closed only when every branch was drawn open. A branch
  that `active only` hides, or one in another worktree, is never drawn, so the toggle could
  open everything and then never close it. Each button now sets every branch of the repo one
  way, without reading what is on screen. `collapse all` leaves one card per session and,
  like a collapse by hand, outranks the live path opening itself.
- **The this-window filter starts on.** Opening onto all 25 project dirs makes the common
  case — "what is running in the thing I have open" — a click away every single time, and
  the sessions it hides are the ones this window could not resume anyway. It is a toggle
  rather than a setting because the wide view is a glance, not a mode. `hidingOtherWindows`
  still gates on `workspaceFolders`, so a window with no folder open is unaffected rather
  than empty, and the two store tests that exercise the *on* transition now switch it off
  explicitly instead of leaning on the default.
- **`active only` filters the tree, not the node list, and a failure is not active work.** With a dozen
  sessions retained per repo, nearly everything on the canvas is finished work, and the one
  thing you opened the panel for is a single amber card among them. The filter drops any node
  with nothing `live` or `running` in it — which is a *subtree* question, not a node one, so
  it is answered by the `activity` field `propagateActivity` already computes: the same rule
  that paints the path to a working agent amber keeps that path on the canvas, and a node is
  kept whenever it is active itself or any descendant survived. **An `error` node is no
  exception, and it used to be.** It was kept whatever its activity, on the grounds that
  `propagateActivity` pointedly does not propagate failure upward, so a filter taking
  activity alone would delete a crashed agent out of a finished tree and leave the run
  looking merely over. That holds for one dead node and inverts at a dozen: `error` is the
  only terminal state that never ages out, while whole sessions leave the view after
  `recentDays`, so the filtered canvas accumulated killed and failed nodes until live work
  was the minority of it again — which is the condition the filter exists to clear, arrived
  at by the filter itself. The failures are one toggle away, which is already what both the
  status-line tooltip and the empty state tell the reader; neither ever claimed an exception
  for them, so the strings needed no edit and the code was the outlier. Hiding one cannot
  bury live work either: the prune keeps any node whose children survived, and
  `propagateActivity` sets `activity` on an `error` node from its strongest descendant while
  declining only to overwrite its `status`, so a `FAILED` node with a running agent under it arrives
  with its whole path. The one deliberate exception left is that the prune **copies** rather
  than mutating: `view()` runs on
  every 2s poll off the same loaded trees, so a mutating filter would progressively eat the
  model and never grow back when it was switched off.

  It starts **on**, and the recorded reason it started off is worth keeping because it names
  the thing that had to be true before the default could flip. That reason was: the
  this-window filter hides work this window could not resume anyway, while this one hides
  work by the clock, and a panel that opened onto an empty canvas on a quiet machine reads as
  a broken extension. The second clause is what stopped being true. `inactiveHidden` is
  reported in the status line next to the `hideDeletedWork` count for the same reason the
  latter is — the UI never silently shrinks — and the empty state names the filter rather
  than claiming there are no sessions, since the worktree chips underneath it are still
  showing their live counts. So the filtered canvas on a quiet machine does not go blank; it
  says which filter emptied it and how much it took, which is a quiet machine reporting that
  it is quiet. Against that, the cost of starting off is paid on **every** open: with a dozen
  sessions retained per repo the unfiltered view is nearly all finished work, which is the
  condition stated at the top of this bullet as the filter's whole purpose — so defaulting to
  off meant defaulting to the problem. Measured across the 81 repos with anything inside
  `recentDays` on one machine, **68** have something inside the idle window to show and 13
  open to the named empty state.

  **The default flip does not need `hideIdleHours` to be safe, and the measurement that
  settled that is recorded here because it was first asserted the other way round.** The
  worry was a stale tree that reads as active and so survives this filter forever: an agent
  is `running` while the `tool_use` that spawned it carries no `tool_result`, which is what a
  session killed mid-`Agent`-call leaves on disk, and `propagateActivity` would lift that to
  the session. Scanning `~/.claude/projects` for it found **zero** instances — every one of
  the 8 Gaia sessions inside `recentDays` reads `done`, including one with **72 nodes at 105
  hours old**. A first pass had claimed 394 such agents across 3 sessions, and that number was
  an artefact of the probe rather than a property of the data: it looked for the completing
  `tool_result` only in the **session** transcript, whereas `buildSessionTree` resolves each
  agent's owner to the agent that *spawned* it and asks that transcript's `completed` set — and
  `buildWorkflowNode` independently settles every agent to `done`/`error` when the manifest
  says `completed` or `killed`. Two mechanisms already close the hole, which is why the shape
  survives in `graphLayout.test.ts` ("does not spring open a branch whose only claim to
  activity is a stale launch") as a layout concern and not as a status one.

  So the two filters are **near-redundant in the default view** and that is stated rather
  than hidden: anything idle for a day is `done`, which this filter already drops, so turning
  `hideIdleHours` on changes the accounting in the status line more often than it changes the
  canvas. Its value is in the view this filter is switched *off* for — see the
  `hideIdleHours` bullet below.
- **`hideIdleHours` prunes at the root and keeps the subtree whole, which is the opposite of
  how `active only` prunes.** `recentDays` (7) is the *load* window and stays one: it is the
  right span for going back to find something and the wrong one for what the panel renders,
  where 79% of what it retains is over a day old (2,689 of 3,414 sessions, measured). The
  view it is for is the one you get by switching `active only` **off**, which is the
  deliberate "show me what finished" gesture and which was otherwise a week of finished work
  — the condition that filter exists to clear, reached by the only control that clears it. So
  a second window, 24h, hides a session with no activity anywhere inside it — and a session inside the
  window shows **every** descendant, however long ago that agent finished. The asymmetry is
  deliberate and is the requirement rather than a simplification: a session you are looking
  at again is one whose earlier agents are the context you came back for, so a per-node age
  test would strip a revived run back to the one agent that woke it and leave it looking as
  though it had never done anything. `active only` asks a subtree question and answers it
  bottom-up (keep a node if any descendant survived); this asks a root question and answers
  it top-down (keep everything beneath a root that survived).

  Three consequences fall out of that shape. **Idleness is the rollup, never the session
  transcript's own mtime** — `newestActivityMs` takes the max over the subtree, so a run whose
  own transcript went quiet while its agents worked overnight is kept, which is the same
  reason `propagateActivity` exists for status. **It needs no node copying**, unlike
  `pruneInactive`, because dropping a whole root never rewrites a surviving one — so the
  non-mutation constraint on `view()` is satisfied by construction rather than by discipline,
  and `pruneStale` returns the original subtrees by reference (there is a test pinning that,
  since a later "tidy-up" to `{...node, children}` would silently add the copy cost to every
  2s poll for nothing). And **it lives in `view()`, not in `loadSelected()`**, which looks
  like it contradicts the this-window rule below and does not: `addAgentActivity` does fold
  subagent mtimes into a session-level `activityMs`, but only for the newest
  `ACTIVITY_SAMPLE` (5) sessions per project, so sessions 6–12 of the `maxSessionsPerRepo`
  cap would be judged on the session transcript alone and a run whose agents worked overnight
  would be wrongly hidden. The question needs the loaded tree; the this-window question does
  not.

  `0` turns it off, following `zoomSensitivity` where `0` already disables wheel zoom, and
  `staleHidden` is reported in the status line beside the other two counts — the UI never
  silently shrinks. It is a **setting** rather than a toggle, unlike the two chips, because it
  is a retention policy like `recentDays` and `hideDeletedWork` rather than a glance.

- **The this-window filter is applied at discovery, not only on load.** Learning a repo is
  empty by loading it only works for the repo you are *on*; every other chip keeps its
  place until you click it, which is the opposite of hiding it. The filter needs no load
  anyway — `discover()` already resolves each project's path through `peekProjectPath`, so
  whether a repo belongs to this window is known for all of them at once, before any
  transcript is read.
- **The this-window filter matches by git repo, with the folder path kept.** A path counts
  when it is inside an open folder **or** when `git rev-parse --git-common-dir` puts it in the
  same repo as one. A pure path test hid a worktree checked out *beside* the main checkout
  (`~/app-feature` next to `~/app`), and hid main-checkout sessions from a window opened on a
  worktree. The path test is kept rather than replaced, so a nested repo or submodule under
  the open folder still shows, and a deleted directory or a non-git folder falls back to
  exactly the old answer. The path test runs first, so a session inside the folder never
  costs a git process; the rest go through `GitFacts.repoRootFor`, cached for the 5-minute
  repo-shape TTL. One cost of that TTL: a removed sibling worktree can stay visible, filed
  under `main`, for up to 5 minutes unless its branch was deleted too.
- **A scope with nothing in it is hidden, and you are moved off it.** An empty chip is a
  click into a blank canvas. Worktree groups are built from sessions so they are non-empty
  by construction, but a *repo* can empty out under `hideDeletedWork` or the this-window
  filter — and that is only knowable after loading it. `loadSelected` therefore records
  the slugs it finds empty, hides them, and advances the selection to the next repo not
  known to be empty, bounded by the repo count so it cannot spin. The record holds the repo's
  sessions with their folders and branches, so a session that joins the repo or changes branch
  brings its chip back. The
  selected repo is never hidden while you are on it, so the chip row never silently loses the
  thing it is highlighting.
- **Pan and zoom**, with a `Fit` control. The viewport refits automatically whenever the
  graph's *shape* changes — scope key plus node count plus dimensions — because a zoom
  level chosen for a 96-node run leaves a single-node session off-screen on an apparently
  blank canvas. Manual pan/zoom is preserved within a shape, and discarded when it changes.
- **A node expands itself the first time it gains children, and only then.** Watching a
  swarm start means watching agents appear under a node you are already looking at, and
  having to click `SHOW CHILDREN` each time defeats the point. The rule has to be "gained
  children while you were watching", not "has children" — `FirstChildrenWatch` therefore
  records every node id it has seen, and claims one only when a node it saw *without*
  children turns up *with* them. Seeding on the first pass is what keeps an
  already-populated tree from exploding open the moment the panel is opened. After that one
  claim the node is never claimed again, however many more children arrive, and an explicit
  collapse is never overridden.

  "Seen" has to mean **on screen**, not "in the index", and the set has to be **pruned to
  what is on screen each pass**. Indexing every worktree group of the repo meant a node
  registered while you were looking at `main` counted as seen, so switching to the worktree
  a swarm had been running in found it already blown open — the exact flow this repo's own
  `fix-linear` encourages. The same leak reaches a session that slides out of
  `maxSessionsPerRepo` and returns, one that `hideDeletedWork` drops and restores, and a
  repo that `discover()` silently reselects. Pruning fixes all four and bounds the memory:
  unpruned, the busiest project here would retain ~2k ids a month with 205 on screen.
  `hadChildren` is still carried forward for ids that *are* present, so children vanishing
  and returning does not re-fire the claim.

  The claim is also capped at `DEFAULT_AUTO_COLLAPSE`. Without that, a `review-code` run
  spawning 20+ agents floods the canvas when watched live and stays collapsed when opened
  cold — the auto-expand override is permanent and sits *before* the fan-out guard in
  `isExpanded`, so it silently repeals it. A small arrival opening itself is the ask; a
  96-agent fan-out doing so is what collapsing-by-default exists to prevent.
- **Arriving at a tree opens the path to whatever is live in it.** The depth rule exists so
  you are not drowned on arrival; a branch with a working agent in it is the exception,
  since that is what you opened the panel to see. `propagateActivity` already marks every
  ancestor of a working node with `activity`, so `isExpanded` opens any node whose subtree
  is `live`, at any depth.

  `live` and **not** `running`, deliberately. `running` only means "launched, no
  `tool_result` yet", and this document records at length how long that claim can outlive
  the work — a journal `started` with no `result` never retires. Opening on
  `activity !== undefined` therefore sprang month-dead sessions fully open on arrival,
  the opposite of the request. `live` is the only status backed by evidence that something
  is happening *now*, and it is the one drawn in amber, the colour reserved for work happening now.

  The fan-out cap still applies. Without it a 90-agent `Verify` band would open itself the
  moment one member wrote a line — exactly the flood collapsing-by-default exists to
  prevent. The band stays shut, drawn amber with its `SHOW CHILDREN` action, so you can see where to click.
  An explicit collapse outranks all of it, and the expansion is not sticky: when the work
  stops, the branch closes again.
- **The graph opens collapsed, by depth.** Width was the wrong rule: with every layer under
  the 12-child threshold, a real `gridmatic-dev` view expanded to **33 nodes at
  988x1348px**, which fit-to-view then shrank below readability. Depth is what controls
  size. `initialDepth` (default 1) expands each session and one level below it; the same
  view now opens at **3 nodes, 456x108px**, at full zoom. The width rule still applies
  within an expanded level.
- **Every node with children carries a `SHOW CHILDREN · 90` action** (`HIDE CHILDREN` once
  open) that expands or collapses that branch in place, and a bar above it showing the share
  of those children that have finished, counted over all of them whether shown or not.
  Clicking the action toggles; clicking the card body opens its detail. An explicit toggle
  always beats both default rules. It replaced a `▸90` count badge in the top-right corner,
  which the status word and mark now occupy. Its geometry and every text capacity live in
  `nodeChrome.ts` as pure functions, with tests asserting that no row or control intersects
  another, so an overlap cannot silently return when a font size or node dimension changes.
- **Zoom is proportional, not per-event.** The first implementation applied a fixed 1.12x
  per wheel event, which is fine for a mouse and violent on a trackpad, where one gesture
  fires dozens of events. It now exponentiates the real pixel delta (normalizing line and
  page scroll modes), caps any single event at 8%, and treats a pinch — which arrives as
  ctrl+wheel — as a deliberate gesture that responds faster. The maths lives in `zoom.ts`
  as a pure function so the feel is unit-tested: 20 trackpad ticks must stay under 1.15x,
  and scrolling back must land exactly where it started.
- **Fit never shrinks past readability.** It clamps at 0.55 and anchors top-left when the
  graph is larger than the viewport, rather than scaling an arbitrarily large tree down to
  an unreadable smudge.
- **Nothing an agent said or a tool returned is truncated.** Text, thinking and tool
  output all reach the modal whole, with their newlines intact. A single `Bash` result can
  be hundreds of KB, so the cost is paid by *not rendering* rather than by cutting: each
  panel fills its `<pre>` the first time it is opened, so a closed panel costs nothing but
  its one-line header, and the host re-posts an open node's detail only when that node's
  content has actually changed (`detailRevision` in `panel.ts`) instead of on every poll.
  Only the one-line headers are clipped — node labels and the per-tool summary, where a
  single line is the whole point.
- **The conversation is open, the machinery is folded away.** Your prompts, the agent's
  prose and its thinking are all expanded on arrival, so a node reads as a transcript
  rather than a list of things to click. Tool arguments and output stay collapsed, as does
  injected context. A default-open panel longer than 20 lines or 1600 characters
  (`preview.ts`) shows that much with a **Show more** button carrying the exact count of
  what is held back — a reversible fold, never a cut, and the header above it always states
  the true size. Which panels the reader opened and which they expanded both survive the
  live re-render, keyed by event index and panel label.
- **Who said it is on the record.** A text event carries a `role`: your prompt renders as
  **you** in a tinted block with a full outline, the agent's prose as **said**, and a line
  the harness injected (`isMeta` — skill preambles, local-command caveats, image markers)
  as **context**, expanded by neither default nor accident. Before this, every one of them
  read "said". Two traps live here: a prompt's `content` is frequently a bare **string**
  rather than a block list, and `blocksOf` returning `[]` for that form meant most prompts
  never reached the view at all; and `isMeta` text is not something the user typed, so
  labelling it "you" would put words in their mouth.
- **A status bar entry** (`$(type-hierarchy) Agents`) opens the tab, or focuses it when it
  is already open. Priority is **110**, not an arbitrary number: status bar priority puts
  higher values further left on *both* sides, and claude-usage occupies 50–101 at its
  default (new-chat `priority + 1`, meters `priority - index`, freshness 50). Anything
  inside that span interleaves with its meters instead of sitting beside them.
- **Two levels of scope above the graph**: a repo switcher (all 25 project dirs, sorted by
  recent activity, live counts shown) and, under it, worktree tabs for the selected repo.
  The current workspace's repo is preselected but never limits what is reachable. A session
  counts for the repo it works in (§4).
- Theme-aware via `var(--vscode-*)` tokens throughout, including the SVG strokes and
  fills. The one literal is the `#d18616` fallback behind `--vscode-charts-orange`. Tints
  and status text are `color-mix()` of two theme tokens, so they follow the theme too. The
  `vscode-high-contrast` and `vscode-high-contrast-light` body classes drop the tints and
  draw cards with `--vscode-contrastBorder`.
- **The canvas is reconciled by id, never rebuilt, because a rebuild restarts every
  animation on every poll.** `renderGraph` used to call `replaceChildren()` on each state
  push, so nothing could move smoothly and a spinning ring would snap back to its start
  every 2s. Now cards, edges and tethers live in maps keyed by node id, `from>to` and parent
  id. `graphView.ts` turns a layout into plain view records with no DOM, and the webview
  writes only the fields whose record changed (`changedKeys`). A heartbeat that changes
  nothing therefore writes nothing. Two rules keep the ring's `CSSAnimation` alive, and a
  headless Chrome probe confirmed the same animation object across heartbeats and a
  re-layout:
  - **A persisting element is never re-appended.** Moving a node in the DOM removes and
    re-inserts it, which restarts its animations. Layers are fixed (tethers, edges, cards)
    and only new elements are inserted.
  - **The arc's `animation-delay` is written only on a status change**, as
    `-(performance.now() % period)`, so every ring of one status turns in phase and a ring
    that reappears joins the others instead of starting from zero.

  Each card has an outer group whose CSS `transform` carries its position and transitions
  over 520ms. An inner group carries the enter animation, because a keyframe on the outer
  transform would override the position. A new card starts at its nearest ancestor's old
  position and slides out. A removed card slides back into its nearest surviving ancestor
  while fading, then is removed on a timer, since `transitionend` never fires under reduced
  motion. A removed id that comes back before the timer is revived rather than duplicated.
  Edges morph through the CSS `d` property: every edge is `M … C …`, so the command shapes
  always match and Chromium interpolates them. A first paint, a scope change, reduced motion,
  or more than `SNAP_THRESHOLD` (60) cards entering or leaving snap with transitions off.

  Clicks are delegated, one listener on the card layer that looks the card up at click
  time. Per-card closures read `expanded` from the render that created them, which was safe
  only while every render rebuilt every card.

  The camera moves by `style.transform` on `#viewport`. `Fit`, expand framing, the zoom
  buttons and the live card's fly-to add a `glide` class (650ms) only when the target
  differs from the current view. That matters because the heartbeat re-runs `fitToView`
  every 2s while the view is unadjusted, and a class left on would make the next drag lag.
  A mousedown or wheel during a glide first reads the computed matrix back into the view,
  so a drag starts from where the camera visibly is. The dot grid is the canvas's CSS
  background, moved in step with the viewport and glided with the same timing.
- **The header and the canvas corners carry the live state.** The header pill reads
  `Working · 7s ago` or `Watching · 3m ago`, timed from the newest `activityMs` on the
  canvas and ticked every second. A card floating top right follows the `live` node with
  the newest `activityMs`, and the deepest one on a tie. It shows that node's session, its
  title, its latest tool call in monospace (`PositionedNode.tool`) and how long it has run,
  timed from its first event (`startedMs`). Clicking it flies the camera to the card, which
  flashes its border once. Zoom and `Fit` float top left, and key hints for click, drag
  and scroll float bottom left. `graphLayout.ts` computes `tool`, `startedMs`, `activityMs`
  and `finishedChildren`, so the store and protocol needed no new field.

### Agent status, derived

Every node's status comes from its **own transcript's mtime** first, and only then from
whatever the parent or the manifest says:

- `live` — the transcript was written within `liveWindowSeconds`. It is working *now*.
  Bounded in **both** directions: an unbounded `now - mtime <= window` makes any future
  timestamp pass every positive window, so one backward NTP step would pin thousands of
  transcripts green at once. Modest skew is tolerated, a 2035 stamp is not.
- `running` — not writing, but launched and not yet returned. Quiet, not finished: an
  agent waiting on a long `Bash` call, or one still queued. An agent blocked on a tool
  writes nothing while it waits, so mtime alone calls it finished after 60s — which is
  wrong in the one case the user most wants to see. Its **own transcript** says otherwise:
  a `tool_use` with no matching `tool_result` as the last event means it is still waiting
  on that call. That is better evidence than the parent's `tool_result`, which for a
  background agent lands 16ms after launch and says nothing about the work.

  The rule is precise on real data: of 120 transcripts scanned, **2** end on an unanswered
  call — one of them a review agent 7 minutes into a `Bash`, which the old rule showed as
  a grey `✓`. Nothing old is resurrected, because a finished agent's last event is its
  result, not its call. An interrupt breaks the pattern too: the result arrives with
  `is_error`, or a user message follows, and either ends the wait.

  What it cannot distinguish is an agent killed *during* a tool call — that leaves the same
  shape. Rather than guess, the node says what it is waiting on and for how long
  (`waiting on Bash · 4m`, in blue), so a 4-minute wait and a 3-week one are told apart by
  the reader rather than by a threshold invented here.
- `done` / `error` — terminal.

Deriving an agent's liveness from the parent instead was wrong, and measurably so. A
background `Agent` call's `tool_result` is the *launch acknowledgement*, not the outcome —
measured on this session's own transcript, every one of six landed **12–16 ms** after the
`tool_use`:

```
'Review focus and zoom math'   launched 21:05:46.630Z  result 21:05:46.646Z
'Review deleted-work filter'   launched 21:06:11.610Z  result 21:06:11.618Z
```

So `running = no tool_result yet` marked every background agent `done` within milliseconds
while it worked for another eight minutes. They flashed blue and went grey. The mtime is
the only signal on disk that tracks what an agent is actually doing, which is why it now
comes first. A workflow manifest's `state` still overrides — except that it cannot
downgrade a `live` node to `running`, since the transcript is the more recent evidence.

**Activity propagates up the tree, and the edges carry it.** A node whose own transcript is
quiet but which has a working descendant is not done — it is waiting on that descendant,
and a `DONE` on it is a lie about the subtree beneath. `propagateActivity` therefore
raises a node to the strongest activity anywhere under it (`live` beats `running`), and
each `PositionedEdge` records the status of the node it points *at*, so the whole path from
a working leaf to its session root draws amber, flowing where it is `live`, and the rest
of the tree stays grey.

Two things it deliberately does not do: `error` never propagates (one failed verify in
ninety does not make the run failed), and an errored node is never painted over by live
descendants — but it still *reports* their activity upward, so the path above it stays
amber rather than breaking at the failure. That report is kept on the node as `activity`,
separate from the status it displays, and the **edge** is drawn from `activity`, not from
the target's own status. Drawn from the status instead, the chain renders amber → grey →
red → amber around a failed node, which is exactly the broken path the feature exists to
avoid.

**A finished run must not keep claiming agents are running**, which propagation made
urgent: a stale `running` that used to sit quietly on one workflow node now travels to the
session root and lights a month-dead session as active. Two sources of that claim, both
real on this machine:

- A **killed** run strands its in-flight agents at `progress`/`start`, and `statusFromState`
  maps both to `running` — so the old `running > 0 ? 'running' : killed ? 'error'` ordering
  made the `killed` branch unreachable for precisely the runs that were killed mid-flight.
  All three killed manifests here have stranded agents; a `failed` manifest was not handled
  at all and rendered as a green ✓.
- A **completed** run can still hold an agent with a journal `started` and no `result`,
  which reads as running forever.

A manifest can also be **unreadable for a silly reason**. One on this machine is two
complete JSON documents concatenated — the harness rewrote it without truncating — so
`JSON.parse` threw, the run lost its labels, phases and states, and fell back to a journal
whose `started` lines have no matching `result`. That is a `running` claim nothing can ever
retire, and propagation carried it to the root of a session dead for 27.7 days.
`firstJsonValue` now takes the first complete object when a straight parse fails, matching
braces outside strings and giving up rather than guessing at a truncated file. That session
reads `done` again.

So a manifest's terminal status now settles its agents before anything else is derived
from them: `killed`/`failed` → `error`, `completed` → `done`. Order matters — this has to
happen *before* `groupIntoPhases`, or the phase nodes are built from the statuses being
corrected. A run with no manifest still falls back to the journal. Measured on the
27-day-dead session that exposed this: root `running` → **`done`**, with its killed run
correctly red and the other two runs grey.

One more count was out of step with `live`: `groupIntoPhases` filtered on `'running'`
alone, so a phase holding one failed member flipped to `error` exactly when its other
members started writing, and `propagateActivity` could not repair it because of the
`error` guard. Mixed error/active phases are the normal shape for `review-code` — one real
`Verify` phase holds 61 done and 49 errored agents.

No polling of agent processes, no PID tracking — purely derived from the files.
### Never truncate content to protect the webview

`tools/agent-watch/` shows what an agent said, thought and got back from a tool, so cutting any of it defeats the tool — and the cut is invisible, because a clipped string looks like a short one. The cost of a hundred-KB `Bash` result is paid by **not rendering** instead: a detail panel fills its `<pre>` on first open, so a collapsed panel costs only its one-line header, and `detailRevision` in `panel.ts` re-posts an open node's detail only when its content changed rather than on every 2s poll. Clipping is for one-line headers alone — node labels and the per-tool summary — and `clip()` flattens whitespace, so it must never touch a body destined for a `<pre>`: that strips every newline and the panel then reports `N chars` where it should say `N lines`. Long prose is **folded, not cut** — `preview.ts` holds back everything past 20 lines or 1600 chars behind a `Show more` button that names the exact remainder, and the fold survives the live re-render keyed by event index plus panel label. A transcript's user `content` is often a bare **string** instead of a block list, so `blocksOf` must synthesize a text block for it or most prompts never render at all (614 such lines across 40 local transcripts); and a text event needs a `role`, because an `isMeta` line is harness-injected skill text or an image marker, not something the user typed.


---

## 6. Architecture

```
src/
  extension.ts        activate, command registration, panel lifecycle
  workspace.ts        workspace folder → main checkout → slug → project dir
  worktrees.ts        git worktree list, cwd → worktree bucket (prefix match)
  codex.ts            Codex review runs → manifest + transcript lines (see §2)
  discovery.ts        enumerate sessions + subagents, de-dup symlinked dirs by inode
  placement.ts        session → the repo it works in (see §4)
  tail.ts             incremental JSONL reader (byte offset, partial-line carry)
  watch.ts            fs.watch + stat-poll fallback, debounced
  model.ts            transcript lines → Session / Agent / Event tree
  summarize.ts        per-tool one-line summaries (clipped; content never is)
  retention.ts        sweep planning + execution (see §7)
  panel.ts            webview host, postMessage protocol
  webview/
    graph.ts          d3-hierarchy layout → SVG nodes and edges
    modal.ts          per-agent event stream detail
    styles.css        var(--vscode-*) tokens only
  testing/
    vscodeStub.ts     the vscode surface activate() touches
```

Matching `tools/claude-usage/`: esbuild bundle to `dist/extension.js`, vitest, `tsc
--noEmit` typecheck. One runtime dependency — `d3-hierarchy` — bundled by esbuild, chosen
because it is pure math with no DOM coupling, which keeps the layout unit-testable and the
rendering ours.

### Tailing

Read forward from a stored byte offset per file; never re-read a file from the start.
Keep a partial-line buffer, since a write can land mid-line. A file whose size *shrinks*
was rewritten — reset the offset and reparse. On first open, seek backward for the last N
messages rather than parsing a 1.5 MB transcript in full.

### Watching

`fs.watch` on each target plus a **`stat` poll every 2s** (`agentWatch.pollSeconds`). Per
the repo rule, the poll is the guarantee and `fs.watch` is the optimization that is
allowed to do nothing — `make install` runs the test suite, so a test asserting inotify
delivered an event turns an install into a hard failure on a box where watches are
unavailable. The suite asserts the poll keeps the view current with the watch factory
stubbed to throw `ENOSPC`.

Two signature rules, both learned from failures rather than guessed:

- **Files** are `mtime:size`. **Directories** are `count:hash(sorted names)` — *not*
  mtime. Directory mtime is millisecond-truncated, so a file created in the same
  millisecond as the baseline reads as unchanged; that surfaced as a test failing 2 runs
  in 5 before the signature changed.
- **Every agent transcript is watched individually**, not just the directory holding it.
  A directory signature only moves when entries are added, removed or renamed, so an agent
  appending to its existing transcript — the main thing to watch during a swarm — would
  otherwise be invisible.

A native event is **not** trusted on its own: its listener re-runs the signature check and
calls back only if something really moved. On macOS `fs.watch` fires on a directory merely
being read, so the reload's own `readdir` calls made the watcher re-trigger itself — into a
300 ms debounce that resets on every call, which can starve indefinitely under a burst.
That is why refreshes looked erratic: they were driven by a feedback loop rather than by
the data. Treating the native event as a *hint to check* rather than as the change itself
makes `fs.watch` a true accelerator, which is what the repo rule says it has to be.

Cost is not a concern: a real 96-agent run yields 98 targets and one full poll measures
**0.5 ms**, a 0.027% duty cycle at the 2s interval.

### A file-change watcher cannot carry time-derived state

Watching files answers "has anything been written?". Two things the UI shows are not
answers to that question:

- **Liveness is a function of the clock.** A session is live while its transcript's mtime
  is under `liveWindowSeconds` old, so a session that *stops* being written has to change
  colour with nothing happening on disk. Under change-driven refresh alone it never did —
  it stayed green until some unrelated event forced a reload, which is exactly the "I have
  to click around between repo tabs" symptom.
- **Deleted branches and worktrees live in git, not in the transcripts.** Nothing under
  `~/.claude/projects` moves when a branch is deleted, so no watcher can notice.

So the panel runs its own heartbeat: a reload every `pollSeconds` while the tab is visible,
calling `reload()` directly rather than through the debounce, so an event storm can never
starve it. A full reload — rescan, reload the selected repo, relayout — measured **7 ms
warm** when this was written. With 449 sessions from the last week it measures about **80
ms**, a 4% duty cycle, and the first one over a second. `GitFacts` keeps that honest:
branch and worktree lists expire after 15s, so a deleted branch leaves the UI within 15s,
while whether a path is a git repo, and which one, is cached for 5 minutes, since it
effectively never changes. The this-window filter's repo lookup sits on the same 5-minute
TTL and only runs for paths outside the open folder.

### The store never shows an empty world mid-reload

`loadSelected()` used to clear `groups` and `nodesById` at the top and repopulate at the
bottom, so for the length of a reload — 11-13 ms warm, 85 ms cold, every 2 s — the store
answered as if nothing existed. Two things fall through that window: a `toggleNode` finds
no node, returns `false` and drops the click with no feedback; and any `postState` landing
in the gap posts an empty graph, so the canvas wipes and prints "No sessions in the last 7
days for this repo." It builds into locals and assigns at the end instead. Pre-existing,
but auto-expansion made it bite more often by putting many more clickable badges on screen.

### Polling only runs when someone is looking

Three guarantees, each covered by a test:

- **Nothing polls with the tab closed.** The watcher belongs to the panel; `onDidDispose`
  clears the interval and closes every native handle.
- **Nothing polls while the tab is hidden.** `retainContextWhenHidden` keeps the webview
  alive behind another tab, which would otherwise mean polling forever in the background.
  `onDidChangeViewState` stops the watcher when the panel goes invisible and restarts it —
  with one immediate refresh, so the view is never stale on return — when it comes back.
  Signatures survive the pause, so a change made while hidden is caught on resume rather
  than missed.
- **Timers cannot stack.** `start()` is a no-op while a timer exists, `startHeartbeat()`
  is a no-op while the heartbeat exists, and `show()` reveals the existing panel instead of
  constructing a second one, so repeated opens converge on a single watcher and a single
  heartbeat. Both stop on hide and on dispose.

### Performance

- Never load `subagents/` trees eagerly; a session's subagents are read when its node
  is expanded, or when it is live.
- Cap retained events per agent in memory (~2000, oldest dropped) with a "load earlier"
  control.
- Default to sessions touched in the last 7 days, with a control to widen.
- One extension host does the file I/O; the webview only receives deltas. Opening the
  tab in several windows means several tailers — acceptable, since each window scopes to
  its own workspace, unlike the shared-endpoint problem claude-usage had.

---

## 7. Retention — resolved, no code needed

`cleanupPeriodDays` is a real Claude Code setting — *"Number of days to retain chat
transcripts before automatic cleanup (default: 30)."* All three Demeter profiles had it
pinned to **3650** (ten years), which was not deliberate. It is now **30**.

### The sweep covers `subagents/` too

An earlier draft of this section proposed a two-tier policy keeping subagent transcripts
for a different period than session transcripts. **That was overcomplicated and is
dropped.** There is no reason to want a different retention period for the two; the only
real question was whether the built-in sweep reaches `subagents/` at all, or whether it
deletes a session's root transcript and strands its subagent tree forever.

It reaches them. The evidence is a natural experiment in the existing data:

- `cleanupPeriodDays: 3650` landed in Demeter on **2026-09-02**. Before that date the
  30-day default was active.
- The oldest surviving transcript anywhere is **2026-07-28** — the record starts abruptly,
  exactly as it would if a 30-day sweep had been running and then stopped.
- A root-only sweep would therefore have left a large population of orphaned `subagents/`
  directories dated July and August, their roots deleted out from under them.
- Actual count: **86 of 87 subagents dirs still have their root transcript** (34 with roots
  older than 2026-09-02), and the single orphan is dated **2026-09-19** — after the sweep
  stopped, so it cannot be sweep debris.

Zero orphans from the window where the sweep provably ran. The sweep removes the session
directory along with the root transcript.

This is inference from absence rather than direct observation of the code — static
analysis of the 2.1.304 binary surfaced only the settings schema, and a sandboxed probe
via `CLAUDE_CONFIG_DIR` aborted at `Not logged in` because credentials live in the macOS
keychain and do not follow the config dir. But the natural experiment is strong, and the
cost of being wrong is visible: re-run the §2 `stat` measurement in a month, and if
`subagents/` has not fallen, revisit.

### What agent-watch does

Nothing. No sweep, no delete path, no trash handling, none of the symlink hazards that
came with it. The graph carries a passive footprint line — total size and the age of the
oldest transcript — so the number stays visible without the extension ever deleting
anything. Expected steady state at 30 days is roughly 450 MB rather than 1,056 MB.

---

## 8. Repo and install integration

- Lives at `tools/agent-watch/`, profile-independent, symlinked into `~/.claude/tools/`
  by installer step 12 like the other tools.
- `Makefile` with `setup` / `build` / `test` / `typecheck` / `check` / `link` / `package` /
  `install`, copied from `tools/claude-usage/Makefile`, including the `CODE ?=` resolution
  so `make install` works over Remote-SSH. Installer step 13 then offers the build.
- Publisher `dylanlarrabee`, id `dylanlarrabee.agent-watch`. `vscode/sync-extensions.sh`
  already excludes ids published from `tools/*/package.json`, so it stays out of
  `vscode/extensions.txt` automatically.
- `tsconfig.json` sets `"rootDir": "src"` explicitly beside `outDir` — TS 6 (what the
  editor's bundled tsserver uses) requires it, and without it the Problems tab shows a
  diagnostic that `npm run typecheck` never reproduces.
- `src/testing/vscodeStub.ts` must cover the entire `vscode` surface `activate()` touches,
  and `activate()` must `.catch()` its background promises. A missing stub property throws
  inside fire-and-forget work and surfaces as a vitest *unhandled error*: every test passes,
  the process exits non-zero, and `make install` fails with nothing obviously wrong.
- Nothing runnable ships in git — `node_modules/`, `dist/`, `*.vsix` ignored by the tool's
  own nested `.gitignore`.
- No agent-written code comments, per `.claude/CLAUDE.md`.

---

## 9. Milestones

**M1 — read-only snapshot.** Global discovery scan, enumerate sessions and
subagents, build the tree, render it as a static graph in a webview. No watching. Proves
the data model, the worktree grouping, and the layout under a real 27-node fan-out.

**M2 — live.** Incremental tailing, stat-poll + `fs.watch`, delta messages to the webview,
status glyphs, auto-expand of live nodes.

**M3 — legible.** Node detail modals, per-tool summaries, truncation with expand, worktree
tabs with badges, pan/zoom and fit-to-view, wide-fan-out grouping, theme tokens.

**M4 — fit and finish.** Done, minus two items that turned out to need nothing:

- The modal now **follows the tail**. An open node's detail is re-pushed on every refresh,
  the body sticks to the bottom as events arrive, scrolling up unsticks it, and a
  `↓ Jump to latest` pill re-sticks. Open `<details>` panels and scroll position survive a
  refresh, so expanding an output does not get undone two seconds later.
- Panel restore via `registerWebviewPanelSerializer`, scope-aware empty states.
- **No retention sweep** — §7 resolved that to a settings change, already made.
- **No installer change.** Step 10 is generic: `tool_has_install_target` looks for a
  Makefile `install:` rule and `run_tool_install` uses `mise exec` when a `.mise.toml` is
  present. agent-watch has both, so it is picked up with no edit to `install.sh`.

Not done: "copy agent prompt" or "reveal transcript" actions. A `Reveal transcript` button
was built and then removed — nobody opens a raw JSONL from here, and keeping it meant
carrying a node-id-to-file map through the loader, store and protocol for one unused
button.

M1–M2 is the point at which it is worth using daily; M3 is the point at which it beats
`wfwatch` outright.

---

## 10. Open questions

1. **Does `wfwatch` stay?** It costs nothing to keep, and it works over plain SSH where
   the extension does not. Recommendation: keep it, stop advertising it in the skills once
   M3 lands.
2. **Should the skills print a clickable `agent-watch` link** next to the run ID, the way
   they print the `wfwatch` command today? Cheap, and it closes the loop between launching
   a swarm and watching it. Needs a URI handler.
3. **Is a sidebar tree view wanted in addition to the editor tab?** The editor tab is what
   was asked for and is the better surface for this much content. A sidebar view is a
   plausible M5 for at-a-glance liveness without giving up an editor column.
4. **Retention — resolved enough to defer.** The 3650 was accidental. Fix the number,
   measure whether the built-in sweep covers `subagents/` (§7), and only then decide
   whether agent-watch keeps its own sweep. Gates M4 only.
5. **Multi-root workspaces** are now a non-issue: discovery is global (§4), so several
   folders simply mean several repos already present in the switcher, with the first
   folder's repo preselected.
6. **~~The fan-out is flat~~ — RESOLVED in M3, and it needed no skill change.** The plan
   was to have the workflow-authoring skills emit stage markers. They already do:
   `review-code`, `review-kludge` and `changes-description` all declare `meta.phases` and
   pass `phase:` + `label:` on every `agent()` call, identically across all three profiles,
   and the harness persists both into the run manifest. The gap was purely that
   agent-watch was not reading it. The 96-agent run now bands into Review (6) and
   Verify (90), and with wide layers collapsed it lays out at 988x1162px instead of
   988x5936px — 23 nodes instead of 100.
7. **~~Modals render everything inline~~ — RESOLVED in M3.** Arguments and output are
   behind `<details>` toggles labelled with their size, collapsed by default.
8. **~~Prose was buried behind a toggle~~ — RESOLVED.** An agent's own text is the one
   thing worth reading without a click, so `said` panels open by default while arguments
   and tool output stay collapsed.
9. **~~Empty thinking blocks read as a bug~~ — RESOLVED.** `0 chars withheld by the API`
   told the user nothing and looked broken. They now render as `thought · not recorded`.
   The underlying fix is opt-in: `vscode/claude-wrapper.sh` launches Claude Code with
   `--thinking-display summarized` so the field is populated at the source (see the
   repo README). Verified end to end through the wrapper: 270 characters of real summary
   persisted to the transcript.
10. **~~The modal was a dead snapshot~~ — RESOLVED in M4.** It did not update as new
   events landed, and reading the newest entry meant scrolling the whole history. The
   panel now re-pushes the open node's detail on every refresh and the view tails the
   bottom by default; scrolling up unsticks it and raises a `↓ Jump to latest` pill. The
   subtlety worth keeping: a naive re-render would collapse every open `<details>` and
   reset scroll on each 2s tick, so the renderer records which panels are open and
   restores both.
