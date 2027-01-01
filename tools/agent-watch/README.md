# agent-watch

A VS Code extension that shows, as a node-and-edge graph, what every Claude Code session
on this machine is doing — including the subagents each one spawns, whether through the
`Agent` tool or a `Workflow` swarm.

It reads the JSONL transcripts Claude Code already writes under `~/.claude/projects`, and
the records `review-code` writes under `~/.claude/review-runs` when Codex does the review.
Nothing is launched, steered, or deleted; the extension is strictly a reader.

See [DESIGN.md](DESIGN.md) for why it works the way it does — the data on disk, the
worktree scoping rules, and what is deliberately out of scope.

## Status

**M1–M3.** Global discovery, session and subagent enumeration, the graph, **live
updating** (transcripts are tailed incrementally as agents work), **phase banding** of
workflow runs, collapsing of wide layers, pan/zoom, and a node detail modal that reads as
a conversation — your prompts, the agent's prose and its thinking open, tool arguments and
output collapsed until asked for. `Agent Watch: Refresh` forces a
rescan.

**M4.** The detail modal follows live output and the tab survives a window reload.

## Use

- **`$(type-hierarchy) Agents` in the status bar** — opens the graph, or focuses the tab
  if it is already open.
- `Agent Watch: Open` — the same thing from the command palette.
- `Agent Watch: Refresh` — forces a rescan.

The view refreshes every `pollSeconds` while the tab is visible, whether or not anything
was written. That matters for the two things a file watcher cannot see: a session going
**stale** (liveness is a function of the clock, so a session that stops being written has
to change colour with nothing happening on disk) and a **branch or worktree you deleted**
(nothing under `~/.claude/projects` moves when you delete one — it leaves the view within
15s, when the cached git answer expires). A refresh measures about 80ms on a machine with
449 sessions from the last week, a 4% duty cycle. The first one takes over a second, because it
asks git about each folder in use.

Polling runs **only while the tab is visible**. Closing it, or switching to another tab,
stops both the watcher and the heartbeat; returning restarts them with an immediate
refresh. Opening Agent Watch repeatedly reveals the one tab rather than stacking panels or
timers.

Node detail **follows the tail**: new events append as they land and the view stays at the
bottom. Scroll up and it unsticks, with a `↓ Jump to latest` pill to re-follow. Panels you
expanded stay expanded across refreshes.

**The modal reads top to bottom as a conversation.** Your prompt (**you**, in a tinted, outlined
block), the agent's reply (**said**) and its thinking (**thought**) all arrive
expanded; tool arguments, tool output and harness-injected **context** arrive folded. None
of it is ever truncated — a long open panel shows its first 20 lines with a **Show more**
button naming exactly how much is held back, and the header above it always reports the
real size.

A node's second line always reports its own **event count**, since the children action already
reports how many children it has; only a node with no events of its own (a workflow or a
phase band) shows a child count instead, and an advisor child shows its call count.

A node's top line is a small monospace kicker naming its kind, **the model it runs on and
its reasoning effort** — `AGENT · FABLE 5.2 · HIGH`. Both come from the newest assistant turn in that agent's own transcript,
so a subagent shows the model it was really given, not the one its parent runs. The effort
half is left out where the transcript does not record one (Haiku 4.5 agents, and sessions
older than Claude Code 2.1.276), and the kicker names only the kind on a node with no transcript of its
own — a workflow or a phase band — and on an agent that has not answered yet.

**A Codex review sits under the session that started it**, as a `review-code · codex`
workflow with the same Review and Verify bands a Claude review has. Each reviewer names the
OpenAI model it runs on and its effort, such as `AGENT · GPT-6.2-SOL · HIGH`. If Codex moves a
reviewer to another model, the node shows the new one, and its events say so. Open a reviewer for
its prompt, its reasoning summaries where Codex prints them, and its commands with their output.
Codex prints a command when it starts and when it ends, and nothing in between. A review whose
process died reads `FAILED`, and so does one that is incomplete. When `/workflow-resume` continues
it, it moves to the session that did so, with the reviewers it kept already done. A review from
before this was added has no record, and is not shown.

