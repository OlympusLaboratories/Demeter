# `merge-queue`

One page per repository showing which pull requests are queued to merge, in order, with
each one's status and a link to itself. It is the visible half of `merge-claim.sh`: the
claim refs already carry the order, and before this nothing could read them but the run
that held the mutex.

```bash
~/.claude/tools/merge-queue/queue.py publish <owner>/<repo>
```

`queue.py rules` prints what it owns, the status ladder and the measured traps. This file
is the why.

| Subcommand | What it does |
| --- | --- |
| `render <slug>` | Write the page's HTML to a file and print the path. No network write. |
| `publish <slug>` | Render, then publish over the page the repository's README names. |
| `register <slug>…` | Create a page per slug and print `<slug> -> <url>`. |

Exit `3` means either that this machine's `merge_claim_label` is empty, so its forge
serializes merges itself, or that the repository has no page yet. Both are ordinary
answers. Exit `1` is a queue or forge that could not be read.

Exit **`4`** is a broken install: `skill-env.sh`, `publish-artifact.sh` or `pagekit.py`
missing, unreadable or unrunnable. It has a code of its own because `watch.sh` treats `3` as
"this machine has no artifact store", says so once and drops `--queue` for the rest of
the watch. A non-executable script answered at `3` therefore retired the page
permanently, and reported a forge with merge trains of its own as the reason. Every
code but `0` and `3` lands in the watcher's retry branch, which is what a broken
install wants.

## Why a page and not a chat message

A merge queue has three properties that a message in a session cannot carry. It is
**shared** — several runs are in it at once, and each one only ever sees its own place. It
**changes without the run doing anything** — the run ahead merges and everything behind it
moves up. And it **outlives the session** that joined it. A status the run prints is a
status that was true when that turn ended, and the reader has no way to tell how long ago
that was.

The page is the inverse of all three: one object per repository, written by whichever run
or watcher most recently saw it *change*, re-fetching itself every 60 seconds so a reader
with it open does not have to come back to the terminal at all.

## The page's identity lives in each repository's own README

A page url is not derivable. The store assigns the hash, and the host it is served from
differs per machine, so nothing can reconstruct a repository's url from its name.

That url is therefore recorded in the repository's own README, as one line:

```
**Merge queue:** <the url register printed>
```

The README rather than a file in this repository, because every repository but one is
private while every queue page is public. A registry tracked here would publish sixteen
private repository names beside sixteen live capability urls, in a repository anyone can
read. The README is the only place that every machine can read, that travels with the
repository, and that the world cannot see.

`register` is the only path that creates a page. `publish` reads the README and exits `3`
when it finds no line, rather than minting one — a transient `gh` failure must never be
able to produce a second page for a repository that already has one, because the store has
no delete and nothing would ever reconcile the two.

For the same reason a README carrying **more than one** `**Merge queue:**` line is refused
rather than resolved by taking the first. A line inside a fenced code block does not count.

And for the same reason `register` reads the README **first**. It refuses a repository
whose README already names a page, refuses a slug handed to it twice in one invocation,
and refuses when the README cannot be read at all — a repository with no README cannot
hold the url anyway, so an unprovable absence is not an absence. Nothing else in the
design guarded the one path that can actually produce a duplicate.

## The line is matched loosely, because the strict form had one irreversible failure

The marker used to demand the bare url as the last thing on the line. Four forms a person
writes without thinking — an autolink `<url>` that several editors produce on their own, a
`- ` list prefix, a markdown link, a trailing ` (public)` — therefore read as *no page*,
and the message said to run `register`. A formatting choice was being answered with the
one outcome the whole design exists to prevent.

So the line is parsed as a marker plus the first http(s) url on it, and all four forms
resolve to the same page. More than one marker **line** is still refused. Trailing
punctuation is stripped from the url itself, because `**Merge queue:** <url>.` at the end
of a sentence used to match and send `--update <hash>.`, a hash that is not an artifact.

## A line inside a fenced code block is not a marker

Demeter's own README shows the line's format in a fenced block beside its real line. Both
lines were counted, so every `publish` that read that README to find the page was refused
as a README with two markers. `watch.sh` passes `--page` and never reads the README, so
only the calls without `--page` failed.

The parser now drops fenced lines before it counts. Fences follow CommonMark: three or
more backticks or tildes, indented at most three spaces, with an info string on the opener
only. Only a bare run of the same character, at least as long as the opener, closes a
fence. An unclosed fence runs to the end of the file.

A README whose only marker is fenced therefore names no page, and `publish` exits `3`.
`register` does not take that answer. A fenced line that carries a url can be a real line
pasted into a fence, and registering over it would mint a second page that cannot be
deleted. So `register` refuses it and says to move the line out of the fence. A fenced
placeholder with no url does not block it.

## Every write is a whole snapshot, because the store has no compare-and-swap

`publish` never reads the previous page back. The store offers `--update <hash>` and
nothing else: no conditional write, no version. Concurrent writers are therefore
last-writer-wins, which is safe only because each write is the complete current state
rather than a delta.

**The residual:** a render that started earlier can land after a newer one, so the page can
go backwards until the next write. With a writer per poll that window is at most 60
seconds, and the page's own stamp shows which snapshot the reader is looking at. Nothing
here attempts to fix it; a lock around a page the point of which is to be written often
would cost more than the staleness it removes.

## Unchanged snapshots are not published

Every write is a round trip to the store, and `--queue` makes the watcher attempt one per
poll. So `publish` digests the snapshot it is about to send, compares it with the last one
this machine published to that page, and prints `unchanged: <url>` without touching the
network when they match.