**A node that consulted the advisor tool gets one `advisor` child**, covering every call
it made. The child's second line counts the calls and the advisor's tokens in and out, and
its kicker names the advisor model. Open it for one entry per consultation, with the time,
the tokens and the advice. Advice from an advisor that encrypts it shows as encrypted,
followed by the agent's own restatement: the whole description of a later `Bash` call that
runs `true` and starts `Advisor said:`. Without one, it is the paragraph that starts `Advisor said:` at the
start of any line of a later text block, and the paragraph after it when the label stands
alone on its line. When the agent wrote none, the entry says so and
shows the agent's summarized thinking from right after the advice instead. The
child runs while a call in a live transcript has no result yet, and fails when the last
call returned an error. It never changes its parent's status.

**Status comes from each node's own transcript**, not from its parent. The status word and mark sit
in each card's top-right corner. Amber `WORKING`, with an arc circling the mark, means the
transcript was written within the last `liveWindowSeconds` — it is working right now. Blue
`WAITING`, with a slower arc, means launched and not yet returned but currently quiet — and an agent blocked on a
tool is detected from its own transcript, not guessed: a `tool_use` with no matching
`tool_result` as the last event means it is still waiting. The node then says what it is
waiting on and for how long (`waiting on Bash · 4m`), so a long command and a dead session
are told apart by reading rather than by a timeout. A green `DONE` with a check means finished. A background agent's `tool_result` arrives within
milliseconds of launch, so judging it by the parent marked it done while it still had
minutes of work left.

**The whole path from a working agent to its session is amber**, edges included, and a
working edge flows. A node with a working descendant is shown as working, because a `DONE`
on it would be a lie
about the subtree underneath. A failure keeps its own status — `error` is never painted over, and
never propagates upward either. A failed node reads red `FAILED` with an exclamation mark.

**Nothing on the canvas jumps.** Cards persist between refreshes and glide to new positions,
new children slide out of their parent, removed ones fade back into it, and edges reshape
in step. The arc on a working card never restarts when the panel polls. A card that finishes
pops its check once. `Fit`, framing after an expand and flying to an agent all move the
camera smoothly, and a drag or a scroll takes over from a move in progress. A first paint, a
scope change and a change of more than 60 cards snap instead. Every animation stops under
the system's reduced-motion setting, and a working card then keeps a still arc.

**The header pill says whether anything is working** (`Working · 7s ago`), measured from the
newest transcript write on the canvas. **A floating card at the top right follows the
working agent that wrote most recently**: its session, its title, its current tool and how
long it has run. Click it to fly to that agent. Zoom and `Fit` float at the canvas's top
left, and the bottom left lists what click, drag and scroll do.

**A node expands itself the first time it gains children**, so agents appearing under a
node you are watching show up without a click. Only the first time: more children arriving
later leave the expansion alone, and a branch you collapsed by hand stays collapsed. A tree
that already had children when you opened the panel does not spring open either — unless
something in it is **live**, which is the one case you opened the panel for.

**The graph opens collapsed and you expand into it.** By default you see each session and
one level below it — typically a handful of nodes. A card with children carries a
`SHOW CHILDREN · 90` action and a bar showing what share of them have finished. Click the
action to open that branch; it then reads `HIDE CHILDREN` and shuts it again. Nothing
expands itself.

A workflow run bands into its declared phases, so opening a 96-agent `review-code` run
gives Review (6) and Verify (90) rather than 96 siblings.

Expanding frames what you just opened, rather than refitting the whole tree — the point of
clicking `SHOW CHILDREN` is the children, and a refit answers by zooming out until they are too
small to read. The revealed row is centred and scaled to its full height, and never allowed
to occupy less than a **third of the viewport** — with a ceiling of however much a
**three-node row** gets, so a row of one or two shares that zoom instead of a single box
filling the screen. Anything already larger than a third is left at its natural size, and
nothing is ever magnified so far that it stops fitting across, so a short wide tree cannot
be blown off both edges.

Collapsing reframes the same way, on the row the node now sits in — its siblings, or every
session when it is a root — so you land on the level you stepped back out to. The one
asymmetry is what happens when a row will not fit at the minimum zoom: an expansion anchors
to the row's **top**, since the first child is where you start reading, while a collapse
keeps the **node you clicked** centred, so collapsing one agent inside a 90-sibling row
does not throw you to that row's start.

The status row carries two filters and two buttons, and the floating toolbar carries `Fit`. **this repo** hides sessions that ran outside the
git repo this window has open. Every worktree of that repo counts, including one that sits
beside the open folder rather than inside it. Where git cannot answer — a deleted folder, a
folder that is not a repo — the folder path decides instead. It is
**on when the tab opens**, since the work this window can actually resume is almost always
what you came for; switch it off to see every repo. A window with no folder open has
nothing to scope to, so the filter sits inert there and the full list shows regardless.
**active only** drops everything that is neither working nor waiting, so a repo with
nine finished sessions in it shows you the one that is working. **expand
all** opens every branch, and **collapse all** closes every branch down to one card per
session, working or not. **Fit** reframes the whole graph; it drops below the floor the
expand-framing uses, so a wide deep tree lands fully on screen instead of being clipped,
and stops at `0.15` rather than shrinking a 96-agent run to nothing.

**active only** keeps the path, not just the leaf: a session is kept because something
under it is working, which is the same rule that paints that path amber, so a live agent
nine levels down still arrives with its ancestors attached. A **failed or killed node
is hidden** like any other — it is not doing anything, and `error` is the one terminal
state that never ages out, so keeping them filled the filtered canvas with dead work.
Switch the filter off to read them. A `FAILED` node with something still running beneath it stays,
path and all, so the filter never buries live work under a crashed parent. The status line
reports how many nodes it hid, and if nothing in the branch you are on is working the
canvas says that rather than going blank. The children action follows the filter too: a node
whose 90 children have finished reads `SHOW CHILDREN · 2` while two of them are still going.

It starts **on**, and it used to start off. The argument against it was that a panel
opening onto an empty canvas on a quiet machine reads as a broken extension — which was
true of a canvas that just went blank, and is not true of this one: the empty state names
the filter that emptied it, the status line carries the count it hid, and the repo and
branch chips underneath keep showing their live counts, so a quiet machine says it is
quiet. What changed the balance is that a dozen retained sessions per repo means the
unfiltered view is almost entirely finished work, with the one thing you opened the panel
for somewhere inside it. Measured across 81 repos on one machine, 68 have something inside
the idle window to show.

A repo or branch chip with nothing to show is hidden rather than left to click into an
empty canvas, and if the one you are on becomes empty the selection moves to a repo that
still has something in it.

Drag to pan (without selecting the labels you drag over), scroll to zoom. Zoom tracks how far you actually scrolled
rather than stepping a fixed amount per wheel event, so a trackpad gesture nudges it
instead of flinging it; pinch responds faster than a scroll, and one huge delta can never
jump more than 8%. Tune it with `agentWatch.zoomSensitivity`, or set it to `0` to turn
wheel zoom off and use the `+`/`−` buttons. The view refits itself whenever the graph's
shape changes, so switching from a large run to a single session does not leave you panning
around an apparently blank canvas.