The cache lives in `~/.claude/merge-queue/` and is keyed by the page **that was asked
for** — the url out of the README — rather than the one the publisher echoed back. Keying
it on the echoed url meant any canonicalisation by the store, a trailing slash or a
redirect target, made the comparison fail on every run, silently and permanently
retiring the one property that makes the 60-second watcher hook affordable.

It is written **only after a successful publish**, so a failed write is retried next poll
rather than being remembered as done. It is also per machine and holds no authority: a
cache miss costs one redundant publish, never a wrong page.

**What suppression costs:** the page's stamp is when the queue last *changed*, not when
anything last looked at it. A queue a watcher polls every minute can read "3h ago", and
that is correct. The footer says so, because a stamp a reader takes for a liveness signal
is worse than no stamp.

The page therefore carries no relative time of its own. Every stamp is written in UTC
with its epoch in a `data-at` or `data-age` attribute, and the page's script computes
"3h ago" in the reader's browser. An age written at render time made two renders of one
unchanged queue differ, so the digest above never matched; `render --at` pins the
instant for a test.

## The look comes from the shared page kit

`queue.py` draws no style of its own. Its colours, type, bar and refresh control come
from `pagekit.py`, the one design system every published page uses. The kit ships in
each profile's `.claude/scripts/`, which the installer links into `~/.claude/scripts/`,
and `queue.py` imports it from there. A machine that pulled without re-running the
installer has no `~/.claude/scripts/pagekit.py` link yet, so `queue.py` then looks
in the directory `~/.claude/scripts/publish-artifact.sh` resolves to through its
symlink: the profile's own `scripts/`, where the kit already is. Set
`PAGE_KIT_FALLBACK` to another directory to replace that second place, as the
tests do.

Set `PAGE_KIT` to a directory holding `pagekit.py` to use that copy and no other:
when it is set, neither `~/.claude/scripts` nor the fallback is tried. With no kit
in any place it tried, every command that renders exits `4` and names the places.
Re-run the installer to link the kit, then run the command again.

## Statuses come from the forge, and `merged` comes from its merge history

The queue refs say who is in line. They say nothing about whether a change request passed
its checks, picked up a blocking review, or conflicts with its base — so each entry's
status is read from the forge in one batched GraphQL call, one alias per queued number.

`merged` is the exception and matters most, because a merged change request has already
left the queue: its ref is gone, so there is nothing to ask about. The page therefore
carries a separately labelled **recently landed** section built from the repository's own
merge history, which needs no state of this tool's own. Five entries, newest first.

"Newest first" takes work, because `PullRequestOrderField` has no `MERGED_AT`. Ordering
on `UPDATED_AT` is last-*activity* order, so a request merged months ago that picks up a
comment displaced one merged an hour ago out of the five. And with no `baseRefName`
filter, a stacked request merged into another member's branch was listed under the default
branch's own heading — which this account's `autopilot` produces whenever it merges a
stack. So the query over-fetches, the filter keeps the default branch's own merges, and
the sort is on `mergedAt`. The date is rendered, because a list claiming to be recent with
nothing to check it against hid both bugs.

**The residual:** a burst of activity on more old merged requests than one fetched page
holds can still push a recent merge out of the window. The rendered date is what lets a
reader notice.

The ladder's order is in `queue.py rules`, with the measured surprises behind it: a merged
request reads `mergeable: "UNKNOWN"`; one alias naming a deleted request makes `gh` exit
`1` with every other alias resolved; and an `errors[]` path that reaches *into* an alias
leaves that alias a populated dict with the failing field nulled, which read as the most
optimistic rung on data the forge never sent.

`mergeStateStatus` is read for the **holder only**, and only `BEHIND` and `DIRTY`. Every
waiting entry goes `BEHIND` the moment the one ahead of it merges, so a rung for it would
paint the whole queue amber in the healthy state; the holder is the one entry for which
being behind means it is not landing. This is `watch.sh`'s rule, for the same reason.

## What to paste into a repository's README

Run `register` once per repository and paste its line in. There is no bulk path and no
automated README write: the page is public and the README is the repository's own
front door, so putting the link there is a person's decision.

```bash
~/.claude/tools/merge-queue/queue.py register <owner>/<repo>
```

The page carries **no expiry**. A queue page that expired would take a repository's link
with it and leave a README pointing at nothing.

## Why it is GitHub-only, and why that is not a gap

`queue.py` speaks `gh`. It has no GitLab arm, and it refuses to run at all where
`merge_claim_label` is empty.

That is not an omission to fill in later. The whole mechanism exists because this account's
GitHub repositories are on a plan with no merge queue of its own. A forge with merge trains
already serializes the merge, so a second queue there is two mechanisms for one property —
and a page drawn from claim refs that no run ever takes would be permanently empty. The
work profiles carry none of this prose; `tests/check-serialized-merge-rule.py` asserts that
they stay that way.

`forge-watch/watch.sh` set the precedent for a GitHub-only shell tool living here.

## Every child process is bounded

`watch.sh` calls `publish` inline in its poll loop and has no timeout of its own, so one
stalled child stops the watcher reporting anything — and silence here cannot be told from
still-running. Every subprocess therefore runs under `QUEUE_TIMEOUT` seconds with stdin
closed, and `merge-claim.sh` runs with `GIT_TERMINAL_PROMPT=0`: it shells out to `git
ls-remote`, where a credential helper with no token waits on a prompt forever.

When that read fails, `merge-claim.sh` passes git's own error through on stderr. `queue.py`
prints it directly after `QUEUE ERROR could not read the queue:`, because `watch.sh` cuts the
line at 200 characters.

## Where it runs from

Nowhere in particular. `queue.py` names no local path and reads no checkout: the slug and
the forge are all it needs, which is what lets the Step 5 watcher — armed from outside every
repository — write the page on every poll.