**Every session node carries an `↗` button** at the right end of its bottom row that opens
that chat, resuming it from its transcript through Claude Code's open command. That command
cannot report whether the session's tab is already open, so a second tab can appear. A chat opens only
in a window on the folder the session started in, because Claude Code files the transcript there
and attaches the chat to the folder the window has open. In any other window the button offers to
open that folder in a new window instead. That includes a session in another worktree of this
repo, which **this repo** shows, and a session that started outside this repo and moved into it.
A worktree inside the open folder also opens here when both share one transcript folder.

Each session node is named by the title on its Claude Code tab — the one the model wrote,
or the one you typed over it — not by its UUID.

Arriving at a tree opens the path down to whatever is **live** in it, however deep — a
transcript being written right now, not merely an agent that was launched and never
reported back, since that claim can outlive the work by weeks. A wide band of live agents
still stays collapsed rather than flooding the canvas, drawn amber with its `SHOW CHILDREN` action so you
can see where to click. A collapse you made by hand still wins, and
the expansion closes again when the work stops.

The top row picks a repo, the second row a branch within it. **Repos with something working
come first**, the ones whose chip carries a count, and each half is sorted by name. The repo
this window has open is marked with a dot, wherever it stands. The two rows are told apart by
more than position, because both wrap: each row carries a caption in a fixed left gutter,
they are separated by a hairline, and repo chips are square and bold against the branch
chips' pills. Wrapping stays inside its own block, so the caption on the left always says
which kind you are looking at. The repo for the current
workspace is preselected, but every repo on the machine is reachable — sessions that ran
elsewhere are visible without reopening VS Code. Click any node for its full event stream.

**A session is listed under the repo it works in, not the folder it started in.** Start one in
`~`, let it go into a repo and make a worktree, and it appears under that repo, on that
worktree's branch, with its agents. It stays there while it works in a folder outside git, such
as a scratch folder, and moves when it enters another repo. A session that has not entered a
repo yet is listed under its own folder, in a window that has exactly that folder open. So is one
that has written more than 4 MiB since it last worked in a repo, when you open the tab.

**A window opened on a folder of repos, such as `~`, opens on the one with work in it.** Such a
folder is no repo itself, so no chip gets the dot. While **active only** is on, the view moves to
another repo when nothing in the current one is working and another one is. It stays where it is
once you click a repo chip, until you close the tab, and while a node's detail is open. A
window opened on a repo never moves by itself.

**Branch chips are sorted by name**, with **main** first, so a branch keeps its place while
other branches come and go. **Opening the tab or switching repo selects the first branch that
is working.** When none is, it selects **main**, or the branch touched last if there is no
**main**. A branch you click stays selected until you switch repo, toggle **this repo** or
close the tab. One you did not click gives way, while **active only** is on, when nothing in
it is working and another branch is.

**Clicking a branch chip only switches the graph** to that branch. It used to move you to the
branch's chat tab as well, but Claude Code's open command gives no way to tell whether a chat's tab is already
open, so switching to an existing tab could not be made reliable. To open a chat, use the
`↗` button on its session node.

All sessions in the main checkout share one **main** chip, whichever branch the checkout
was on, together with any session that ran outside every known worktree.

**Work you have cleaned up stays hidden.** Deleting a branch or removing a worktree is the
clearest signal there is that you are done with it, but its transcripts live on for
`cleanupPeriodDays` afterwards. So a session is listed only while the worktree it ran in is
still in `git worktree list` and the branch it ran on still exists. A folder is listed only
when it is inside a git repository or is the folder this window has open — which is what keeps
scratchpad and `/tmp` directories out of the repo row. The status line reports the count it hid, and
`agentWatch.hideDeletedWork` turns the whole filter off. Nothing is deleted: this is a
display filter, and git is the authority, so a repo git cannot answer for is left alone
rather than emptied.

**Work nobody has touched in a day is hidden too.** `recentDays` keeps a session loadable
for a week, which is the right window for going back to find something and the wrong one
for what the panel shows by default. `agentWatch.hideIdleHours` (24) hides a session with
no activity anywhere inside it for that long, and the status line reports the count.

Idleness is a question about the whole subtree, not about the session transcript: a session
is kept when **anything** under it was written inside the window, so a run whose own
transcript went quiet while its agents worked overnight stays. And a session inside the
window keeps its tree **entire** — every agent, however long ago it finished. That is the
point rather than an oversight: a session you are looking at again is one whose earlier
agents are the context you came back for, and hiding them would leave a live run looking
as though it had never done anything. Set the value to `0` to show everything `recentDays`
loads.

**In the default view this filter is mostly redundant, and that is fine.** Anything idle for
a day is `done`, which **active only** already hides, so with both on you usually see the
same canvas either way — what differs is the status line, which now says whether something
went because nothing in it was working or because nothing in it was recent.

Where it earns its place is the view you get when you switch **active only** off, which is
the deliberate "show me what finished" gesture. Without an idle window that view is a
week's work: 2,689 of 3,414 retained sessions on one machine are over a day old. With one,
it is yesterday, and `recentDays` is still there for when you want the week back.

Depth runs left to right and siblings stack vertically, because swarms are wide and
shallow: a real 96-agent run lays out 722px wide by 7664px tall, so breadth scrolls
instead of overflowing.

## Settings

| Setting | Default | Meaning |
|---|---|---|
| `agentWatch.projectsDir` | `""` | Override the projects directory. Empty resolves `CLAUDE_CONFIG_DIR`, then `~/.claude/projects`. Codex reviews are read from `review-runs` beside it. |
| `agentWatch.liveWindowSeconds` | `60` | A transcript written this recently counts as live. |
| `agentWatch.recentDays` | `7` | Only sessions touched this recently are listed. |
| `agentWatch.maxSessionsPerRepo` | `12` | Most recent sessions loaded per repo. |
| `agentWatch.pollSeconds` | `2` | How often watched transcripts are re-stat'd. This poll is the guarantee; native file watching is only an accelerator. |
| `agentWatch.zoomSensitivity` | `1` | Multiplier for scroll-wheel zoom. Lower is gentler; `0` disables it. |
| `agentWatch.initialDepth` | `1` | Levels below each session expanded on first render. `0` shows sessions alone. |
| `agentWatch.hideIdleHours` | `24` | Hide a session with no activity anywhere inside it for this many hours. A session inside the window shows its whole tree, however long ago an individual agent finished. `0` shows everything `recentDays` loads. The status line reports how many were hidden. |
| `agentWatch.hideDeletedWork` | `true` | Hide sessions whose git worktree or branch no longer exists, and folders outside any git repository, except one this window has open. The status line reports how many were hidden. |
| `agentWatch.statusBarPriority` | `110` | Higher numbers sit further left within the right-hand group. The default clears claude-usage, which spans 50–101 at its own default priority, so the two tools' items stay grouped rather than interleaved. |

## Thinking text

Thinking blocks are usually empty on disk — the API returns them that way, since
`thinking.display` defaults to `"omitted"`. Those render as `thought · not recorded`.

To populate them, launch Claude Code through `vscode/claude-wrapper.sh` (see the repo
README) — it adds `--thinking-display summarized` when the installed build supports it.
Summaries then persist to the transcript and render here with no change to this extension.

Launching Claude Code with `--thinking-display summarized` makes the API return a readable
summary, which then persists to the transcript and renders here with no change to this
extension. The raw chain of thought is never available on any model. That flag is
undocumented and its accepted values have changed between releases — see §3 of DESIGN.md.

## Develop

Requires node 22 (pinned in `.mise.toml`).

```sh
make setup      # npm install
make check      # typecheck + tests + build
make link       # symlink into ~/.vscode/extensions, then reload the window
make unlink     # remove the symlink
make install    # package a vsix and install it
```

Tests are pure and machine-independent on purpose: nothing in the suite reads the real
`~/.claude/projects`, so `make install` cannot fail because of what happens to be on disk.
